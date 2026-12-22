"""Register and space. Two independent readings that are never mixed:

- musical register: the pitches the transcription found (MIDI numbers);
- spectral content: where the energy of each stem lies (octave bands, dB), measured on the audio.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np

from .spectrum import BAND_CENTERS

MASKING_DB = 6.0
ACTIVE_DB = -50.0


def pitch_register(notes: list[dict]) -> dict | None:
    if not notes:
        return None
    pitches = np.array([n["pitch"] for n in notes])
    weights = np.array([max(n["end"] - n["start"], 0.05) for n in notes])
    histogram = np.bincount(pitches, weights=weights, minlength=128)[:128]
    return {
        "low": int(np.percentile(pitches, 10)),
        "median": float(np.median(pitches)),
        "high": int(np.percentile(pitches, 90)),
        "histogram": {int(p): round(float(v), 2) for p, v in enumerate(histogram) if v > 0},
    }


def range_overlap(a: dict, b: dict) -> float:
    """Share of the narrower range that the other range also covers (p10–p90)."""
    low, high = max(a["low"], b["low"]), min(a["high"], b["high"])
    narrower = min(a["high"] - a["low"], b["high"] - b["low"]) or 1
    return round(max(0, high - low) / narrower, 2)


def spectral_profile(db: np.ndarray, frames: slice | None = None) -> list[float]:
    """Mean energy per band over active frames (dB)."""
    values = db[frames] if frames is not None else db
    if values.size == 0:
        return [float("nan")] * len(BAND_CENTERS)
    loud = values.max(axis=1) > ACTIVE_DB
    chosen = values[loud] if loud.any() else values
    return [round(float(10 * np.log10(np.mean(10 ** (chosen[:, i] / 10)) + 1e-12)), 1) for i in range(values.shape[1])]


def masking_candidates(profiles: dict[str, list[float]], labels: dict[str, str]) -> list[dict]:
    """Bands where two stems are both loud and within 6 dB of each other: they compete for the same space."""
    found = []
    for a, b in combinations(profiles, 2):
        bands = [
            BAND_CENTERS[i]
            for i, (x, y) in enumerate(zip(profiles[a], profiles[b], strict=True))
            if np.isfinite(x) and np.isfinite(y) and x > ACTIVE_DB and y > ACTIVE_DB and abs(x - y) <= MASKING_DB
            and max(x, y) >= max(max(profiles[a]), max(profiles[b])) - 18
        ]
        if bands:
            found.append({"tracks": [a, b], "labels": [labels.get(a, a), labels.get(b, b)], "bands": bands})
    return sorted(found, key=lambda f: -len(f["bands"]))


def analyze_register(tracks: list[dict], spectra: dict[str, np.ndarray], frame_seconds: float,
                     start: float, end: float | None, extra_labels: dict[str, str] | None = None) -> dict:
    """`tracks`: key, label, family, notes. `spectra`: band dB matrices (frames, bands) per audio track.

    `extra_labels` names the spectra of tracks that have no pitch reading (drums have a spectrum, not a register).
    """
    pitch = {}
    for track in tracks:
        reading = pitch_register(track["notes"])
        if reading:
            pitch[track["key"]] = reading
    overlaps = [
        {"tracks": [a, b], "share": range_overlap(pitch[a], pitch[b])}
        for a, b in combinations(pitch, 2)
        if range_overlap(pitch[a], pitch[b]) > 0
    ]
    first = int(start / frame_seconds)
    last = None if end is None else int(np.ceil(end / frame_seconds))
    profiles = {key: spectral_profile(db, slice(first, last)) for key, db in spectra.items()}
    labels = {**(extra_labels or {}), **{t["key"]: t["label"] for t in tracks}}
    ordered = sorted(pitch.items(), key=lambda item: item[1]["median"])
    separation = [
        {"lower": a, "upper": b, "semitones": round(pb["median"] - pa["median"], 1)}
        for (a, pa), (b, pb) in zip(ordered[:-1], ordered[1:], strict=False)
    ]
    return {
        "pitch": {"unit": "MIDI", "tracks": pitch, "overlaps": overlaps, "separation": separation},
        "spectral": {
            "unit": "dB",
            "bands": BAND_CENTERS,
            "tracks": profiles,
            "mix": profiles.get("original"),
            "masking": masking_candidates({k: v for k, v in profiles.items() if k != "original"}, labels),
        },
        "limitations": [
            "El registro musical sale de la transcripción; el contenido espectral, del audio de cada stem.",
            "El enmascaramiento es una hipótesis: dos fuentes fuertes en la misma banda pueden competir.",
            "Si un stem mezcla varios instrumentos, su perfil espectral también.",
        ],
    }
