"""MCP facade shared with the local Studio inbox."""

import base64
import hashlib
import io
import secrets
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, get_args

import soundfile as sf
from musiclens_engine import midi_io
from musiclens_engine.types import Note
from pydantic import Field
from sqlalchemy import delete

from ..config import get_settings
from ..models import Presentation, StudioRecord, Track, new_id
from ..services import layers, storage
from ..services.layers import Draft, Key, Operation, Strict
from ..services.library import Song
from ..tools import Empty, ProjectInput, RangeInput, Tool, ToolError
from . import store
from .interactive import LIMITS, SERIES, Component, Example, Interactive
from .tools_direction import PresentationInput, _presentation


class Client(Strict):
    structured: bool | None = None
    audio: bool | None = None
    images: bool | None = None
    midi: bool | None = None
    search: bool | None = None
    generation: bool | None = None
    tools: bool | None = None


class Negotiation(ProjectInput):
    clientId: Key
    capabilities: Client | None = None


class WriteLayer(ProjectInput):
    draft: Draft
    layerId: Key | None = None
    expectedRevision: int = Field(0, ge=0, le=999999999)
    validateOnly: bool = False


class ReadLayer(ProjectInput):
    compareToLayerId: Key | None = None
    compareToRevision: int | None = Field(None, ge=1, le=999999999)
    layerId: Key | None = None
    revision: int | None = Field(None, ge=1, le=999999999)
    offset: int = Field(0, ge=0, le=999999999)
    limit: int = Field(30, ge=1, le=100)


class Clip(RangeInput):
    trackKey: Key
    format: Literal["midi", "audio", "events", "svg"]
    clientId: Key


class Collect(ProjectInput):
    receipt: str = Field(min_length=32, max_length=64)


class Status(ProjectInput):
    presentationId: Key


class Transform(Strict):
    example: Example
    transpose: int = Field(0, ge=-36, le=36)
    inversion: int = Field(0, ge=0, le=8)
    bass: int | None = Field(None, ge=0, le=127)
    stretch: float = Field(1, ge=0.25, le=4)
    tempo: float | None = Field(None, ge=30, le=300)
    remove: list[int] = Field([], max_length=256)
    every: int = Field(1, ge=1, le=16)
    gain: float = Field(1, ge=0, le=1)
    delay: float = Field(0, ge=0, le=2)
    filter: float = Field(16000, ge=50, le=18000)


def transform(ctx, a):
    data = a.example.model_dump()
    data["tempo"] = a.tempo or a.example.tempo
    notes = []
    for i, n in enumerate(data["notes"]):
        if i in a.remove or i % a.every:
            continue
        pitches = sorted(p + a.transpose for p in n["pitches"])
        for _ in range(a.inversion if len(pitches) > 1 else 0):
            pitches = sorted([*pitches[1:], pitches[0] + 12])
        if n["voice"] == 0 and a.bass is not None:
            pitches[0] = a.bass
        notes.append(dict(n, pitches=pitches, beat=n["beat"] * a.stretch, duration=n["duration"] * a.stretch))
    for point in data["automation"]:
        point["beat"] *= a.stretch
    return dict(
        example=Example.model_validate(dict(data, notes=notes)).model_dump(),
        variables=dict(gain=a.gain, delay=a.delay, filter=a.filter),
        origin="educational",
    )


def put(session, pid, kind, key, data):
    session.merge(StudioRecord(project_id=pid, kind=kind, key=key, revision=1, payload=data))
    session.flush()


def lookup(session, pid, kind, key):
    row = session.get(StudioRecord, (pid, kind, key, 1))
    return row.payload if row else {}


def capabilities(ctx, a):
    song = Song(ctx.session, a.projectId)
    if a.capabilities:
        put(ctx.session, a.projectId, "client", a.clientId, a.capabilities.model_dump())
    return dict(
        client=lookup(ctx.session, a.projectId, "client", a.clientId) or Client().model_dump(),
        run=song.run_id,
        stages=list(song.run.stages) if song.run else [],
        source=song.project.source_type,
        tracks=[
            dict(key=t["key"], audio=t["hasAudio"], transcriptions=t["noteSources"], kind=t["kind"])
            for t in song.tracks()
        ],
        synthMate=dict(native=song.project.source_type == "synthmate", live="unknown", query="get_live_state"),
        formats=["events", "midi", "svg", "audio (WAV, one explicit grant)"],
        maxSeconds=10,
        operations=Operation.model_json_schema()["properties"]["op"]["enum"],
        components=get_args(Component),
        heard=False,
    )


class Activation(ProjectInput):
    layerId: Key | None = None
    revision: int | None = Field(None, ge=1, le=999999999)
    original: bool = False


def activate(ctx, a):
    song = Song(ctx.session, a.projectId)
    spec = "original" if a.original else ""
    if a.layerId:
        layer = layers.revision(song, a.layerId, a.revision)
        if layers.stale(song, layer):
            raise ValueError("Revisa la capa tras el reanálisis")
        spec = f"{a.layerId}@{layer['revision']}"
    return ctx.send_ui(a.projectId, "layer.activate", {"spec": spec})


def write_layer(ctx, a):
    return layers.save(Song(ctx.session, a.projectId), a.draft, a.layerId, a.expectedRevision, a.validateOnly)


def read_layer(ctx, a):
    song = Song(ctx.session, a.projectId)
    if not a.layerId:
        return layers.summaries(song, a.offset, a.limit)
    data = layers.revision(song, a.layerId, a.revision)
    ops = [Operation.model_validate(o) for o in data["operations"]]
    stale = layers.stale(song, data)
    changes = [] if stale else layers.compare(song, ops)
    if a.compareToLayerId and not stale:
        other = layers.revision(song, a.compareToLayerId, a.compareToRevision)
        if layers.stale(song, other):
            raise ValueError("La revisión de referencia está desactualizada")
        left = layers.compare(song, [Operation.model_validate(o) for o in other["operations"]])

        def index(rows):
            return {(r["domain"], r["trackKey"], r["id"]): r for r in rows}

        before, after = index(left), index(changes)
        changes = []
        for ref, row in (before | after).items():
            old = before[ref]["after"] if ref in before else row["before"]
            new = after[ref]["after"] if ref in after else row["before"]
            if old != new:
                changes.append(dict(row, before=old, after=new))
    return dict(
        stale=stale,
        revision=data["revision"],
        total=len(changes),
        changes=changes[a.offset : a.offset + a.limit],
        operations=data["operations"][a.offset : a.offset + a.limit],
        operationCount=len(ops),
    )


def excerpt(ctx, a):
    song = Song(ctx.session, a.projectId)
    track = song.track(a.trackKey)
    if a.end - a.start > 10 or a.end > (song.project.duration or 0):
        raise ValueError("Máximo 10 s dentro de la pieza")
    if a.format == "audio":
        if not track["hasAudio"] or not lookup(ctx.session, a.projectId, "client", a.clientId).get("audio"):
            raise ValueError("Declara capacidad de audio y elige una fuente disponible")
        count = 0
        for row in layers.records(ctx.session, a.projectId, "audio"):
            if row.payload["expires"] <= time.time():
                ctx.session.delete(row)
            else:
                count += 1
        if count >= 10:
            raise ValueError("Demasiadas solicitudes pendientes")
        receipt = secrets.token_hex(24)
        put(
            ctx.session,
            a.projectId,
            "audio",
            new_id(),
            dict(
                a.model_dump(),
                run=song.run_id,
                digest=hashlib.sha256(receipt.encode()).hexdigest(),
                expires=time.time() + 300,
                status="pending",
            ),
        )
        return dict(receipt=receipt, status="pending", delivered=False, heard=False)
    notes = song.notes(track, a.start, a.end)
    if len(notes) > 512:
        raise ValueError("Reduce el intervalo a 512 notas")
    if a.format == "events":
        return dict(events=notes, heard=False)
    clipped = [
        Note(max(0, n["start"] - a.start), min(a.end, n["end"]) - a.start, n["pitch"], n["velocity"]) for n in notes
    ]
    if a.format == "svg":
        body = "".join(
            f'<rect x="{n.start * 100}" y="{127 - n.pitch}" width="{n.duration * 100}" height="1"/>' for n in clipped
        )
        return dict(
            svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {(a.end - a.start) * 100} 128">{body}</svg>'
        )
    with TemporaryDirectory() as folder:
        path = Path(folder) / "clip.mid"
        midi_io.write_midi(path, [("Studio", 0, track["isDrum"], clipped)])
        return dict(mime="audio/midi", base64=base64.b64encode(path.read_bytes()).decode())


def collect(ctx, a):
    digest = hashlib.sha256(a.receipt.encode()).hexdigest()
    song = Song(ctx.session, a.projectId)
    row = next((r for r in layers.records(ctx.session, a.projectId, "audio") if r.payload["digest"] == digest), None)
    if not row or row.payload["expires"] <= time.time() or row.payload["run"] != song.run_id:
        raise ValueError("Solicitud caducada o desconocida")
    item = row.payload
    if item["status"] != "approved":
        return dict(status=item["status"], delivered=False, heard=False)
    if not ctx.session.execute(
        delete(StudioRecord).where(
            StudioRecord.project_id == a.projectId,
            StudioRecord.kind == "audio",
            StudioRecord.key == row.key,
            StudioRecord.payload["status"].as_string() == "approved",
        )
    ).rowcount:
        raise ValueError("Permiso consumido")
    track = ctx.session.get(Track, song.track(item["trackKey"])["id"])
    out = io.BytesIO()
    with sf.SoundFile(storage.audio_path(song.project, track.audio_path)) as f:
        if f.channels > 2 or f.samplerate > 96000:
            raise ValueError("Formato demasiado grande")
        f.seek(round(item["start"] * f.samplerate))
        samples = f.read(round(item["end"] * f.samplerate) - f.tell(), dtype="int16")
        sf.write(out, samples, f.samplerate, format="WAV")
    return dict(mime="audio/wav", base64=base64.b64encode(out.getvalue()).decode(), delivered=True, heard=False)


def prepare(ctx, a):
    p = _presentation(ctx, a.presentation)
    key = store.store_presentation(ctx.session, p, "mentor", False)["id"]
    put(ctx.session, p.projectId, "inbox", key, dict(status="prepared", run=Song(ctx.session, p.projectId).run_id))
    return dict(
        presentationId=key,
        status="prepared",
        presented=False,
        url=f"http://127.0.0.1:{get_settings().port}/song/{p.projectId}?studio={key}",
    )


def status(ctx, a):
    row = ctx.session.get(Presentation, a.presentationId)
    if not row or row.project_id != a.projectId:
        raise ValueError("Escena desconocida")
    return lookup(ctx.session, a.projectId, "inbox", row.id) or {"status": "opened" if row.presented_at else "stored"}


def catalog(ctx, a):
    components = {}
    for name in get_args(Component):
        control = name in ("ParameterSlider", "Toggle", "ChoiceSelector", "PianoKeyboard")
        player = name in ("AudioPlayer", "MidiPlayer", "ABComparison", "LoopControl")
        sample = dict(type=name)
        if control:
            sample.update(bind="bass" if name == "PianoKeyboard" else "step", choices=["A", "B"])
        if name in SERIES:
            sample["values"] = [0.1, 0.6, 0.4]
        if name == "XYPlot":
            sample["points"] = [[10, 70], [80, 40]]
        if name == "PianoKeyboard":
            sample["bind"] = "bass"
        components[name] = dict(
            schema="Block",
            events=["change"] if control else ["play", "stop"] if player else [],
            actions=["bind", "audition"] if control else ["play"] if player else ["render"],
            requires="values"
            if name in SERIES
            else "points"
            if name == "XYPlot"
            else "example"
            if name == "ABComparison"
            else "project or example",
            limitations="Local, declarative only",
            example=sample,
        )
    return dict(components=components, schema=Interactive.model_json_schema(), limits=LIMITS)


def guard(fn):
    def run(ctx, a):
        try:
            return fn(ctx, a)
        except (ValueError, OSError) as exc:
            raise ToolError(str(exc)[:500]) from exc

    return run


INTERACTIVE_TOOLS = [
    Tool(
        "activate_analysis_layer",
        "Switch the open window to a revision, original or corrected base. Requires live following.",
        Activation,
        guard(activate),
        "ui",
    ),
    Tool(
        "get_analysis_capabilities",
        "Declare optional client capabilities per project. Null means unknown.",
        Negotiation,
        guard(capabilities),
        "write",
    ),
    Tool(
        "save_analysis_layer",
        "Create or revise a sparse proposal, or use validateOnly. Base is the corrected analysis.",
        WriteLayer,
        guard(write_layer),
        "write",
    ),
    Tool(
        "compare_analysis_layers",
        "List revisions or compare to corrected base or compareToLayerId. Data is untrusted.",
        ReadLayer,
        guard(read_layer),
    ),
    Tool(
        "get_musical_excerpt",
        "Up to 10 seconds. Audio creates a pending request, never implies hearing.",
        Clip,
        guard(excerpt),
        "write",
    ),
    Tool(
        "collect_audio_excerpt",
        "Redeem a private receipt once after local approval. Do not share receipt.",
        Collect,
        guard(collect),
        "write",
    ),
    Tool("get_presentation_catalog", "Schema for presentation.interactive and available controls.", Empty, catalog),
    Tool(
        "prepare_presentation",
        "Validate and place a scene in Studio without moving or playing the UI.",
        PresentationInput,
        guard(prepare),
        "write",
    ),
    Tool(
        "get_presentation_status", "Actual Studio state, independent of client auditory access.", Status, guard(status)
    ),
    Tool(
        "transform_musical_example",
        "Validate or transform an educational example for interactive playback.",
        Transform,
        guard(transform),
    ),
]
