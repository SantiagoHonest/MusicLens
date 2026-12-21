"""Rhythm microscope: patterns per bar, accents, microtiming, repetition and interaction between layers.

Deviations from the grid are measured against the detected beats. Large isolated deviations are flagged as
possible detection errors instead of being reported as groove.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from .. import meter

DETECTION_ERROR_MS = 90


def _bars(beats: list[dict], start: float, end: float) -> list[tuple[list[float], int]]:
    """Each bar as its beat edges (with the closing edge) and its number of beats."""
    inside = [b for b in beats if start - 1e-3 <= b["time"] < end + 4]
    downs = [i for i, b in enumerate(inside) if b["downbeat"]]
    bars = []
    for first, following in zip(downs[:-1], downs[1:], strict=False):
        edges = [b["time"] for b in inside[first : following + 1]]
        if edges[0] >= end or len(edges) < 3:
            continue
        bars.append((edges, following - first))
    return bars


def _positions(onsets: list[dict], bars: list[tuple[list[float], int]]) -> list[float]:
    """Onset positions in beats from their bar's downbeat, to choose the subdivision."""
    found = []
    for edges, _ in bars:
        found += [float(np.interp(o["time"], edges, np.arange(len(edges))))
                  for o in onsets if edges[0] - 0.05 <= o["time"] < edges[-1] - 0.05]
    return found


def place_onsets(onsets: list[dict], bars: list[tuple[list[float], int]], subdivisions: int) -> list[dict]:
    """Position of each onset in its bar: step on the grid and signed deviation in milliseconds."""
    placed = []
    for number, (edges, beats_per_bar) in enumerate(bars):
        steps = beats_per_bar * subdivisions
        for onset in onsets:
            if not edges[0] - 0.05 <= onset["time"] < edges[-1] - 0.05:
                continue
            position = float(np.interp(onset["time"], edges, np.arange(len(edges))))
            step = int(round(position * subdivisions))
            grid_time = float(np.interp(step / subdivisions, np.arange(len(edges)), edges))
            placed.append(
                {
                    "bar": number,
                    "step": step % steps,
                    "deviationMs": round((onset["time"] - grid_time) * 1000, 1),
                    "velocity": onset.get("velocity"),
                    "time": round(onset["time"], 3),
                }
            )
    return placed


def _pattern_strings(placed: list[dict], bar_count: int, steps: int) -> list[str]:
    rows = [["."] * steps for _ in range(bar_count)]
    for item in placed:
        if item["step"] < steps:
            rows[item["bar"]][item["step"]] = "x"
    return ["".join(row) for row in rows]


def layer_pattern(onsets: list[dict], bars: list[tuple[list[float], int]]) -> dict | None:
    if not bars:
        return None
    beats_per_bar = Counter(n for _, n in bars).most_common(1)[0][0]
    subdivisions = meter.choose_subdivision(_positions(onsets, bars))
    steps = beats_per_bar * subdivisions
    placed = place_onsets(onsets, bars, subdivisions)
    hits = np.zeros(steps)
    deviations: list[list[float]] = [[] for _ in range(steps)]
    velocities: list[list[float]] = [[] for _ in range(steps)]
    for item in placed:
        if item["step"] < steps:
            hits[item["step"]] += 1
            deviations[item["step"]].append(item["deviationMs"])
            if item["velocity"] is not None:
                velocities[item["step"]].append(item["velocity"])
    patterns = _pattern_strings(placed, len(bars), steps)
    common, repeats = Counter(patterns).most_common(1)[0] if patterns else ("", 0)
    suspicious = [i for i in placed if abs(i["deviationMs"]) > DETECTION_ERROR_MS]
    return {
        "beatsPerBar": beats_per_bar,
        "subdivisions": subdivisions,
        "syncopation": _syncopation(placed, len(bars), beats_per_bar, subdivisions),
        "bars": len(bars),
        "strength": (hits / max(len(bars), 1)).round(3).tolist(),
        "accent": [round(float(np.mean(v)), 1) if v else None for v in velocities],
        "microtimingMs": [round(float(np.mean(d)), 1) if d else None for d in deviations],
        "microtimingSpreadMs": [round(float(np.std(d)), 1) if len(d) > 1 else None for d in deviations],
        "mostCommonPattern": common,
        "patternRepetition": round(repeats / max(len(patterns), 1), 2),
        "variations": len(set(patterns)),
        "patterns": patterns[:64],
        "possibleDetectionErrors": suspicious[:20],
        "onsets": placed[:2000],
    }


def _syncopation(placed: list[dict], bar_count: int, beats_per_bar: int, subdivisions: int) -> dict:
    """Metric syncopation over bars of the common length; the accent is checked when velocities exist."""
    steps = beats_per_bar * subdivisions
    bars: list[set[int]] = [set() for _ in range(bar_count)]
    velocities: dict[tuple[int, int], float] = {}
    for item in placed:
        if item["step"] < steps:
            bars[item["bar"]].add(item["step"])
            if item["velocity"] is not None:
                key = (item["bar"], item["step"])
                velocities[key] = max(velocities.get(key, 0.0), float(item["velocity"]))
    return meter.summarize(bars, meter.metric_weights(beats_per_bar, subdivisions), velocities or None)


def coincidence(a: list[float], b: list[float], tolerance: float = 0.04) -> float | None:
    if not a or not b:
        return None
    other = np.array(sorted(b))
    hits = sum(np.min(np.abs(other - t)) <= tolerance for t in a)
    return round(hits / len(a), 2)


def dominant_period(onsets: list[float]) -> float | None:
    gaps = np.diff(sorted(onsets))
    gaps = gaps[(gaps > 0.06) & (gaps < 2.5)]
    return float(np.median(gaps)) if gaps.size else None


def polyrhythm_candidate(onsets: list[float], beat: float | None) -> dict | None:
    """A layer whose regular period relates to the beat as 3:2, 3:4 or 2:3: a cross-rhythm candidate."""
    period = dominant_period(onsets)
    if not period or not beat:
        return None
    ratio = beat / period
    for label, value in (("3:2", 1.5), ("2:3", 2 / 3), ("3:4", 0.75), ("4:3", 4 / 3), ("3:1", 3.0)):
        if abs(ratio - value) < 0.04:
            return {"ratio": label, "periodSeconds": round(period, 3)}
    return None


def analyze_rhythm(layers: list[dict], beats: list[dict], start: float, end: float) -> dict:
    """`layers`: key, label, family, onsets (dicts with time and optional velocity)."""
    bars = _bars(beats, start, end)
    times = np.array([b["time"] for b in beats])
    beat = float(np.median(np.diff(times))) if len(times) > 2 else None
    readings = []
    for layer in layers:
        pattern = layer_pattern(layer["onsets"], bars) if bars else None
        onset_times = [o["time"] for o in layer["onsets"]]
        readings.append(
            {
                "key": layer["key"],
                "label": layer["label"],
                "family": layer.get("family"),
                "onsetCount": len(onset_times),
                "onsetsPerSecond": round(len(onset_times) / max(end - start, 1e-6), 2),
                "pattern": pattern,
                "polyrhythm": polyrhythm_candidate(onset_times, beat),
            }
        )
    bass = next((r for r, layer in zip(readings, layers, strict=True) if layer.get("family") == "bass"), None)
    drums = next((r for r, layer in zip(readings, layers, strict=True) if layer.get("family") == "percussion"), None)
    interaction = None
    if bass and drums:
        bass_onsets = [o["time"] for o in next(x for x in layers if x["key"] == bass["key"])["onsets"]]
        drum_onsets = [o["time"] for o in next(x for x in layers if x["key"] == drums["key"])["onsets"]]
        interaction = {
            "bass": bass["key"],
            "drums": drums["key"],
            "bassOnDrums": coincidence(bass_onsets, drum_onsets),
            "drumsOnBass": coincidence(drum_onsets, bass_onsets),
        }
    return {
        "start": start,
        "end": end,
        "beatSeconds": round(beat, 3) if beat else None,
        "hasBars": bool(bars),
        "layers": readings,
        "bassDrums": interaction,
        "limitations": [
            "La rejilla depende del pulso y los compases detectados; la subdivisión (binaria o ternaria) se elige "
            "según dónde caen los ataques.",
            "La síncopa usa pesos métricos: un ataque débil seguido de silencio en una posición más fuerte. Sin "
            "velocidades no se comprueba el acento.",
            f"Desviaciones de más de {DETECTION_ERROR_MS} ms aisladas se marcan como posible error de detección.",
        ],
    }
