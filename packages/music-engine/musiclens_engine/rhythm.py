"""Beat map, metre and rhythmic description. Uncertainty is kept: no default 4/4, no fixed tempo."""

from __future__ import annotations

from collections import Counter

import numpy as np

from . import meter
from .features import HOP, SAMPLE_RATE, detect_onsets
from .types import Beat, Note

# A beat is steady when its length differs less than 12 % from the previous one.
STEADY_CHANGE = 0.12
MIN_STEADY_SHARE = 0.7
MIN_PULSE_SCORE = 0.35


def track_beats_fallback(onset_strength: np.ndarray) -> dict:
    """librosa beat tracking, used when the neural model is missing. It cannot find downbeats."""
    import librosa

    _, frames = librosa.beat.beat_track(onset_envelope=onset_strength, sr=SAMPLE_RATE, hop_length=HOP, trim=False)
    times = librosa.frames_to_time(frames, sr=SAMPLE_RATE, hop_length=HOP)
    return {"beats": times.tolist(), "downbeats": [], "scores": []}


def build_beat_map(raw: dict, onset_strength: np.ndarray) -> dict:
    """Turn raw beat times into indexed beats, metre regions, a tempo curve and a pulse verdict."""
    times = np.asarray(raw["beats"], dtype=float)
    scores = raw.get("scores") or []
    downbeats = np.asarray(raw.get("downbeats", []), dtype=float)
    pulse = assess_pulse(times, scores, onset_strength)
    beats = [
        Beat(
            time=round(float(time), 4),
            index=index,
            downbeat=bool(len(downbeats) and np.abs(downbeats - time).min() < 0.04),
            confidence=scores[index] if index < len(scores) else None,
        )
        for index, time in enumerate(times)
    ]
    return {
        "beats": beats,
        "meterRegions": infer_meter_regions(beats) if pulse["clear"] else [],
        "tempo": tempo_summary(times) if pulse["clear"] else None,
        "pulse": pulse,
    }


def assess_pulse(times: np.ndarray, scores: list[float], onset_strength: np.ndarray) -> dict:
    """Decide whether the beats describe a steady pulse, and say why."""
    if len(times) < 8:
        return {"clear": False, "reason": "Hay muy pocos pulsos detectados.", "steadyShare": None, "score": None}
    intervals = np.diff(times)
    # Comparing neighbours tolerates gradual tempo change but not erratic spacing.
    steady_share = float(np.mean(np.abs(np.diff(intervals)) / intervals[1:] < STEADY_CHANGE))
    score = float(np.median(scores)) if scores else None
    onsets = detect_onsets(onset_strength)
    support = float(np.mean([np.abs(onsets - time).min() < 0.07 for time in times])) if len(onsets) else 0.0
    reason = None
    if steady_share < MIN_STEADY_SHARE:
        reason = "La distancia entre pulsos varía demasiado."
    elif score is not None and score < MIN_PULSE_SCORE:
        reason = "El modelo asigna poca activación a los pulsos."
    elif support < 0.25:
        reason = "Muy pocos ataques coinciden con los pulsos."
    return {
        "clear": reason is None,
        "reason": reason,
        "steadyShare": round(steady_share, 3),
        "score": round(score, 3) if score is not None else None,
        "onsetSupport": round(support, 3),
    }


def infer_meter_regions(beats: list[Beat]) -> list[dict]:
    """Count beats between downbeats. The denominator stays null: audio alone does not reveal it."""
    positions = [beat.index for beat in beats if beat.downbeat]
    if len(positions) < 3:
        return []
    lengths = np.diff(positions)
    regions: list[dict] = []
    for position, length in zip(positions[:-1], lengths, strict=True):
        if not regions or regions[-1]["numerator"] != int(length):
            regions.append({"start": beats[position].time, "numerator": int(length), "bars": 0})
        regions[-1]["bars"] += 1
    main = Counter(lengths.tolist()).most_common(1)[0]
    # A single odd bar is more often a tracking slip than a metre change.
    stable = [region for region in regions if region["bars"] >= 3 or region["numerator"] == main[0]]
    merged: list[dict] = []
    for region in stable:
        if merged and merged[-1]["numerator"] == region["numerator"]:
            merged[-1]["bars"] += region["bars"]
        else:
            merged.append(dict(region))
    agreement = round(main[1] / len(lengths), 3)
    return [{**region, "denominator": None, "source": "inferred", "agreement": agreement} for region in merged]


def tempo_summary(times: np.ndarray) -> dict | None:
    if len(times) < 3:
        return None
    tempi = 60 / np.diff(times)
    window = min(5, len(tempi))
    smooth = np.array([np.median(tempi[max(0, i - window // 2) : i + window // 2 + 1]) for i in range(len(tempi))])
    low, high = np.percentile(smooth, [5, 95])
    return {
        "median": round(float(np.median(tempi)), 1),
        "min": round(float(low), 1),
        "max": round(float(high), 1),
        "stable": bool((high - low) / np.median(smooth) < 0.04),
        "curve": [
            {"time": round(float(t), 2), "bpm": round(float(b), 1)} for t, b in zip(times[:-1], smooth, strict=True)
        ],
    }


# --- User corrections to the beat map ---------------------------------------------------


def set_downbeat(beats: list[Beat], time: float, numerator: int) -> list[Beat]:
    """Restart bar counting at the beat nearest to `time`, with `numerator` beats per bar."""
    if not beats:
        return beats
    anchor = min(range(len(beats)), key=lambda i: abs(beats[i].time - time))
    return [
        Beat(b.time, i, (i - anchor) % numerator == 0 if i >= anchor else b.downbeat, b.confidence)
        for i, b in enumerate(beats)
    ]


def regular_grid(beats: list[Beat], start: float, end: float, bpm: float, numerator: int) -> list[Beat]:
    """Replace the beats between `start` and `end` with an even grid."""
    period = 60 / bpm
    grid = [Beat(round(start + i * period, 4), 0, i % numerator == 0) for i in range(int((end - start) / period) + 1)]
    kept = [b for b in beats if b.time < start - period / 2 or b.time > end + period / 2]
    merged = sorted(kept + grid, key=lambda b: b.time)
    return [Beat(b.time, i, b.downbeat, b.confidence) for i, b in enumerate(merged)]


def scale_tempo(beats: list[Beat], factor: str) -> list[Beat]:
    """Fix the usual octave error: keep every other beat, or insert midpoints."""
    if factor == "halve":
        kept = beats[::2]
        return [Beat(b.time, i, b.downbeat, b.confidence) for i, b in enumerate(kept)]
    doubled: list[Beat] = []
    for current, following in zip(beats, [*beats[1:], None], strict=True):
        doubled.append(current)
        if following:
            doubled.append(Beat(round((current.time + following.time) / 2, 4), 0))
    return [Beat(b.time, i, b.downbeat, b.confidence) for i, b in enumerate(doubled)]


# --- Description ------------------------------------------------------------------------


def onset_grid(onsets: list[float], beats: list[Beat], start: float, end: float) -> dict | None:
    """Fold onsets onto one bar. `strength` is how often each step is hit, from 0 to 1. The subdivision (3 or 4
    steps per beat) comes from the onsets, and syncopation uses metric weights (see `meter`)."""
    inside = [beat for beat in beats if start - 1e-3 <= beat.time < end]
    downbeat_indexes = [i for i, beat in enumerate(inside) if beat.downbeat]
    if len(inside) < 4 or len(downbeat_indexes) < 2:
        return None
    beats_per_bar = Counter(np.diff(downbeat_indexes).tolist()).most_common(1)[0][0]
    positions_per_bar = _positions_per_bar(onsets, inside, downbeat_indexes, beats_per_bar)
    if not positions_per_bar:
        return None
    subdivisions = meter.choose_subdivision([p for bar in positions_per_bar for p in bar])
    steps = beats_per_bar * subdivisions
    bar_sets = [{int(round(p * subdivisions)) % steps for p in bar} for bar in positions_per_bar]
    hits = np.zeros(steps)
    for hit in bar_sets:
        for step in hit:
            hits[step] += 1
    placed = [int(round(p * subdivisions)) % steps for bar in positions_per_bar for p in bar]
    strength = hits / len(bar_sets)
    return {
        "beatsPerBar": beats_per_bar,
        "subdivisions": subdivisions,
        "bars": len(bar_sets),
        "strength": strength.round(3).tolist(),
        "syncopation": meter.summarize(bar_sets, meter.metric_weights(beats_per_bar, subdivisions)),
        "offbeatShare": round(float(np.mean([s % subdivisions != 0 for s in placed])), 3) if placed else 0.0,
    }


def _positions_per_bar(onsets: list[float], inside: list[Beat], downbeat_indexes: list[int],
                       beats_per_bar: int) -> list[list[float]]:
    """For each complete bar, the onset positions in beats from its downbeat (0 <= position < beats_per_bar)."""
    bars = []
    for first in downbeat_indexes:
        bar = inside[first : first + beats_per_bar + 1]
        if len(bar) < beats_per_bar:
            continue
        edges = [beat.time for beat in bar]
        if len(edges) == beats_per_bar:
            edges.append(2 * edges[-1] - edges[-2])
        bars.append([float(np.interp(onset, edges, np.arange(beats_per_bar + 1)))
                     for onset in onsets if edges[0] - 0.04 <= onset < edges[-1] - 0.04])
    return bars


def note_onsets(notes: list[Note]) -> list[float]:
    """Onsets with simultaneous notes counted once."""
    onsets: list[float] = []
    for note in sorted(notes, key=lambda n: n.start):
        if not onsets or note.start - onsets[-1] > 0.03:
            onsets.append(note.start)
    return onsets
