"""Musical ideas: motifs deduplicated across representations without losing real repetitions.

Two detections are the *same appearance* when they belong to the same element and overlap in time. Two motifs are
the *same idea* when their interval patterns match up to transposition and at least one appearance is shared.
Everything else is kept: a repetition, a variant, a transposition or the motif in another element.
"""

from __future__ import annotations

SAME_TIME = 0.25


def _same_shape(a: dict, b: dict) -> bool:
    return len(a["intervals"]) == len(b["intervals"]) and all(
        abs(x - y) <= 1 for x, y in zip(a["intervals"], b["intervals"], strict=True))


def _overlaps(x: dict, y: dict) -> bool:
    """Same moment: the spans overlap and they start close (within a quarter second or half the span)."""
    close = abs(x["start"] - y["start"]) <= max(SAME_TIME, 0.5 * (x["end"] - x["start"]))
    return x["start"] < y["end"] and y["start"] < x["end"] and close


def build_ideas(motifs: list[dict], owner: dict[str, str]) -> list[dict]:
    """`owner` maps a representation key to the anchor of its element."""
    ideas: list[dict] = []
    for motif in sorted(motifs, key=lambda m: -len(m["occurrences"])):
        element = owner.get(motif["trackKey"])
        if element is None:
            continue
        detections = [{**o, "element": element, "detectedBy": [motif["trackKey"]], "motifId": motif["id"]}
                      for o in motif["occurrences"]]
        target = next((idea for idea in ideas if _same_shape(idea, motif) and any(
            _overlaps(a, d) and a["element"] == d["element"] for a in idea["appearances"] for d in detections)), None)
        if target is None:
            ideas.append({"intervals": motif["intervals"], "rhythm": motif["rhythm"], "pitches": motif["pitches"],
                          "reference": motif["trackKey"], "motifIds": [motif["id"]], "appearances": detections})
            continue
        target["motifIds"].append(motif["id"])
        for detection in detections:
            same = next((a for a in target["appearances"]
                         if a["element"] == detection["element"] and _overlaps(a, detection)), None)
            if same:
                same["detectedBy"] = sorted({*same["detectedBy"], *detection["detectedBy"]})
            else:
                target["appearances"].append(detection)
    for index, idea in enumerate(ideas):
        idea["appearances"].sort(key=lambda a: a["start"])
        idea["id"] = f"idea-{index + 1}"
        idea["label"] = f"Idea {index + 1}"
        idea["elements"] = sorted({a["element"] for a in idea["appearances"]})
        first = idea["appearances"][0]
        for number, appearance in enumerate(idea["appearances"]):
            appearance["index"] = number + 1
            appearance["kind"] = _kind(appearance, first)
    return [i for i in ideas if len(i["appearances"]) >= 2]


def _kind(appearance: dict, first: dict) -> str:
    """repetition | transposition | rhythmic-variant | variant | other-element. Relative to the first appearance."""
    if appearance is first:
        return "reference"
    if appearance["element"] != first["element"]:
        return "other-element"
    differences = appearance.get("differences") or {}
    if differences.get("rhythm"):
        return "rhythmic-variant"
    if appearance.get("transposition"):
        return "transposition" if not differences.get("pitch") or appearance.get("similarity", 0) >= 0.85 else "variant"
    return "repetition" if appearance.get("similarity", 1) >= 0.95 else "variant"
