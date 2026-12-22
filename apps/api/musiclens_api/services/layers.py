"""Sparse, immutable revisions. Resolution is scoped to one Song, never global."""

from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..models import ResearchSession, StudioRecord, new_id, now

Key = Annotated[str, Field(min_length=1, max_length=120)]
Time = Annotated[float, Field(ge=0, le=36000)]
Domain = Literal[
    "notes",
    "chords",
    "sections",
    "tracks",
    "motifs",
    "beats",
    "tempo",
    "meter",
    "key",
    "scales",
    "bass",
    "voices",
    "instruments",
    "elements",
    "regions",
    "transformations",
    "relationships",
    "dynamics",
    "timbre",
    "production",
    "markers",
    "curves",
    "annotations",
    "interpretations",
    "externalContext",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Appearance(Strict):
    start: Time
    end: Time
    transposition: int = Field(0, ge=-127, le=127)
    similarity: float = Field(1, ge=0, le=1)


class Material(Strict):
    trackKey: Key | None = None
    pitches: list[Annotated[int, Field(ge=0, le=127)]] = Field([], max_length=128)
    rhythm: list[Annotated[float, Field(gt=0, le=36000)]] = Field([], max_length=128)
    occurrences: list[Appearance] = Field([], max_length=128)
    id: Key
    start: Time | None = None
    end: Time | None = None
    pitch: int | None = Field(None, ge=0, le=127)
    velocity: int | None = Field(None, ge=0, le=127)
    label: Key | None = None
    text: str | None = Field(None, max_length=2000)
    refs: list[Key] = Field([], max_length=100)
    values: list[float] = Field([], max_length=2048)
    attributes: dict[Key, str | float | bool] = Field({}, max_length=30)


class Operation(Strict):
    op: Literal["add", "remove", "replace", "merge", "split", "relabel", "retime", "transpose", "annotate"]
    domain: Domain
    trackKey: Key | None = None
    targets: list[Key] = Field([], max_length=100)
    items: list[Material] = Field([], max_length=100)
    semitones: int | None = Field(None, ge=-127, le=127)
    start: Time | None = None
    end: Time | None = None
    label: Key | None = None
    text: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def check(self):
        if (self.domain == "notes") != bool(self.trackKey):
            raise ValueError("Solo notes requiere trackKey")
        n, m = len(self.targets), len(self.items)
        if len(set(self.targets)) != n or (self.op == "add") != (n == 0):
            raise ValueError("Referencias ausentes o repetidas")
        if not {
            "add": m > 0,
            "replace": n == m == 1,
            "merge": n >= 2 and m == 1,
            "split": n == 1 and m >= 2,
            "transpose": self.domain == "notes" and self.semitones is not None and not m,
            "retime": n == 1 and self.start is not None and self.end is not None and self.end > self.start and not m,
            "relabel": bool(self.label) and not m,
            "annotate": bool(self.text) and not m,
            "remove": not m,
        }[self.op]:
            raise ValueError("Operandos incompatibles")
        if self.domain == "tracks" and self.op not in ("relabel", "annotate"):
            raise ValueError("Las pistas físicas solo admiten etiquetas")
        if self.domain == "beats" and m:
            raise ValueError("Usa referencias existentes o una interpretación adicional")
        return self


class Draft(Strict):
    title: Key
    author: Key
    modelName: Key | None = None
    origin: Literal["ai", "external", "educational"] = "ai"
    researchSessionId: Key | None = None
    parentLayerId: Key | None = None
    description: str = Field("", max_length=2000)
    methodology: str = Field("", max_length=2000)
    evidenceRefs: list[Key] = Field([], max_length=100)
    limitations: list[Key] = Field([], max_length=30)
    analysisScope: Literal["partial", "complete"] = "partial"
    auditoryAccess: Literal["unknown", "structured", "client-declared-audio"] = "unknown"
    externalContextRefs: list[Key] = Field([], max_length=40)
    operations: list[Operation] = Field(min_length=1, max_length=1000)


def records(session, pid, kind):
    return session.scalars(
        select(StudioRecord)
        .where(StudioRecord.project_id == pid, StudioRecord.kind == kind)
        .order_by(StudioRecord.revision.desc())
    )


def summaries(song, offset=0, limit=100):
    """Page metadata in SQLite without materializing every MIDI operation during polling."""
    filters = (StudioRecord.project_id == song.project.id, StudioRecord.kind == "layer")
    query = (
        select(func.json_remove(StudioRecord.payload, "$.operations"))
        .where(*filters)
        .order_by(StudioRecord.payload["createdAt"].as_string().desc(), StudioRecord.key, StudioRecord.revision.desc())
    )
    items = []
    for raw in song.session.scalars(query.offset(offset).limit(limit)):
        data = json.loads(raw)
        items.append(dict(data, stale=stale(song, data)))
    return dict(total=song.session.scalar(select(func.count()).select_from(StudioRecord).where(*filters)), layers=items)


def revision(song, key, rev=None):
    query = select(StudioRecord).where(
        StudioRecord.project_id == song.project.id, StudioRecord.kind == "layer", StudioRecord.key == key
    )
    if rev is not None:
        query = query.where(StudioRecord.revision == rev)
    row = song.session.scalar(query.order_by(StudioRecord.revision.desc()).limit(1))
    if not row:
        raise ValueError("Capa o revisión inexistente")
    return row.payload


def stale(song, data):
    return data["sourceRunId"] != song.run_id or data["sourceAudioFingerprint"] != song.project.audio_sha256


def apply(rows, ops, duration, domain, track=None):
    changes = [o for o in ops if o.domain == domain and o.trackKey == track]
    if not changes:
        return rows
    items = {str(r["key" if domain == "tracks" else "id"]): dict(r) for r in rows}
    for o in changes:
        if any(k not in items for k in o.targets):
            raise ValueError(f"Referencia en conflicto en {domain}")
        if o.op in ("remove", "replace", "merge", "split"):
            for k in o.targets:
                del items[k]
        else:
            for k in o.targets:
                r = items[k]
                if domain == "notes" and o.op in ("transpose", "retime"):
                    r.update(source="studio", confidence=None)
                if o.op == "transpose":
                    r["pitch"] += o.semitones
                    if not 0 <= r["pitch"] <= 127:
                        raise ValueError("Fuera de registro MIDI")
                elif o.op == "retime":
                    if "start" not in r or o.end > duration:
                        raise ValueError("Intervalo no válido")
                    r.update(start=o.start, end=o.end)
                elif o.op == "relabel":
                    if domain in ("elements", "regions"):
                        r["name"] = o.label
                    else:
                        r["label"] = o.label
                    if domain == "chords":
                        r.update(score=None, numeral=None, bass=None, inversion=None, motionFromPrevious=None)
                else:
                    r["annotation"] = o.text
        for item in o.items:
            if item.id in items:
                raise ValueError("Id duplicado")
            r = item.model_dump(exclude_none=True, exclude_defaults=True)
            if domain == "key" and (not item.label or item.id != "global"):
                raise ValueError("Indica id global y etiqueta de tonalidad")
            if domain == "motifs":
                if (
                    not item.trackKey
                    or len(item.pitches) < 2
                    or not item.occurrences
                    or len(item.rhythm) != len(item.pitches) - 1
                ):
                    raise ValueError("Indica pista, alturas, duraciones entre ataques y apariciones")
                if any(a.end <= a.start or a.end > duration for a in item.occurrences):
                    raise ValueError("Aparición fuera de la pieza")
                r.update(
                    intervals=[b - a for a, b in zip(item.pitches, item.pitches[1:], strict=False)],
                    occurrences=[dict(a.model_dump(), differences={}) for a in item.occurrences],
                )
            if domain in ("notes", "sections", "chords") and (item.start is None or item.end is None):
                raise ValueError("Falta intervalo")
            if (item.end is not None and item.end <= (item.start or 0)) or max(
                item.start or 0, item.end or 0
            ) > duration:
                raise ValueError("Fuera de la pieza")
            if domain == "notes":
                if item.pitch is None:
                    raise ValueError("Falta pitch")
                r.update(source="studio", confidence=None, velocity=r.get("velocity", 80))
            if domain == "chords":
                if not item.label:
                    raise ValueError("Falta acorde")
                r.update(
                    score=None, bass=None, inversion=None, numeral=None, alternatives=[], evidence={"source": "studio"}
                )
            if domain == "sections":
                if not item.label:
                    raise ValueError("Falta etiqueta")
                r["interpretation"] = item.text
            items[item.id] = r
    result = list(items.values())
    if domain == "beats":
        result.sort(key=lambda r: r["time"])
    if domain in ("notes", "sections", "chords"):
        result.sort(key=lambda r: r["start"])
    return result


def compare(song, ops):
    groups = {(o.domain, o.trackKey) for o in ops}
    result = []
    for domain, key in sorted(groups):
        if key:
            if key == "original":
                raise ValueError("Elige una pista musical para la reconstrucción")
            rows = song.notes(song.track(key))
        elif domain in ("elements", "regions") and any(o.domain == domain and o.targets for o in ops):
            from ..studio.composition import run_composition

            rows = run_composition(song, {})[domain]
        elif domain == "key":
            key_data = song.artifact("key", {}).get("global")
            rows = [dict(key_data, id="global")] if key_data else []
        else:
            rows = getattr(song, domain)() if domain in ("tracks", "chords", "sections", "motifs", "beats") else []
        after = apply(rows, ops, song.project.duration or 0, domain, key)
        if domain == "motifs":
            for motif in after:
                song.track(motif["trackKey"])
        if domain == "elements":
            for item in after:
                for ref in item.get("refs", []):
                    song.track(ref)
        field = "key" if domain == "tracks" else "id"
        a, b = ({r[field]: r for r in group} for group in (rows, after))
        for ref in dict.fromkeys([*a, *b]):
            if a.get(ref) != b.get(ref):
                result.append(dict(domain=domain, trackKey=key, id=ref, before=a.get(ref), after=b.get(ref)))
    return result


def save(song, draft, key=None, expected=0, validate=False, confirmed=False):
    if not song.run_id or len(draft.model_dump_json()) > 500000:
        raise ValueError("Falta análisis o la propuesta supera 500 kB")
    if any(
        o.domain in ("regions", "elements") and o.op not in ("add", "relabel", "annotate") for o in draft.operations
    ):
        raise ValueError("Para cambiar la estructura usa sections o agrupa pistas con elements.add")
    if draft.externalContextRefs and not draft.researchSessionId:
        raise ValueError("Indica la sesión que contiene las fuentes")
    if draft.evidenceRefs:
        from ..studio.presentation import _evidence_ids

        known = _evidence_ids(song) | {t["key"] for t in song.tracks()}
        for key in {o.trackKey for o in draft.operations if o.trackKey}:
            known.update(n["id"] for n in song.notes(song.track(key)))
        if set(draft.evidenceRefs) - known:
            raise ValueError("Evidencia desconocida en esta pieza")
    if draft.researchSessionId:
        research = song.session.get(ResearchSession, draft.researchSessionId)
        if not research or research.project_id != song.project.id:
            raise ValueError("Sesión ajena al proyecto")
        if set(draft.externalContextRefs) - {entry["id"] for entry in research.context}:
            raise ValueError("Fuente ajena a la sesión")
    if draft.parentLayerId:
        revision(song, draft.parentLayerId)
    if key:
        prev = revision(song, key)
        if prev["revision"] != expected or stale(song, prev) or prev["origin"] == "user":
            raise ValueError("Conflicto de revisión, crea una capa nueva")
    elif expected:
        raise ValueError("Falta layerId")
    changes = compare(song, draft.operations)
    if validate:
        return {"valid": True, "changes": len(changes)}
    data = dict(
        draft.model_dump(exclude_none=True),
        id=key or new_id(),
        projectId=song.project.id,
        sourceRunId=song.run_id,
        sourceAudioFingerprint=song.project.audio_sha256,
        revision=expected + 1,
        schemaVersion=1,
        createdAt=now(),
        status="proposed",
    )
    for field in ("researchSessionId", "modelName", "parentLayerId"):
        data.setdefault(field, None)
    if confirmed:
        parent = revision(song, draft.parentLayerId)
        data.update(
            origin="user",
            status="confirmed",
            parentRevision=parent["revision"],
            evidenceRefs=parent["evidenceRefs"],
            researchSessionId=parent["researchSessionId"],
            externalContextRefs=parent["externalContextRefs"],
        )
    song.session.add(
        StudioRecord(project_id=song.project.id, kind="layer", key=data["id"], revision=expected + 1, payload=data)
    )
    try:
        song.session.flush()
    except IntegrityError as error:
        song.session.rollback()
        raise ValueError("Conflicto de escritura") from error
    return {k: v for k, v in data.items() if k != "operations"}


def resolve(song, spec):
    if len(spec) > 500 or spec.count(",") >= 10:
        raise ValueError("Demasiadas capas")
    if spec and any("@" not in token for token in spec.split(",") if token != "original"):
        # A floating revision must never reuse a cache entry from an older revision.
        spec = ",".join(
            token if "@" in token or token == "original" else token + "@" + str(revision(song, token)["revision"])
            for token in spec.split(",")
        )
        song.layer_spec = spec
    if len(spec) > 500:
        raise ValueError("Demasiadas capas")
    ops = []
    touched = set()
    for token in spec.split(","):
        if token == "original":
            song.corrections = []
        elif token:
            key, _, rev = token.partition("@")
            if not rev.isdecimal() or len(rev) > 9:
                raise ValueError("Revisión incorrecta")
            data = revision(song, key, int(rev))
            if stale(song, data):
                raise ValueError("Revisa la capa tras el reanálisis")
            batch = [Operation.model_validate(o) for o in data["operations"]]
            refs = {(o.domain, o.trackKey, k) for o in batch for k in [*o.targets, *(item.id for item in o.items)]}
            if refs & touched:
                raise ValueError("Dos capas cambian el mismo material")
            touched.update(refs)
            ops.extend(batch)
    return ops
