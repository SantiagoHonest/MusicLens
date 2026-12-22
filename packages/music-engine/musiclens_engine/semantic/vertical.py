"""How elements coexist in a span: register, activity, simultaneity or alternation, motion and figure/ground.

Every number is measured on the elements' own notes and appearances. Figure/ground is an interpretation built from
those numbers, with its reasons; when no element stands out, it says so instead of choosing one.
"""

from __future__ import annotations

from ..studio import voices
from .compare import median

STEP = 1.0  # seconds per activity cell
MIN_NOTES = 6
MAX_PAIRS = 15
MIN_MOTION_SAMPLES = 8
FIGURE_MARGIN = 0.15


def _active_cells(appearances: list[dict], start: float, end: float) -> list[bool]:
    cells = []
    time = start
    while time < end:
        middle = time + STEP / 2
        cells.append(any(a["start"] <= middle < a["end"] for a in appearances))
        time += STEP
    return cells


def _percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * (len(ordered) - 1) + 0.5))]


def describe_element(element: dict, notes: list[dict], start: float, end: float) -> dict:
    cells = _active_cells(element["appearances"], start, end)
    inside = [n for n in notes if start <= n["start"] < end]
    row = {"element": element["id"], "activeShare": round(sum(cells) / max(len(cells), 1), 2), "notes": len(inside)}
    if len(inside) < MIN_NOTES:
        return {**row, "register": None, "density": None, "polyphony": None}
    pitches = [n["pitch"] for n in inside]
    attacks = len({round(n["start"], 2) for n in inside}) or 1
    active_seconds = max(sum(cells) * STEP, STEP)
    return {
        **row,
        "register": {"low": _percentile(pitches, 0.1), "median": median(pitches), "high": _percentile(pitches, 0.9),
                     "min": min(pitches), "max": max(pitches)},
        "density": round(len(inside) / active_seconds, 2),
        "polyphony": round(len(inside) / attacks, 2),
    }


def _coexistence(cells_a: list[bool], cells_b: list[bool]) -> dict:
    both = sum(a and b for a, b in zip(cells_a, cells_b, strict=True))
    only = [("a" if a else "b") for a, b in zip(cells_a, cells_b, strict=True) if a != b]
    turns = sum(1 for x, y in zip(only, only[1:], strict=False) if x != y)
    either = sum(a or b for a, b in zip(cells_a, cells_b, strict=True)) or 1
    return {"together": round(both / either, 2), "turns": turns}


def _register_relation(a: dict | None, b: dict | None) -> dict | None:
    if not a or not b:
        return None
    overlap = min(a["high"], b["high"]) - max(a["low"], b["low"])
    if overlap < 0:
        kind, text = "separate", f"Registros separados por {-overlap:g} semitonos"
    elif overlap <= 3:
        kind, text = "adjacent", "Registros contiguos"
    else:
        kind, text = "shared", f"Comparten {overlap:g} semitonos de registro: pueden enmascararse"
    return {"kind": kind, "overlap": overlap, "text": text}


def _motion(element_a: dict, notes_a: list[dict], element_b: dict, notes_b: list[dict], start: float, end: float):
    relation = voices.relationship({"id": element_a["id"], "notes": notes_a}, {"id": element_b["id"], "notes": notes_b},
                                   start, end)
    if relation["samples"] < MIN_MOTION_SAMPLES:
        return None
    return {"motion": relation["motion"], "samples": relation["samples"],
            "rhythmicIndependence": relation["rhythmicIndependence"], "crossings": len(relation["crossings"])}


def _pair_sentence(together: float, turns: int, register: dict | None) -> str:
    if together < 0.2 and turns >= 2:
        base = "Se turnan: casi nunca suenan a la vez"
    elif together < 0.2 and turns == 1:
        base = "Uno releva al otro: casi no coinciden"
    elif together >= 0.7:
        base = "Suenan juntos la mayor parte del tiempo"
    else:
        base = f"Coinciden un {round(together * 100)} % del tiempo en que suena alguno"
    return f"{base}. {register['text']}." if register else f"{base}."


def _figure(rows: list[dict]) -> dict:
    """Score each melodic candidate: higher register, single line and activity. Returns an interpretation or none."""
    candidates = [r for r in rows if r["register"] and r["activeShare"] > 0.2]
    if len(candidates) < 2:
        return {"element": None, "text": "No hay suficientes elementos con notas para distinguir figura y fondo.",
                "kind": "interpretation", "scores": []}
    top_pitch = max(r["register"]["median"] for r in candidates)
    low_pitch = min(r["register"]["median"] for r in candidates)
    span = max(top_pitch - low_pitch, 1)
    scores = []
    for r in candidates:
        height = (r["register"]["median"] - low_pitch) / span
        line = 1.0 if r["polyphony"] <= 1.3 else 0.3
        score = round(0.5 * height + 0.3 * line + 0.2 * r["activeShare"], 2)
        reasons = []
        if height > 0.6:
            reasons.append("registro más agudo que el resto")
        if line == 1.0:
            reasons.append("una nota a la vez")
        if r["activeShare"] > 0.6:
            reasons.append("presente casi todo el tramo")
        scores.append({"element": r["element"], "score": score, "reasons": reasons})
    scores.sort(key=lambda s: -s["score"])
    if scores[0]["score"] - scores[1]["score"] < FIGURE_MARGIN:
        return {"element": None, "kind": "interpretation", "scores": scores,
                "text": "Ningún elemento destaca con claridad como figura: la atención puede repartirse."}
    return {"element": scores[0]["element"], "kind": "interpretation", "scores": scores,
            "text": "Figura probable por " + ", ".join(scores[0]["reasons"] or ["su posición relativa"]) + "."}


def analyze_vertical(elements: list[dict], notes_by_key: dict[str, list[dict]], start: float, end: float) -> dict:
    visible = [e for e in elements if e.get("visibility") != "hidden"]
    notes = {e["id"]: notes_by_key.get(e.get("notesKey") or "", []) for e in visible}
    rows = [describe_element(e, notes[e["id"]], start, end) for e in visible]
    # Pairs and figure speak about the main elements; secondary ones (mixed material, brief) only get their row.
    present = [e for e, r in zip(visible, rows, strict=True) if r["activeShare"] > 0 and e.get("visibility") == "main"]
    main_ids = {e["id"] for e in present}
    cells = {e["id"]: _active_cells(e["appearances"], start, end) for e in present}
    by_id = {r["element"]: r for r in rows}
    pairs = []
    ranked = sorted(present, key=lambda e: -by_id[e["id"]]["activeShare"])
    for i, a in enumerate(ranked):
        for b in ranked[i + 1:]:
            if len(pairs) >= MAX_PAIRS:
                break
            together = _coexistence(cells[a["id"]], cells[b["id"]])
            register = _register_relation(by_id[a["id"]]["register"], by_id[b["id"]]["register"])
            motion = None
            if register and not (a.get("isDrum") or b.get("isDrum")):
                motion = _motion(a, notes[a["id"]], b, notes[b["id"]], start, end)
            pairs.append({"elements": [a["id"], b["id"]], **together, "register": register, "motion": motion,
                          "sentence": _pair_sentence(together["together"], together["turns"], register)})
    return {"start": start, "end": end, "elements": rows, "pairs": pairs,
            "figure": _figure([r for r in rows if r["element"] in main_ids])}
