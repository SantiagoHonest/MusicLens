"""Compositional regions: the detected sections grouped into a readable hierarchy, plus the metric state.

The original sections stay as evidence (level 0). A region joins consecutive sections that repeat the same idea
(same base letter) while the set of main elements does not change. Names are interpretations, given only from
position and recurrence; when nothing supports a name, the region keeps only its letter.
"""

from __future__ import annotations

LONG_REGION_SHARE = 0.3
LONG_REGION_SECONDS = 90
EDGE_SHARE = 0.12


def meter_state(summary: dict, meter_regions: list[dict], duration: float) -> dict:
    """stable | variable | uncertain | none. Bars are drawn only when stable."""
    pulse = summary.get("pulse") or {}
    # Meter regions are contiguous and carry only their start: they cover from the first one to the end.
    covered = duration - min(r["start"] for r in meter_regions) if meter_regions else 0.0
    share = covered / duration if duration else 0.0
    numerators = {r.get("numerator") for r in meter_regions}
    if meter_regions and share >= 0.8 and len(numerators) == 1:
        state, text = "stable", "Métrica estable: el eje se muestra en compases."
    elif meter_regions:
        state, text = "variable", "La métrica solo es fiable en parte de la pieza: el eje se muestra en minutos."
    elif (pulse.get("score") or 0) >= 0.5 or (pulse.get("steadyShare") or 0) >= 0.5:
        state, text = "uncertain", _uncertain_pulse_text(pulse.get("reason"))
    else:
        state, text = "none", "No se detecta un pulso regular: eje en minutos."
    return {"state": state, "text": text, "meterShare": round(share, 2), "tempo": summary.get("tempo")}


def _uncertain_pulse_text(reason: str | None) -> str:
    """The pulse may be clear while no meter could be derived: then there is no reason to quote."""
    if not reason:
        return "Hay pulso, pero no se pudo derivar la métrica: el eje se muestra en minutos."
    return f"Hay pulso, pero no es estable: {reason.rstrip('.').lower()}. El eje se muestra en minutos."


def _base(label: str) -> str:
    return label.rstrip("'′″‴").strip() or label


def _active(elements: list[dict], start: float, end: float, threshold: float = 0.3) -> frozenset[str]:
    result = set()
    for element in elements:
        if element.get("visibility") != "main":
            continue
        covered = sum(max(0.0, min(end, a["end"]) - max(start, a["start"])) for a in element["appearances"])
        if covered / max(end - start, 1e-6) >= threshold:
            result.add(element["anchor"])
    return frozenset(result)


def build_regions(sections: list[dict], elements: list[dict], duration: float) -> list[dict]:
    if not sections:
        return [{"id": "region-1", "start": 0.0, "end": round(duration, 2), "letter": None, "variant": 0,
                 "name": None, "nameKind": None, "sections": [], "long": duration >= LONG_REGION_SECONDS,
                 "elements": sorted(_active(elements, 0, duration))}]
    groups: list[list[dict]] = []
    for section in sections:
        previous = groups[-1] if groups else None
        if previous and _base(previous[-1]["label"]) == _base(section["label"]):
            same_layers = _active(elements, previous[0]["start"], previous[-1]["end"]) == _active(
                elements, section["start"], section["end"])
            if same_layers:
                previous.append(section)
                continue
        groups.append([section])
    regions = []
    occurrences: dict[str, int] = {}
    for index, items in enumerate(groups):
        letter = _base(items[0]["label"])
        variant = occurrences.get(letter, 0)
        occurrences[letter] = variant + 1
        start, end = items[0]["start"], items[-1]["end"]
        regions.append({
            "id": f"region-{index + 1}", "start": round(start, 2), "end": round(end, 2), "letter": letter,
            "variant": variant, "sections": [s["id"] for s in items], "sectionLabels": [s["label"] for s in items],
            "long": end - start >= max(LONG_REGION_SECONDS, duration * LONG_REGION_SHARE),
            "elements": sorted(_active(elements, start, end)), "name": None, "nameKind": None,
        })
    _interpret(regions, duration)
    return regions


def _interpret(regions: list[dict], duration: float) -> None:
    """Position and recurrence only. Every name is marked as an interpretation."""
    letters = [r["letter"] for r in regions]
    for index, region in enumerate(regions):
        length = region["end"] - region["start"]
        unique = letters.count(region["letter"]) == 1
        if index == 0 and unique and length <= duration * EDGE_SHARE and len(regions) > 2:
            region["name"] = "Apertura"
        elif index == len(regions) - 1 and unique and length <= duration * EDGE_SHARE and len(regions) > 2:
            region["name"] = "Cierre"
        elif unique and 0 < index < len(regions) - 1:
            region["name"] = "Contraste"
        elif region["variant"] > 0 and index > 0 and regions[index - 1]["letter"] != region["letter"]:
            region["name"] = "Regreso"
        if region["name"]:
            region["nameKind"] = "interpretation"


def region_at(regions: list[dict], time: float) -> dict | None:
    return next((r for r in regions if r["start"] <= time < r["end"]), regions[-1] if regions else None)
