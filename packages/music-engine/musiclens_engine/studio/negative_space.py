"""Negative space: silences, pauses, gaps in layers, rhythmic holes and drops in density.

Silence is a compositional resource: this reading shows where the music breathes and how much.
"""

from __future__ import annotations

import numpy as np

MIN_GAP = 2.0


def layer_gaps(regions: list[dict], duration: float, min_gap: float = MIN_GAP) -> list[dict]:
    """Periods inside the song where a layer that plays elsewhere is silent."""
    gaps, cursor = [], None
    for region in sorted(regions, key=lambda r: r["start"]):
        if cursor is not None and region["start"] - cursor >= min_gap:
            gaps.append({"start": round(cursor, 2), "end": round(region["start"], 2)})
        cursor = region["end"] if cursor is None else max(cursor, region["end"])
    return gaps


def melodic_rests(notes: list[dict], beat: float | None) -> list[dict]:
    """Rests longer than one beat between consecutive notes of a line: the breath between phrases."""
    threshold = beat or 0.6
    ordered = sorted(notes, key=lambda n: n["start"])
    rests = []
    for previous, following in zip(ordered[:-1], ordered[1:], strict=False):
        if following["start"] - previous["end"] >= threshold:
            rests.append({"start": round(previous["end"], 2), "end": round(following["start"], 2)})
    return rests


def density_valleys(windows: list[tuple[float, float]], density: list[int]) -> list[dict]:
    """Windows with at least two layers fewer than both neighbours' average."""
    valleys = []
    for index in range(1, len(density) - 1):
        neighbours = (density[index - 1] + density[index + 1]) / 2
        if neighbours - density[index] >= 2:
            valleys.append(
                {"start": windows[index][0], "end": windows[index][1], "layers": density[index], "around": neighbours}
            )
    return valleys


def rhythmic_holes(strength: list[float]) -> list[int]:
    """Grid steps a pattern never plays although the beats around it do: deliberate holes."""
    holes = []
    for step, value in enumerate(strength):
        left, right = strength[step - 1], strength[(step + 1) % len(strength)]
        if value == 0 and (left >= 0.5 or right >= 0.5):
            holes.append(step)
    return holes


def analyze_negative_space(*, silences: list[dict], tracks: list[dict], windows: list[tuple[float, float]],
                           density: list[int], sections: list[dict], duration: float, beat: float | None) -> dict:
    gaps = {t["key"]: layer_gaps(t["regions"], duration) for t in tracks}
    rests = {t["key"]: melodic_rests(t["notes"], beat) for t in tracks if t.get("melodic") and t["notes"]}
    valleys = density_valleys(windows, density)
    per_section = []
    for section in sections:
        a, b = section["start"], section["end"]
        quiet = sum(max(0.0, min(b, s["end"]) - max(a, s["start"])) for s in silences)
        inside = [d for (wa, _), d in zip(windows, density, strict=True) if a <= wa < b]
        per_section.append(
            {
                "id": section["id"],
                "label": section["label"],
                "silenceShare": round(quiet / max(b - a, 1e-6), 3),
                "meanLayers": round(float(np.mean(inside)), 2) if inside else None,
            }
        )
    total_silence = sum(s["end"] - s["start"] for s in silences)
    return {
        "silences": silences,
        "silenceShare": round(total_silence / max(duration, 1e-6), 3),
        "layerGaps": gaps,
        "melodicRests": rests,
        "densityValleys": valleys,
        "sections": per_section,
        "limitations": ["El silencio se mide en la mezcla por debajo de -55 dB; un silencio con reverberación no cuenta."],
    }
