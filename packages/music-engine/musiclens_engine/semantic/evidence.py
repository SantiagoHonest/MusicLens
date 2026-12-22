"""Measured evidence between two representations (stems, transcriptions, native layers).

Nothing here decides identity: it only measures how much two note lists and two activity maps coincide, so that
`elements.py` can classify the relation with explicit, testable rules.
"""

from __future__ import annotations

from bisect import bisect_left

import numpy as np

# Search window for the nearest onset. The tolerance actually used is adapted per pair (see `onset_tolerance`).
SEARCH_SECONDS = 0.12
MIN_TOLERANCE = 0.03
MAX_TOLERANCE = 0.08


def _index_by_pitch(notes: list[dict]) -> dict[int, list[float]]:
    index: dict[int, list[float]] = {}
    for note in notes:
        index.setdefault(note["pitch"], []).append(note["start"])
    for starts in index.values():
        starts.sort()
    return index


def _nearest(starts: list[float], time: float) -> float | None:
    """Distance to the closest onset in a sorted list, or None if nothing lies inside the search window."""
    position = bisect_left(starts, time)
    best = min((abs(starts[i] - time) for i in (position - 1, position) if 0 <= i < len(starts)), default=None)
    return best if best is not None and best <= SEARCH_SECONDS else None


def onset_tolerance(a: list[dict], b: list[dict]) -> float:
    """Tolerance adapted to this pair: two models can disagree systematically by a few tens of milliseconds.

    Uses the spread of onset differences between same-pitch neighbours (median + 2.5·MAD), clamped to
    [30 ms, 80 ms]. With too few neighbours it falls back to 50 ms, the value validated on the fixtures.
    """
    index = _index_by_pitch(b)
    offsets = [d for note in a if (d := _nearest(index.get(note["pitch"], []), note["start"])) is not None]
    if len(offsets) < 8:
        return 0.05
    values = np.array(offsets)
    median = float(np.median(values))
    mad = float(np.median(np.abs(values - median)))
    return float(np.clip(median + 2.5 * mad + 0.01, MIN_TOLERANCE, MAX_TOLERANCE))


def note_match(a: list[dict], b: list[dict], tolerance: float | None = None) -> dict:
    """Share of the notes of A that B also has: same pitch (exact) or one or two octaves apart (octave).

    Coverage is reported in both directions because a catch-all stem can contain all of an instrument while the
    instrument contains only a small part of the stem.
    """
    if not a or not b:
        return {"tolerance": tolerance, "exactA": 0.0, "exactB": 0.0, "octaveA": 0.0, "octaveB": 0.0,
                "durationRatio": None, "notesA": len(a), "notesB": len(b)}
    tolerance = tolerance if tolerance is not None else onset_tolerance(a, b)
    index_a, index_b = _index_by_pitch(a), _index_by_pitch(b)

    def share(source: list[dict], other: dict[int, list[float]], shifts: tuple[int, ...]) -> float:
        hits = 0
        for note in source:
            for shift in shifts:
                distance = _nearest(other.get(note["pitch"] + shift, []), note["start"])
                if distance is not None and distance <= tolerance:
                    hits += 1
                    break
        return hits / len(source)

    octaves = (12, -12, 24, -24)
    return {
        "tolerance": round(tolerance, 3),
        "exactA": round(share(a, index_b, (0,)), 3),
        "exactB": round(share(b, index_a, (0,)), 3),
        "octaveA": round(share(a, index_b, octaves), 3),
        "octaveB": round(share(b, index_a, octaves), 3),
        "durationRatio": round(_duration_ratio(a, b), 2),
        "notesA": len(a),
        "notesB": len(b),
    }


def _duration_ratio(a: list[dict], b: list[dict]) -> float:
    median = lambda notes: float(np.median([n["end"] - n["start"] for n in notes]))  # noqa: E731
    return median(a) / max(median(b), 1e-3)


def region_seconds(regions: list[dict]) -> float:
    return sum(r["end"] - r["start"] for r in regions)


def region_overlap(a: list[dict], b: list[dict]) -> dict:
    """Seconds both are active, and that time as a share of each one's activity."""
    both = 0.0
    for x in a:
        for y in b:
            both += max(0.0, min(x["end"], y["end"]) - max(x["start"], y["start"]))
    seconds_a, seconds_b = region_seconds(a), region_seconds(b)
    return {
        "seconds": round(both, 2),
        "shareA": round(both / seconds_a, 3) if seconds_a else 0.0,
        "shareB": round(both / seconds_b, 3) if seconds_b else 0.0,
    }


def register(notes: list[dict]) -> dict | None:
    """Percentiles of pitch: the predominant band (10–90) and the full extent."""
    if len(notes) < 3:
        return None
    pitches = np.array([n["pitch"] for n in notes])
    return {
        "p10": int(np.percentile(pitches, 10)), "p50": int(np.median(pitches)), "p90": int(np.percentile(pitches, 90)),
        "min": int(pitches.min()), "max": int(pitches.max()),
    }
