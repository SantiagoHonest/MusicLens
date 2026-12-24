"""Native projects (SynthMate first): from a MusicProjectSnapshot to the unified timeline the pipeline analyses.

Pure functions, no I/O. Ticks become seconds with the real tempo map (never a constant tempo when changes exist).
Loops are laid out at their real instances; scenes become sections only when they were actually played. Whatever
MusicLens had to assume is written in `assumptions`, so it is never presented as data from the instrument.

Provenance: notes, tempo, loops and scenes here are `native-configured` / `native-performed`; anything measured on the
audio later is `audio-measured`; musical interpretations stay interpretations.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass

from .taxonomy import LEGACY_ROLES

DEFAULT_PPQ = 960
PLAYING_STATES = ("playing", "recording", "overdub")
DEFAULT_LAPS = 4
MAX_NOTES_PER_TRACK = 60_000


# Timbre of the local synth closest to each function, used only when the instrument sent no audio.
FUNCTION_TIMBRES = {"bass": "bass", "pad": "pad", "foundation": "pad", "pulse": "pluck", "lead": "lead",
                    "sparkle": "pluck", "tension": "pad", "percussion": "drums"}


def native_function(layer: dict) -> str | None:
    """The MusicLens function SynthMate configured for a layer; None for free layers (keys, audio input)."""
    assigned = (layer.get("assignedFunction") or {}).get("id") or layer.get("id")
    if layer.get("type") == "rhythm":
        return "percussion"
    return LEGACY_ROLES.get(assigned)


def sound_label(layer: dict) -> str | None:
    """Readable name of the layer's sound: the preset ({id, name, source} or a bare id) or the instrument id."""
    preset = layer.get("preset")
    if isinstance(preset, dict):
        preset = preset.get("name") or preset.get("id")
    return preset or layer.get("instrumentId")


@dataclass(frozen=True)
class TempoMap:
    """Piecewise-constant tempo: `changes` are (tick, bpm) sorted by tick, the first at tick 0."""

    ppq: int
    changes: tuple[tuple[int, float], ...]

    @classmethod
    def from_transport(cls, transport: dict) -> TempoMap:
        ppq = int(transport.get("ppq") or DEFAULT_PPQ)
        raw = sorted((int(c["tick"]), float(c["bpm"])) for c in transport.get("tempoChanges") or [] if c.get("bpm"))
        if not raw or raw[0][0] > 0:
            raw.insert(0, (0, float(transport.get("bpm") or 120)))
        return cls(ppq, tuple(raw))

    def seconds(self, tick: float) -> float:
        """Seconds from tick 0, summing each tempo segment."""
        total = 0.0
        for index, (start, bpm) in enumerate(self.changes):
            end = self.changes[index + 1][0] if index + 1 < len(self.changes) else None
            if end is not None and tick > end:
                total += (end - start) / self.ppq * 60 / bpm
                continue
            return total + (tick - start) / self.ppq * 60 / bpm
        return total

    def tick_at(self, seconds: float) -> float:
        total = 0.0
        for index, (start, bpm) in enumerate(self.changes):
            end = self.changes[index + 1][0] if index + 1 < len(self.changes) else None
            span = (end - start) / self.ppq * 60 / bpm if end is not None else float("inf")
            if seconds <= total + span:
                return start + (seconds - total) * bpm / 60 * self.ppq
            total += span
        return 0.0


def beat_grid(tempo: TempoMap, numerator: int, denominator: int, end_seconds: float) -> tuple[list[float], list[float]]:
    """Beat and downbeat times from the tempo map; a beat is a 1/denominator note."""
    beat_ticks = tempo.ppq * 4 / max(denominator, 1)
    beats, downbeats, index, tick = [], [], 0, 0.0
    while True:
        time = tempo.seconds(tick)
        if time > end_seconds + 1e-6:
            break
        beats.append(round(time, 4))
        if index % max(numerator, 1) == 0:
            downbeats.append(round(time, 4))
        index += 1
        tick += beat_ticks
    return beats, downbeats


def _instances(loop: dict, horizon: tuple[int, int]) -> tuple[list[dict], bool]:
    """Real appearances of a loop, or (assumed) laps over the horizon when it is playing without listed instances."""
    listed = [i for i in loop.get("instances") or [] if i["endTick"] > i["startTick"]]
    if listed:
        return listed, False
    if loop.get("playback") not in PLAYING_STATES or not loop.get("lengthTicks"):
        return [], False
    start, end = horizon
    if end <= start:
        start, end = loop.get("startTick", 0), loop.get("startTick", 0) + loop["lengthTicks"] * DEFAULT_LAPS
    return [{"startTick": start, "endTick": end}], True


def _tile(notes: list[dict], length: int, instance: dict) -> list[tuple[int, int, dict]]:
    """Repeat the loop content inside one instance: (start tick, end tick, note)."""
    out = []
    lap = instance["startTick"]
    while lap < instance["endTick"] and length > 0:
        for note in notes:
            start = lap + int(note["tick"])
            if start >= instance["endTick"]:
                continue
            end = min(start + max(int(note["durationTicks"]), 1), instance["endTick"])
            out.append((start, end, note))
        lap += length
    return out


def _sections(loops: list[dict], scenes: dict[str, dict], tempo: TempoMap) -> list[dict]:
    """Contiguous runs of the same scene in the loop instances: what was actually played, in order."""
    spans = sorted(
        (i["startTick"], i["endTick"], i["sceneId"]) for loop in loops for i in loop.get("instances") or [] if i.get("sceneId")
    )
    merged: list[list] = []
    for start, end, scene in spans:
        if merged and merged[-1][2] == scene and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        elif merged and start < merged[-1][1]:
            merged[-1][1] = start  # a new scene starts: the previous one ends here
            merged.append([start, end, scene])
        else:
            merged.append([start, end, scene])
    return [
        {"start": round(tempo.seconds(s), 3), "end": round(tempo.seconds(e), 3), "label": scenes.get(sid, {}).get("name") or sid,
         "sceneId": sid, "provenance": "native-performed"}
        for s, e, sid in merged if e > s
    ]


def _pick_stems(assets: list[dict]) -> tuple[dict | None, dict[str, dict]]:
    """The master and one stem per layer (processed preferred over dry), only assets that are ready."""
    ready = [a for a in assets if a.get("status", "ready") == "ready" and a.get("path")]
    master = next((a for a in ready if a["capturePoint"] == "master"), None)
    stems: dict[str, dict] = {}
    for point in ("layer.processed", "layer.dry", "instrument"):
        for asset in ready:
            if asset["capturePoint"] == point and asset.get("layerId") and asset["layerId"] not in stems:
                stems[asset["layerId"]] = asset
    return master, stems


def build_timeline(snapshot: dict, assets: list[dict] | None = None) -> dict:
    """The analysable picture of a native project. `assets`: descriptors plus a local `path`, chosen by MusicLens."""
    transport = snapshot["transport"]
    tempo = TempoMap.from_transport(transport)
    signature = transport.get("timeSignature") or {"numerator": 4, "denominator": 4}
    scale = DEFAULT_PPQ / tempo.ppq if tempo.ppq else 1
    horizon_raw = snapshot.get("instancesHorizon") or {"startTick": 0, "endTick": 0}
    horizon = (int(horizon_raw["startTick"]), int(horizon_raw["endTick"]))
    layers = {layer["id"]: layer for layer in snapshot.get("layers") or []}
    scenes = {scene["id"]: scene for scene in snapshot.get("scenes") or []}
    loops = snapshot.get("loops") or []
    master, stems = _pick_stems(assets or [])
    assumptions: list[str] = []
    notes_by_layer: dict[str, list[dict]] = {key: [] for key in layers}

    for loop in loops:
        content = (loop.get("content") or {}).get("effective") or []
        if not content:
            continue
        instances, assumed = _instances(loop, horizon)
        if assumed:
            assumptions.append(f"El loop «{loop.get('name') or loop['id']}» no trae instancias: se repite sobre el horizonte.")
        for start, end, note in (item for instance in instances for item in _tile(content, int(loop["lengthTicks"]), instance)):
            target = notes_by_layer.setdefault(note.get("layerId") or loop["layerId"], [])
            if len(target) >= MAX_NOTES_PER_TRACK:
                continue
            target.append({
                "start": round(tempo.seconds(start), 4), "end": round(tempo.seconds(end), 4),
                "pitch": int(note["pitch"]), "velocity": int(note.get("velocity") or 0) or None,
                "cents": note.get("cents", 0), "origin": note.get("origin"), "loopId": loop["id"],
                "noteId": note.get("id"), "voice": note.get("voice"), "quantized": note.get("quantized"),
            })

    tracks = []
    for layer_id, layer in layers.items():
        notes = sorted(notes_by_layer.get(layer_id, []), key=lambda n: (n["start"], n["pitch"]))
        stem = stems.get(layer_id)
        if not notes and not stem:
            continue
        tracks.append({
            "key": f"sm:{layer_id}",
            "layerId": layer_id,
            "name": layer.get("name") or layer_id,
            "type": layer.get("type"),
            "isDrum": layer.get("type") == "rhythm",
            "instrumentId": layer.get("instrumentId"),
            "preset": layer.get("preset"),
            "soundLabel": sound_label(layer),
            "assignedFunction": layer.get("assignedFunction"),
            "function": native_function(layer),
            "timbre": FUNCTION_TIMBRES.get(native_function(layer) or "", "piano"),
            "notes": notes,
            "audio": stem,
            "provenance": "native-performed" if notes else "native-rendered",
        })

    end_candidates = [n["end"] for t in tracks for n in t["notes"]]
    end_candidates.append(tempo.seconds(horizon[1]))
    for asset in ([master] if master else []) + list(stems.values()):
        end_candidates.append(float(asset.get("offsetSeconds") or 0) + float(asset.get("durationSeconds") or 0))
    duration = round(max([1.0, *end_candidates]), 3)
    beats, downbeats = beat_grid(tempo, int(signature["numerator"]), int(signature["denominator"]), duration)
    sections = _sections(loops, scenes, tempo)
    if not sections and scenes:
        assumptions.append("Hay escenas guardadas pero ninguna instancia las sitúa en el tiempo: la estructura se infiere.")
    if not master:
        assumptions.append("Sin audio maestro de SynthMate: la escucha usa una síntesis de MusicLens de las notas.")
    return {
        "source": snapshot.get("source", "synthmate"),
        "projectId": snapshot["projectId"],
        "revision": snapshot["projectRevision"],
        "duration": duration,
        "ppq": tempo.ppq,
        "wireScale": scale,
        "tempoChanges": [{"tick": t, "bpm": b, "seconds": round(tempo.seconds(t), 4)} for t, b in tempo.changes],
        "timeSignature": signature,
        "beats": beats,
        "downbeats": downbeats,
        "tracks": tracks,
        "sections": sections,
        "master": master,
        "assumptions": assumptions,
    }


def seconds_to_tick(timeline: dict, seconds: float) -> int:
    tempo = TempoMap(timeline["ppq"], tuple((c["tick"], c["bpm"]) for c in timeline["tempoChanges"]))
    return int(round(tempo.tick_at(seconds)))


def bar_of(timeline: dict, seconds: float) -> int:
    """1-based bar number of a time, from the downbeats."""
    return max(1, bisect_right(timeline["downbeats"], seconds + 1e-6))
