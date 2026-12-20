"""Derived readings shared by the interface, the mentor and MCP: comparison, rhythm, texture, sections."""

from __future__ import annotations

import numpy as np
from musiclens_engine import compare, rhythm
from musiclens_engine.features import FRAME_SECONDS, downsample, mean_between
from musiclens_engine.harmony import voice_motion
from musiclens_engine.types import Beat, Chord

from .library import Song

SERIES = {
    "rms_db": ("Nivel", "dB"),
    "centroid": ("Centroide espectral", "Hz"),
    "flux": ("Flujo espectral", "relativo"),
    "band_low": ("Graves (20–250 Hz)", "dB rel."),
    "band_mid": ("Medios (250–2000 Hz)", "dB rel."),
    "band_high": ("Agudos (2–11 kHz)", "dB rel."),
}


def audible_tracks(song: Song) -> list[dict]:
    """Layers worth comparing: real stems and transcriptions, without the original mix or residues."""
    return [
        track
        for track in song.tracks()
        if track["key"] != "original" and track["activity"].get("presence", "present") == "present"
    ]


def describe_region(song: Song, start: float, end: float) -> dict:
    tracks = [
        {
            "key": t["key"],
            "label": t["label"],
            "regions": t["activity"].get("regions", []),
            "notes": song.notes(t, start, end) if t["activeSource"] else [],
        }
        for t in audible_tracks(song)
    ]
    return compare.describe_region(
        start,
        end,
        features=song.features(),
        onsets=song.onsets(),
        chords=song.chords(),
        tracks=tracks,
        motifs=song.motifs(),
    )


def compare_ranges(song: Song, a: tuple[float, float], b: tuple[float, float]) -> dict:
    result = compare.compare_regions(describe_region(song, *a), describe_region(song, *b))
    labels = {
        motif["id"]: f"Motivo {motif['id'].split('#')[-1]} · {song.track(motif['trackKey'])['label']}"
        for motif in song.motifs()
    }
    for group in ("common", "added", "removed", "modified"):
        for item in result[group]:
            if item["kind"] == "motif":
                item["label"] = labels.get(item["ref"], item["label"])
    return result


def rhythm_reading(song: Song, start: float, end: float, track_key: str | None = None) -> dict:
    """Onset grid of the mix or of one layer. Empty grid when there are no reliable bars."""
    beats = [Beat(b["time"], b["index"], b["downbeat"], b["confidence"]) for b in song.beats()]
    beat_map = song.beat_map()
    clear = bool(beat_map["pulse"] and beat_map["pulse"]["clear"])
    layers = []
    for track in song.tracks():
        if track_key and track["key"] != track_key:
            continue
        if track["key"] == "original":
            onsets, method = [float(o) for o in song.onsets() if start <= o < end], "flujo espectral"
        elif track["activeSource"]:
            notes = [n for n in song.notes(track, start, end) if n["start"] >= start]
            onsets, method = rhythm.note_onsets([_as_note(n) for n in notes]), track["activeSource"]
        else:
            continue
        if onsets:
            layers.append(
                {
                    "trackKey": track["key"],
                    "label": track["label"],
                    "method": method,
                    "onsets": len(onsets),
                    "onsetsPerSecond": round(len(onsets) / max(end - start, 1e-6), 2),
                    "grid": rhythm.onset_grid(onsets, beats, start, end) if clear else None,
                }
            )
    return {
        "start": start,
        "end": end,
        "pulse": beat_map["pulse"],
        "tempo": beat_map["tempo"],
        "meterRegions": beat_map["meterRegions"],
        "layers": layers,
    }


def _as_note(note: dict):
    from musiclens_engine.types import Note

    return Note(note["start"], note["end"], note["pitch"])


def feature_series(song: Song, start: float, end: float, points: int = 400) -> dict:
    """Texture curves averaged down to at most `points` values, with explicit units."""
    features = song.features()
    if features is None:
        return {"hopSec": None, "start": start, "series": []}
    first, last = int(start / FRAME_SECONDS), int(end / FRAME_SECONDS) + 1
    factor = max(1, (last - first) // points)
    series = [
        {
            "name": name,
            "label": label,
            "unit": unit,
            "values": _json_values(downsample(features[name][first:last], factor)),
        }
        for name, (label, unit) in SERIES.items()
    ]
    hop = factor * FRAME_SECONDS
    count = len(series[0]["values"])
    onsets = song.onsets()
    # Density uses a 2 s window so the curve reads as activity instead of isolated hits.
    centers = start + (np.arange(count) + 0.5) * hop
    density = [float(((onsets >= c - 1) & (onsets < c + 1)).sum()) / 2 for c in centers]
    series.append({"name": "density", "label": "Densidad de ataques", "unit": "ataques/s", "values": density})
    return {"hopSec": hop, "start": first * FRAME_SECONDS, "series": series}


def _json_values(values: np.ndarray) -> list[float | None]:
    return [round(float(v), 3) if np.isfinite(v) else None for v in values]


def section_profile(song: Song) -> list[dict]:
    """Objective description of each section, for the overview and the mentor."""
    features = song.features()
    profiles = []
    for section in song.sections():
        start, end = section["start"], section["end"]
        active = [
            {"key": t["key"], "label": t["label"], "activeShare": round(_active_share(t, start, end), 2)}
            for t in audible_tracks(song)
            if _active_share(t, start, end) >= compare.ACTIVE
        ]
        profiles.append(
            {
                **section,
                "bars": _bars_between(song, start, end),
                "activeTracks": active,
                "loudnessDb": round(float(mean_between(features["rms_db"], start, end)), 1) if features else None,
            }
        )
    return profiles


def _active_share(track: dict, start: float, end: float) -> float:
    from musiclens_engine.activity import active_share

    return active_share(track["activity"].get("regions", []), start, end)


def _bars_between(song: Song, start: float, end: float) -> dict | None:
    first, last = song.bar_at(start), song.bar_at(end - 0.1)
    return {"from": first, "to": last} if first and last else None


def chords_with_motion(song: Song) -> list[dict]:
    chords = song.chords()
    for index, after in enumerate(chords):
        before = chords[index - 1] if index else None
        motion = None
        if before and "N" not in (before["label"], after["label"]):
            motion = voice_motion(
                *(Chord(c["start"], c["end"], c["label"], evidence=c["evidence"]) for c in (before, after))
            )
        after["motionFromPrevious"] = motion
    return chords


def suggested_questions(song: Song) -> list[str]:
    """Questions built only from what the analysis found in this song."""
    questions = []
    sections = song.sections()
    for index, section in enumerate(sections):
        base = section["label"].rstrip("'")
        earlier = next((s for s in sections[:index] if s["label"].rstrip("'") == base), None)
        if earlier and earlier["label"] != section["label"]:
            questions.append(f"¿Qué cambia entre {earlier['label']} y {section['label']}?")
            break
    if any(track["key"] == "stem:bass" for track in audible_tracks(song)):
        questions.append("¿Qué función cumple el bajo?")
    changes = [e for e in song.events() if e["type"] == "spectral" and e["description"].startswith("Sube")]
    if changes:
        questions.append(f"¿Qué ocurre alrededor de {format_time(changes[0]['time'])}, donde cambia la textura?")
    if song.motifs():
        questions.append("¿Cómo se transforma el motivo principal?")
    if sections:
        questions.append("¿Cómo aplico este principio en SynthMate?")
    return questions[:5]


def format_time(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"
