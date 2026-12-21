"""Compositional development: what stays, appears, disappears and transforms between two or more regions.

Builds on `compare.compare_regions` (layers, chords, motifs) and adds register, rhythm, sonority, dynamics and
function changes per layer, each one with the measured values behind it.
"""

from __future__ import annotations

import numpy as np

from ..compare import compare_regions
from ..roles import estimate_roles
from ..taxonomy import FUNCTIONS, LEGACY_ROLES
from ..types import Note

REGISTER_SHIFT = 3.0
RATE_CHANGE = 0.4
LEVEL_CHANGE_DB = 3.0
BRIGHTNESS_CHANGE = 0.2


def region_functions(notes: list[dict], seconds: float, is_drum: bool) -> list[str]:
    objects = [Note(n["start"], n["end"], n["pitch"]) for n in notes]
    roles = estimate_roles(objects, seconds, is_drum)
    return [LEGACY_ROLES[r["role"]] for r in roles if r["role"] in LEGACY_ROLES]


def _layer_changes(a: dict, b: dict, functions_a: dict, functions_b: dict, labels: dict) -> list[dict]:
    changes = []
    for key in a["layers"]:
        if key not in b["layers"]:
            continue
        before, after = a["layers"][key], b["layers"][key]
        if before["activeShare"] < 0.25 or after["activeShare"] < 0.25:
            continue
        label = labels.get(key, key)
        if before["medianPitch"] is not None and after["medianPitch"] is not None:
            shift = after["medianPitch"] - before["medianPitch"]
            if abs(shift) >= REGISTER_SHIFT:
                changes.append({"dimension": "register", "track": key,
                                "text": f"{label} cambia de registro ({shift:+.0f} semitonos)",
                                "values": [before["medianPitch"], after["medianPitch"]]})
        rate_a, rate_b = before["notesPerSecond"], after["notesPerSecond"]
        if rate_a and rate_b and abs(rate_b - rate_a) / max(rate_a, 1e-6) >= RATE_CHANGE:
            changes.append({"dimension": "rhythm", "track": key,
                            "text": f"{label} pasa de {rate_a} a {rate_b} notas por segundo",
                            "values": [rate_a, rate_b]})
        fa, fb = functions_a.get(key, []), functions_b.get(key, [])
        if fa and fb and fa[0] != fb[0]:
            changes.append({"dimension": "function", "track": key,
                            "text": f"{label} pasa de {FUNCTIONS[fa[0]][0].lower()} a {FUNCTIONS[fb[0]][0].lower()}",
                            "values": [fa[0], fb[0]]})
    return changes


def _global_changes(a: dict, b: dict) -> list[dict]:
    changes = []
    ma, mb = a["measures"], b["measures"]
    if ma.get("loudnessDb") is not None and mb.get("loudnessDb") is not None:
        delta = mb["loudnessDb"] - ma["loudnessDb"]
        if abs(delta) >= LEVEL_CHANGE_DB:
            changes.append({"dimension": "dynamics", "text": f"El nivel cambia {delta:+.1f} dB",
                            "values": [ma["loudnessDb"], mb["loudnessDb"]]})
    if ma.get("centroidHz") and mb.get("centroidHz"):
        ratio = (mb["centroidHz"] - ma["centroidHz"]) / ma["centroidHz"]
        if abs(ratio) >= BRIGHTNESS_CHANGE:
            word = "más brillante" if ratio > 0 else "más oscuro"
            changes.append({"dimension": "sonority", "text": f"El sonido es {word} (centroide {ratio:+.0%})",
                            "values": [ma["centroidHz"], mb["centroidHz"]]})
    if a["progression"] != b["progression"]:
        changes.append({"dimension": "harmony",
                        "text": "Cambia la progresión: " + " ".join(a["progression"][:6]) + " → "
                        + " ".join(b["progression"][:6]),
                        "values": [a["progression"], b["progression"]]})
    rate_a, rate_b = ma["onsetsPerSecond"], mb["onsetsPerSecond"]
    if rate_a and abs(rate_b - rate_a) / rate_a >= RATE_CHANGE:
        changes.append({"dimension": "rhythm", "text": f"La mezcla pasa de {rate_a} a {rate_b} ataques por segundo",
                        "values": [rate_a, rate_b]})
    return changes


def analyze_development(regions: list[dict], notes_by_track: dict[str, list[dict]], drums: set[str],
                        labels: dict[str, str]) -> dict:
    """`regions`: outputs of `compare.describe_region`, in time order. Compares each one with the next."""
    steps = []
    for a, b in zip(regions[:-1], regions[1:], strict=False):
        base = compare_regions(a, b)

        def functions(region: dict) -> dict:
            seconds = region["end"] - region["start"]
            return {
                key: region_functions([n for n in notes if region["start"] <= n["start"] < region["end"]],
                                      seconds, key in drums)
                for key, notes in notes_by_track.items()
            }

        changes = _global_changes(a, b) + _layer_changes(a, b, functions(a), functions(b), labels)
        steps.append({
            "from": [a["start"], a["end"]],
            "to": [b["start"], b["end"]],
            "common": base["common"],
            "added": base["added"],
            "removed": base["removed"],
            "modified": base["modified"],
            "changes": changes,
            "byDimension": {
                dim: [c for c in changes if c["dimension"] == dim]
                for dim in ("register", "rhythm", "function", "harmony", "dynamics", "sonority")
            },
        })
    return {
        "regions": [[r["start"], r["end"]] for r in regions],
        "steps": steps,
        "meanChange": round(float(np.mean([len(s["changes"]) for s in steps])), 2) if steps else 0,
        "limitations": ["Las funciones por región se estiman solo con las notas de esa región."],
    }
