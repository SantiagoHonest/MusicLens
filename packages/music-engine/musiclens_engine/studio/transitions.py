"""Transitions: what happens before, during and after a change of musical idea.

Candidates are section boundaries plus clusters of entries and exits. Each one is described with measured deltas
(level, brightness, density, onsets) and detected events (layers in and out, chord change, silence, anticipation).
"""

from __future__ import annotations

import numpy as np

from ..activity import active_share
from ..features import mean_between

SPAN = 4.0  # seconds observed on each side
CORE = 1.0  # seconds around the boundary that form the transition itself


def _level(features: dict | None, name: str, a: float, b: float) -> float | None:
    if features is None or b <= a:
        return None
    value = float(mean_between(features[name], max(a, 0), b))
    return round(value, 1) if np.isfinite(value) else None


def _active(tracks: list[dict], a: float, b: float) -> set[str]:
    return {t["key"] for t in tracks if active_share(t["regions"], a, b) >= 0.3}


def describe_transition(time: float, *, tracks: list[dict], features: dict | None, onsets: np.ndarray,
                        chords: list[dict], silences: list[dict], duration: float, label: str | None = None) -> dict:
    before = (max(0.0, time - SPAN), max(0.0, time - CORE))
    core = (max(0.0, time - CORE), min(duration, time + CORE))
    after = (min(duration, time + CORE), min(duration, time + SPAN))
    layers_before, layers_after = _active(tracks, *before), _active(tracks, *after)
    labels = {t["key"]: t["label"] for t in tracks}

    def rate(a: float, b: float) -> float:
        return round(float(((onsets >= a) & (onsets < b)).sum()) / max(b - a, 1e-6), 2)

    def chord_at(t: float) -> str | None:
        found = next((c for c in chords if c["start"] <= t < c["end"]), None)
        return found["label"] if found else None

    measures = {
        "levelDb": [_level(features, "rms_db", *before), _level(features, "rms_db", *after)],
        "centroidHz": [_level(features, "centroid", *before), _level(features, "centroid", *after)],
        "onsetsPerSecond": [rate(*before), rate(*after)],
        "layers": [len(layers_before), len(layers_after)],
    }
    entering = sorted(layers_after - layers_before)
    exiting = sorted(layers_before - layers_after)
    anticipations = [
        t["key"] for t in tracks
        if t["key"] in entering and any(time - CORE * 2 <= r["start"] < time - 0.15 for r in t["regions"])
    ]
    overlaps = [t["key"] for t in tracks if t["key"] in exiting and any(r["end"] > time + 0.3 for r in t["regions"])]
    silence = next((s for s in silences if s["end"] > core[0] and s["start"] < core[1]), None)
    devices = []
    if entering:
        devices.append(f"Entran {', '.join(labels[k] for k in entering)}")
    if exiting:
        devices.append(f"Salen {', '.join(labels[k] for k in exiting)}")
    if silence:
        devices.append("Silencio o break justo en el cambio")
    if anticipations:
        devices.append(f"Anticipación: {', '.join(labels[k] for k in anticipations)} entra antes del cambio")
    if overlaps:
        devices.append(f"Superposición: {', '.join(labels[k] for k in overlaps)} sigue sonando tras el cambio")
    chord_change = chord_at(before[1] - 0.05) != chord_at(after[0] + 0.05)
    if chord_change:
        devices.append("Cambio de acorde")
    level = measures["levelDb"]
    if level[0] is not None and level[1] is not None and abs(level[1] - level[0]) >= 3:
        devices.append(f"Cambio de nivel de {level[1] - level[0]:+.1f} dB")
    bright = measures["centroidHz"]
    if bright[0] and bright[1] and abs(bright[1] - bright[0]) / bright[0] > 0.2:
        devices.append("Cambio de brillo (centroide espectral)")
    density_drop = measures["onsetsPerSecond"][0] > 0 and rate(*core) < 0.5 * measures["onsetsPerSecond"][0]
    if density_drop:
        devices.append("La densidad de ataques cae en el momento del cambio")
    return {
        "time": round(time, 2),
        "label": label,
        "before": [round(x, 2) for x in before],
        "core": [round(x, 2) for x in core],
        "after": [round(x, 2) for x in after],
        "entering": entering,
        "exiting": exiting,
        "anticipations": anticipations,
        "overlaps": overlaps,
        "silence": silence,
        "chordChange": chord_change,
        "measures": measures,
        "devices": devices,
    }


def transition_candidates(sections: list[dict], events: list[dict], min_gap: float = 6.0) -> list[tuple[float, str]]:
    """Section boundaries, plus times where at least two layers enter or leave together."""
    candidates = [(s["start"], f"Inicio de {s['label']}") for s in sections[1:]]
    changes = sorted(e["time"] for e in events if e["type"] in ("entry", "exit"))
    for index, time in enumerate(changes):
        group = [t for t in changes[index:] if t - time < 1.0]
        if len(group) >= 2 and all(abs(time - c[0]) > min_gap for c in candidates):
            candidates.append((time, "Cambio de capas"))
    return sorted(candidates)
