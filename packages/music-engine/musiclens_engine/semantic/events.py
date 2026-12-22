"""Significant events: entries, returns and exits of elements, region changes, silences and accents.

Built from element appearances (already merged), so the flicker of the raw activity detector disappears. Brief
moments are not discarded: a short isolated appearance becomes an accent. The raw events stay as evidence.
"""

from __future__ import annotations

ABSENCE = 8.0
ABSENCE_SHARE = 0.03  # long pieces need longer absences to call a return significant
FREQUENT_GAPS = 6
SAME_MOMENT = 1.5


def absence_for(duration: float) -> float:
    return max(ABSENCE, ABSENCE_SHARE * duration)


def _gap_significance(gaps: list[float], absence: float):
    """An element that comes and goes often is a texture: its gaps are minor unless clearly longer."""
    frequent = sum(g >= absence for g in gaps) >= FREQUENT_GAPS
    return lambda gap: "minor" if frequent and gap < 2 * absence else "major"


def _event(kind: str, time: float, title: str, significance: str, elements: list[str], **extra) -> dict:
    return {"id": f"{kind}:{round(time, 2)}:{'+'.join(elements)[:40]}", "type": kind, "time": round(time, 2),
            "title": title, "significance": significance, "elements": elements, **extra}


def element_events(element: dict, duration: float) -> list[dict]:
    result = []
    items = element["appearances"]
    absence = absence_for(duration)
    gaps = [b["start"] - a["end"] for a, b in zip(items, items[1:], strict=False)]
    significance = _gap_significance(gaps, absence)
    for index, appearance in enumerate(items):
        before = items[index - 1]["end"] if index else None
        after = items[index + 1]["start"] if index + 1 < len(items) else None
        name, anchor = element["name"], element["anchor"]
        if appearance["punctual"]:
            result.append(_event("accent", appearance["start"], f"Aparición breve: {name}", "minor", [anchor],
                                 end=appearance["end"]))
            continue
        if before is None:
            result.append(_event("entry", appearance["start"], f"Entra {name}", "major", [anchor]))
        elif appearance["start"] - before >= absence:
            result.append(_event("return", appearance["start"], f"Vuelve {name}", significance(appearance["start"] - before), [anchor],
                                 absentFor=round(appearance["start"] - before, 1)))
        if after is not None and after - appearance["end"] >= absence:
            result.append(_event("exit", appearance["end"], f"Se retira {name}", significance(after - appearance["end"]),
                                 [anchor]))
        elif after is None and duration - appearance["end"] >= absence:
            result.append(_event("exit", appearance["end"], f"Se retira {name}", "major", [anchor]))
    return result


def significant_events(elements: list[dict], regions: list[dict], silences: list[dict], peaks: list[dict],
                       raw_events: list[dict], duration: float) -> list[dict]:
    events: list[dict] = []
    for element in elements:
        if element.get("visibility") == "main":
            events += element_events(element, duration)
    for region in regions[1:]:
        label = region["letter"] or "región"
        events.append(_event("region", region["start"], f"Empieza {label}" + (f" · {region['name']}" if region["name"]
                             else ""), "major", region["elements"], regionId=region["id"]))
    for silence in silences:
        if silence["end"] - silence["start"] >= 1.0:
            events.append(_event("silence", silence["start"], "Silencio", "major", [], end=silence["end"]))
    for peak in peaks:
        events.append(_event("peak", peak["time"], "Punto de mayor energía (estimación)", "minor", []))
    events = _merge_same_moment(sorted(events, key=lambda e: e["time"]))
    for event in events:
        event["evidence"] = [raw["id"] for raw in raw_events if abs(raw["time"] - event["time"]) <= SAME_MOMENT][:6]
    return events


def _merge_same_moment(events: list[dict]) -> list[dict]:
    """Entries (or exits) of several elements in the same moment read as one event."""
    merged: list[dict] = []
    for event in events:
        previous = next((e for e in reversed(merged[-4:]) if e["type"] == event["type"]
                         and event["time"] - e["time"] <= SAME_MOMENT and event["type"] in ("entry", "exit", "return")),
                        None)
        if previous:
            previous["elements"] = sorted({*previous["elements"], *event["elements"]})
            previous["title"] = f"{previous['title']} · {event['title'].split(' ', 1)[1]}"
        else:
            merged.append(event)
    return merged
