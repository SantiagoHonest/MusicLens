"""Motif DNA: how each occurrence of a motif relates to the reference.

The motif finder already gives transposition, similarity and which aspects differ. This module names the
transformation and adds the shape (contour, intervals, rhythm) needed to draw and compare occurrences.
"""

from __future__ import annotations

import numpy as np


def classify(occurrence: dict) -> list[str]:
    """Transformation labels from measured differences. Several can apply at once."""
    diff = occurrence["differences"]
    labels = []
    if not diff["pitch"] and not diff["rhythm"]:
        labels.append("literal" if occurrence["transposition"] == 0 else "transposed")
    else:
        if occurrence["transposition"]:
            labels.append("transposed")
        if diff["pitch"]:
            labels.append("intervalVariation")
        if diff["rhythm"]:
            labels.append("rhythmVariation")
    ratio = diff.get("speedRatio") or 1
    if ratio >= 1.3:
        labels.append("contraction")
    elif ratio <= 0.77:
        labels.append("expansion")
    if diff["register"]:
        labels.append("registerShift")
    return labels


LABELS = {
    "literal": "Repetición literal",
    "transposed": "Transposición",
    "intervalVariation": "Variación interválica",
    "rhythmVariation": "Variación rítmica",
    "contraction": "Contracción (más rápido)",
    "expansion": "Expansión (más lento)",
    "registerShift": "Cambio de octava",
}


def occurrence_notes(line: list[dict], occurrence: dict) -> list[dict]:
    return [
        {"start": n["start"], "end": n["end"], "pitch": n["pitch"]}
        for n in line
        if occurrence["start"] - 0.01 <= n["start"] <= occurrence["end"] + 0.01
    ]


def analyze_motif(motif: dict, line: list[dict], duration: float) -> dict:
    occurrences = []
    for index, occurrence in enumerate(motif["occurrences"]):
        kinds = classify(occurrence)
        occurrences.append(
            {
                "index": index,
                **occurrence,
                "transformations": [{"id": k, "label": LABELS[k]} for k in kinds],
                "notes": occurrence_notes(line, occurrence),
            }
        )
    starts = [o["start"] for o in motif["occurrences"]]
    gaps = np.diff(starts) if len(starts) > 1 else np.array([])
    contour = np.sign(motif["intervals"]).astype(int).tolist()
    return {
        "id": motif["id"],
        "trackKey": motif["trackKey"],
        "reference": {
            "pitches": motif["pitches"],
            "intervals": motif["intervals"],
            "rhythm": motif["rhythm"],
            "contour": contour,
        },
        "occurrences": occurrences,
        "spread": {
            "first": round(starts[0], 2) if starts else None,
            "last": round(starts[-1], 2) if starts else None,
            "coverage": round((starts[-1] - starts[0]) / max(duration, 1e-6), 2) if starts else 0,
            "meanGapSeconds": round(float(np.mean(gaps)), 2) if gaps.size else None,
        },
        "summary": {k: sum(any(t["id"] == k for t in o["transformations"]) for o in occurrences) for k in LABELS},
        "limitations": ["Los motivos se buscan en la línea más aguda de cada ataque de la transcripción."],
    }
