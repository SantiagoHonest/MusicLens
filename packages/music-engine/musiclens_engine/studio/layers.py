"""How layers are woven: activity per window, density, overlaps, complementarity and estimated prominence.

`tracks` items need: key, label, family, functions, regions (active regions), notes (dicts), levelVsMixDb.
`windows` are bars when the metre is known, otherwise fixed windows.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np

from ..activity import active_share

ACTIVE = 0.3


def activity_matrix(tracks: list[dict], windows: list[tuple[float, float]]) -> np.ndarray:
    """Share of each window (columns) in which each track (rows) is active."""
    return np.array([[active_share(t["regions"], a, b) for a, b in windows] for t in tracks]).reshape(
        len(tracks), len(windows)
    )


def _onsets_per_window(track: dict, windows: list[tuple[float, float]]) -> list[float]:
    starts = np.array([n["start"] for n in track["notes"]])
    return [round(float(((starts >= a) & (starts < b)).sum()) / max(b - a, 1e-6), 2) for a, b in windows]


def _register_per_window(track: dict, windows: list[tuple[float, float]]) -> list[float | None]:
    values = []
    for a, b in windows:
        pitches = [n["pitch"] for n in track["notes"] if a <= n["start"] < b]
        values.append(float(np.median(pitches)) if pitches else None)
    return values


def _entries_and_exits(active: np.ndarray, windows: list[tuple[float, float]]) -> tuple[list[float], list[float]]:
    entries, exits = [], []
    for index, on in enumerate(active):
        before = active[index - 1] if index else False
        if on and not before:
            entries.append(round(windows[index][0], 2))
        if before and not on:
            exits.append(round(windows[index][0], 2))
    return entries, exits


def pair_relation(a: np.ndarray, b: np.ndarray) -> dict:
    """Overlap (both active), alternation (exactly one) and complementarity of two activity rows."""
    both = float(np.mean(a & b)) if a.size else 0.0
    one = float(np.mean(a ^ b)) if a.size else 0.0
    either = float(np.mean(a | b)) if a.size else 0.0
    return {
        "overlap": round(both / either, 2) if either else 0.0,
        "alternation": round(one / either, 2) if either else 0.0,
        # Complementarity: when one stops the other tends to play, so together they cover the song.
        "complementarity": round(either - both, 2),
    }


def prominence(track: dict, onsets_per_second: float) -> dict:
    """Estimated perceptual prominence, with its factors. A heuristic, not a measurement of perception."""
    level = track.get("levelVsMixDb")
    register = np.median([n["pitch"] for n in track["notes"]]) if track["notes"] else None
    factors = {
        "level": None if level is None else float(np.clip((level + 24) / 24, 0, 1)),
        "register": None if register is None else float(np.clip((register - 40) / 45, 0, 1)),
        "activity": float(np.clip(onsets_per_second / 4, 0, 1)),
        "melodic": 1.0 if any(f["family"] == "melody" for f in track.get("functions", [])) else 0.0,
    }
    weights = {"level": 0.4, "register": 0.2, "activity": 0.15, "melodic": 0.25}
    known = {k: v for k, v in factors.items() if v is not None}
    total = sum(weights[k] for k in known)
    score = sum(weights[k] * v for k, v in known.items()) / total if total else 0.0
    return {"score": round(score, 2), "factors": factors, "weights": weights}


def analyze_layers(tracks: list[dict], windows: list[tuple[float, float]]) -> dict:
    matrix = activity_matrix(tracks, windows)
    active = matrix >= ACTIVE
    layers = []
    for index, track in enumerate(tracks):
        rates = _onsets_per_window(track, windows) if track["notes"] else [0.0] * len(windows)
        entries, exits = _entries_and_exits(active[index], windows)
        mean_rate = float(np.mean([r for r, on in zip(rates, active[index], strict=True) if on] or [0]))
        layers.append(
            {
                "key": track["key"],
                "label": track["label"],
                "family": track.get("family", "unclassified"),
                "functions": [f["function"] for f in track.get("functions", [])],
                "activity": [round(float(v), 2) for v in matrix[index]],
                "onsetsPerSecond": rates,
                "register": _register_per_window(track, windows) if track["notes"] else [None] * len(windows),
                "permanence": round(float(np.mean(active[index])), 2) if len(windows) else 0.0,
                "entries": entries,
                "exits": exits,
                "prominence": prominence(track, mean_rate),
            }
        )
    density = active.sum(axis=0).tolist() if len(tracks) else [0] * len(windows)
    pairs = []
    for i, j in combinations(range(len(tracks)), 2):
        relation = pair_relation(active[i], active[j])
        pairs.append({"tracks": [tracks[i]["key"], tracks[j]["key"]], **relation})
    pairs.sort(key=lambda p: -p["complementarity"])
    ranking = sorted(layers, key=lambda layer: -layer["prominence"]["score"])
    return {
        "windows": [[round(a, 3), round(b, 3)] for a, b in windows],
        "layers": layers,
        "density": density,
        "pairs": pairs[:40],
        "hierarchy": [layer["key"] for layer in ranking],
        "findings": _findings(layers, density, pairs, windows),
    }


def _findings(layers: list[dict], density: list[int], pairs: list[dict], windows: list) -> list[dict]:
    findings = []
    constant = [layer["label"] for layer in layers if layer["permanence"] >= 0.85]
    if constant:
        findings.append(
            {
                "kind": "detection",
                "title": "Capas que casi nunca se van",
                "body": f"{', '.join(constant)} suenan en al menos el 85 % de la canción: son el suelo del arreglo.",
                "evidence": {"permanence": {layer["key"]: layer["permanence"] for layer in layers}},
                "confidence": "media",
            }
        )
    if density and windows:
        peak = int(np.argmax(density))
        findings.append(
            {
                "kind": "measurement",
                "title": "Máxima densidad de capas",
                "body": f"{density[peak]} capas activas a la vez, a partir de {windows[peak][0]:.1f} s.",
                "start": windows[peak][0],
                "end": windows[peak][1],
                "evidence": {"density": density[peak]},
                "confidence": "alta",
            }
        )
    complementary = [p for p in pairs if p["alternation"] >= 0.6 and p["complementarity"] >= 0.3]
    if complementary:
        labels = {layer["key"]: layer["label"] for layer in layers}
        best = complementary[0]
        findings.append(
            {
                "kind": "inference",
                "title": "Capas que se turnan",
                "body": (
                    f"{labels[best['tracks'][0]]} y {labels[best['tracks'][1]]} rara vez coinciden: cuando una "
                    "calla, suena la otra. Así se mantiene la actividad sin acumular capas."
                ),
                "elements": best["tracks"],
                "evidence": best,
                "confidence": "media",
            }
        )
    return findings
