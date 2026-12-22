"""Compare two regions element by element: what stays, appears, disappears, returns or changes.

Only measured descriptors decide a change (density, register, pitch content). "No measured change" is reported as
such: it does not mean the element did not change in ways these descriptors cannot see (sound, articulation, mix).
"""

from __future__ import annotations

import math

PRESENT = 0.15  # share of the region where the element sounds
MIN_NOTES = 6
DENSITY_RATIO = 1.6
REGISTER_SHIFT = 5  # semitones of median pitch
PITCH_SIMILARITY = 0.6


def _share(appearances: list[dict], span: dict) -> float:
    inside = sum(max(0.0, min(a["end"], span["end"]) - max(a["start"], span["start"])) for a in appearances)
    return inside / max(span["end"] - span["start"], 1e-6)


def _inside(notes: list[dict], span: dict) -> list[dict]:
    return [n for n in notes if span["start"] <= n["start"] < span["end"]]


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def _pitch_classes(notes: list[dict]) -> list[float]:
    weights = [0.0] * 12
    for note in notes:
        weights[note["pitch"] % 12] += max(note["end"] - note["start"], 0.05)
    return weights


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def describe_notes(notes: list[dict], span: dict) -> dict | None:
    inside = _inside(notes, span)
    if len(inside) < MIN_NOTES:
        return None
    return {
        "notes": len(inside),
        "density": round(len(inside) / max(span["end"] - span["start"], 1e-6), 2),
        "medianPitch": _median([n["pitch"] for n in inside]),
        "low": min(n["pitch"] for n in inside),
        "high": max(n["pitch"] for n in inside),
        "pitchClasses": _pitch_classes(inside),
    }


def measured_changes(a: dict, b: dict) -> list[dict]:
    changes = []
    ratio = b["density"] / a["density"] if a["density"] else math.inf
    if ratio >= DENSITY_RATIO or ratio <= 1 / DENSITY_RATIO:
        changes.append({"descriptor": "density", "from": a["density"], "to": b["density"],
                        "text": f"Densidad {a['density']} → {b['density']} notas/s"})
    shift = b["medianPitch"] - a["medianPitch"]
    if abs(shift) >= REGISTER_SHIFT:
        changes.append({"descriptor": "register", "from": a["medianPitch"], "to": b["medianPitch"],
                        "text": f"Registro central {'+' if shift > 0 else ''}{shift:g} semitonos"})
    similarity = _cosine(a["pitchClasses"], b["pitchClasses"])
    if similarity < PITCH_SIMILARITY:
        changes.append({"descriptor": "pitch", "similarity": round(similarity, 2),
                        "text": f"Alturas distintas (similitud {round(similarity * 100)} %)"})
    return changes


def _status(in_a: bool, in_b: bool, before_a: bool) -> str | None:
    if in_a and in_b:
        return "both"
    if in_b:
        return "returns" if before_a else "appears"
    return "disappears" if in_a else None


def compare_element(element: dict, notes: list[dict], a: dict, b: dict) -> dict | None:
    share_a, share_b = _share(element["appearances"], a), _share(element["appearances"], b)
    before_a = any(x["end"] <= a["start"] for x in element["appearances"])
    status = _status(share_a >= PRESENT, share_b >= PRESENT, before_a)
    if status is None:
        return None
    result = {"element": element["id"], "shareA": round(share_a, 2), "shareB": round(share_b, 2), "changes": []}
    if status != "both":
        return {**result, "status": status}
    desc_a, desc_b = describe_notes(notes, a), describe_notes(notes, b)
    if desc_a is None or desc_b is None:
        return {**result, "status": "undetermined",
                "reason": "No hay notas suficientes en las dos regiones para medir si cambia."}
    changes = measured_changes(desc_a, desc_b)
    return {**result, "status": "transforms" if changes else "stays", "changes": changes,
            "measured": ["density", "register", "pitch"],
            "a": {k: v for k, v in desc_a.items() if k != "pitchClasses"},
            "b": {k: v for k, v in desc_b.items() if k != "pitchClasses"}}


def compare_regions(elements: list[dict], notes_by_key: dict[str, list[dict]], a: dict, b: dict) -> list[dict]:
    rows = []
    for element in elements:
        if element.get("visibility") == "hidden":
            continue
        row = compare_element(element, notes_by_key.get(element.get("notesKey") or "", []), a, b)
        if row:
            rows.append(row)
    return rows
