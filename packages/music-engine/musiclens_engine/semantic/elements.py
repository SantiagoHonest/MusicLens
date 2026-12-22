"""Compositional elements: what the user sees in the composition map, built from technical representations.

A representation is a stem, a transcription or a native layer. An element groups the representations that are
the *same material*; other coincidences (doubling, leakage, shared motif) are kept as relations between separate
elements. The rules are conservative: in doubt, elements stay apart and the grouping is only suggested.

Representation dict (built by the API from a track):
    key, label, origin (native | midi | stem | mix-transcription), scope (instrument | mixed), separator,
    hasAudio, isDrum, regions, notes, instrument, functions, family, levelVsMixDb, warnings
"""

from __future__ import annotations

from itertools import combinations

import numpy as np

from . import evidence

DUPLICATE_SMALL = 0.6  # share of the smaller representation found in the larger one
DUPLICATE_LARGE = 0.3  # share of the larger one found in the smaller one
DUPLICATE_OVERLAP = 0.6  # share of the smaller one's active time shared with the larger one
MIXED_IS_INSTRUMENT = 0.7  # a mixed source is the same material only if it coincides this much both ways
PROBABLE_SMALL = 0.4  # with an agreeing instrument candidate from another model, the grouping is provisional
DOUBLING = 0.6
SHARED = 0.3
MIN_NOTES = 8
MERGE_GAP = 4.0
PUNCTUAL = 1.0

INSTRUMENT_WORDS = {
    "piano": ("piano", "keys", "rhodes", "clavinet", "harpsichord", "celesta"),
    "guitarra": ("guitar", "guitarra"),
    "bajo": ("bass", "bajo"),
    "cuerdas": ("string", "violin", "viola", "cello", "contrabass", "orchestra"),
    "voz": ("vocal", "voice", "voz", "choir"),
    "sintetizador": ("synth", "pad", "lead"),
    "órgano": ("organ",),
    "viento": ("flute", "sax", "trumpet", "horn", "clarinet", "oboe", "brass"),
    "percusión": ("drum", "percussion", "batería"),
}


# --- Pair relations -------------------------------------------------------------------------------


def classify_pair(a: dict, b: dict) -> dict:
    """Evidence and relation between two representations. Relation values:

    duplicate-representation  the same material written twice (two transcriptions, a stem and its transcription)
    probable-duplicate        partly coinciding writings that two models also call the same instrument: grouped,
                              but marked provisional so the user can split them
    contained-in-mixed        a catch-all source contains (part of) the other one
    possible-leakage          two separated stems coincide: bleed between stems or a doubled part
    unison-doubling / octave-doubling / shared-material   independent sources that play related material
    independent               nothing measurable in common
    """
    notes_ok = len(a["notes"]) >= MIN_NOTES and len(b["notes"]) >= MIN_NOTES
    overlap = evidence.region_overlap(a["regions"], b["regions"])
    match = evidence.note_match(a["notes"], b["notes"]) if notes_ok else None
    result = {"a": a["key"], "b": b["key"], "overlap": overlap, "match": match, "relation": "independent",
              "reasons": []}
    if a["isDrum"] != b["isDrum"] or not match:
        return result
    small, large = ("A", "B") if match["notesA"] <= match["notesB"] else ("B", "A")
    exact_small, exact_large = match[f"exact{small}"], match[f"exact{large}"]
    octave_small = match[f"octave{small}"]
    overlap_small = overlap[f"share{small}"]
    mixed = [r for r in (a, b) if r["scope"] == "mixed"]
    pct = lambda v: f"{round(v * 100)} %"  # noqa: E731

    if mixed and len(mixed) == 1:
        instrument = b if mixed[0] is a else a
        inst_side, mixed_side = ("A", "B") if instrument is a else ("B", "A")
        inst_in_mixed, mixed_in_inst = match[f"exact{inst_side}"], match[f"exact{mixed_side}"]
        if inst_in_mixed >= MIXED_IS_INSTRUMENT and mixed_in_inst >= MIXED_IS_INSTRUMENT:
            result["relation"] = "duplicate-representation"
            result["reasons"].append(
                f"«{mixed[0]['label']}» y «{instrument['label']}» coinciden en {pct(min(inst_in_mixed, mixed_in_inst))} "
                "de las notas en ambos sentidos")
        elif inst_in_mixed >= SHARED:
            result["relation"] = "contained-in-mixed"
            result["reasons"].append(
                f"«{mixed[0]['label']}» contiene {pct(inst_in_mixed)} de las notas de «{instrument['label']}», "
                f"pero solo {pct(mixed_in_inst)} de su contenido coincide")
        return result

    native = a["origin"] == "native" or b["origin"] == "native"
    alternative = (a["origin"] == "mix-transcription") != (b["origin"] == "mix-transcription")
    if (not native and alternative and exact_small >= DUPLICATE_SMALL and exact_large >= DUPLICATE_LARGE
            and overlap_small >= DUPLICATE_OVERLAP):
        result["relation"] = "duplicate-representation"
        result["reasons"].append(f"Una transcripción de la mezcla repite {pct(exact_small)} de las notas del otro")
    elif (not native and alternative and exact_small >= PROBABLE_SMALL and overlap_small >= DUPLICATE_OVERLAP
          and _same_instrument(a, b)):
        result["relation"] = "probable-duplicate"
        result["reasons"].append(
            f"Coinciden {pct(exact_small)} de las notas y dos modelos distintos proponen el mismo instrumento "
            f"({_same_instrument(a, b)})")
    elif (a["origin"] == "stem" and b["origin"] == "stem" and a.get("separator") == b.get("separator")
          and exact_small >= SHARED):
        result["relation"] = "possible-leakage"
        result["reasons"].append(
            f"Dos stems del mismo separador comparten {pct(exact_small)} de las notas: restos de separación o una "
            "parte doblada")
    elif exact_small >= DOUBLING:
        result["relation"] = "unison-doubling"
        result["reasons"].append(f"Fuentes distintas tocan las mismas alturas a la vez ({pct(exact_small)})")
    elif octave_small >= DOUBLING:
        result["relation"] = "octave-doubling"
        result["reasons"].append(f"Fuentes distintas tocan las mismas notas a una o dos octavas ({pct(octave_small)})")
    elif max(exact_small, octave_small) >= SHARED:
        result["relation"] = "shared-material"
        result["reasons"].append(f"Comparten parte del material ({pct(max(exact_small, octave_small))})")
    return result


def _instrument_words(rep: dict) -> set[str]:
    text = f"{rep.get('instrument') or ''} {rep['label']} {rep['key']}".lower()
    return {name for name, words in INSTRUMENT_WORDS.items() if any(word in text for word in words)}


def _same_instrument(a: dict, b: dict) -> str | None:
    shared = _instrument_words(a) & _instrument_words(b)
    return sorted(shared)[0] if shared else None


GROUPING = ("duplicate-representation", "probable-duplicate")


# --- Grouping -------------------------------------------------------------------------------------


def _priority(rep: dict) -> tuple:
    """Which representation speaks for the element: exact data first, then isolated audio, then completeness."""
    origin = {"native": 0, "midi": 1, "stem": 2, "mix-transcription": 3}[rep["origin"]]
    return (rep["scope"] == "mixed", origin, -len(rep["notes"]))


def group(reps: list[dict], pairs: list[dict], forced_groups: list[list[str]] = (), splits: set[str] = frozenset()
          ) -> list[list[dict]]:
    """Union of duplicate representations. A mixed source joins at most one group and never bridges two."""
    by_key = {r["key"]: r for r in reps}
    owner = {r["key"]: r["key"] for r in reps}

    def root(key: str) -> str:
        while owner[key] != key:
            key = owner[key]
        return key

    def members(key: str) -> list[str]:
        return [k for k in owner if root(k) == root(key)]

    def union(x: str, y: str) -> None:
        owner[root(y)] = root(x)

    duplicates = sorted((p for p in pairs if p["relation"] in GROUPING),
                        key=lambda p: -min(p["match"]["exactA"], p["match"]["exactB"]))
    for pair in duplicates:
        a, b = pair["a"], pair["b"]
        if a in splits or b in splits or root(a) == root(b):
            continue
        anchored = lambda key: any(by_key[k]["scope"] == "instrument" for k in members(key))  # noqa: E731
        if anchored(a) and anchored(b) and not _all_duplicates(members(a), members(b), pairs):
            continue
        union(a, b)
    for keys in forced_groups:
        present = [k for k in keys if k in by_key]
        for other in present[1:]:
            union(present[0], other)
    roots: dict[str, list[dict]] = {}
    for key in owner:
        roots.setdefault(root(key), []).append(by_key[key])
    return [sorted(items, key=_priority) for items in roots.values()]


def _all_duplicates(xs: list[str], ys: list[str], pairs: list[dict]) -> bool:
    index = {frozenset((p["a"], p["b"])): p["relation"] for p in pairs}
    return all(index.get(frozenset((x, y))) in GROUPING for x in xs for y in ys)


# --- Element description ---------------------------------------------------------------------------


def appearances(regions: list[dict], gap: float = MERGE_GAP) -> list[dict]:
    """Activity merged into musical appearances. Short isolated ones stay, marked as punctual."""
    merged: list[list[float]] = []
    for region in sorted(regions, key=lambda r: r["start"]):
        if merged and region["start"] - merged[-1][1] <= gap:
            merged[-1][1] = max(merged[-1][1], region["end"])
        else:
            merged.append([region["start"], region["end"]])
    return [{"start": round(s, 2), "end": round(e, 2), "punctual": e - s < PUNCTUAL} for s, e in merged]


def _activity(rep: dict) -> list[dict]:
    """Measured activity, or the notes themselves when there is no audio to measure (a MIDI track)."""
    if rep["regions"]:
        return rep["regions"]
    return [{"start": n["start"], "end": n["end"]} for n in rep["notes"]]


def _union_regions(reps: list[dict]) -> list[dict]:
    instrument = [r for r in reps if r["scope"] == "instrument"] or reps
    regions = [region for rep in instrument for region in _activity(rep)]
    return sorted(regions, key=lambda r: r["start"])


def instrument_candidates(reps: list[dict]) -> list[dict]:
    """Instrument names suggested by the analyzers, with how many independent models agree."""
    found: dict[str, set[str]] = {}
    for rep in reps:
        if rep["origin"] == "native":
            continue
        text = f"{rep.get('instrument') or ''} {rep['label']} {rep['key']}".lower()
        for name, words in INSTRUMENT_WORDS.items():
            if any(word in text for word in words):
                found.setdefault(name, set()).add(rep.get("separator") or rep["origin"])
    return [{"name": name, "models": sorted(models), "agreement": len(models)}
            for name, models in sorted(found.items(), key=lambda item: -len(item[1]))]


def neutral_name(reps: list[dict], register: dict | None) -> str:
    primary = reps[0]
    if primary["origin"] in ("native", "midi"):
        return primary["label"]
    if primary["isDrum"]:
        return "Percusión"
    if register is None:
        return f"Fuente sin notas («{primary['label']}»)"
    if all(r["scope"] == "mixed" for r in reps):
        return f"Material mezclado («{primary['label']}»)"
    notes = [n for rep in reps[:1] for n in rep["notes"]]
    attacks = len({round(n["start"], 1) for n in notes}) or 1
    chordal = len(notes) / attacks >= 1.6
    zone = "grave" if register["p50"] < 48 else "aguda" if register["p50"] >= 72 else "media"
    if chordal:
        return {"grave": "Acordes graves", "media": "Acordes de registro medio", "aguda": "Acordes agudos"}[zone]
    return {"grave": "Elemento grave", "media": "Figura de registro medio", "aguda": "Figura aguda"}[zone]


def describe(reps: list[dict], pairs: list[dict]) -> dict:
    primary = reps[0]
    audio = next((r for r in reps if r["hasAudio"] and r["origin"] in ("native", "stem", "midi")), None)
    notes_rep = next((r for r in reps if r["notes"]), None)
    register = evidence.register(notes_rep["notes"]) if notes_rep else None
    keys = {r["key"] for r in reps}
    inside = [p for p in pairs if {p["a"], p["b"]} <= keys and p["relation"] in GROUPING]
    roles = {r["key"]: ("primary" if r is primary else "partial" if r["scope"] == "mixed" else "alternative")
             for r in reps}
    if primary["origin"] == "native":
        certainty = "native"
    elif primary["origin"] == "midi":
        certainty = "exact"
    elif primary["origin"] == "mix-transcription" and len(primary["notes"]) < 80:
        certainty = "hypothesis"
    elif any(p["relation"] == "possible-leakage" and keys & {p["a"], p["b"]} for p in pairs) and len(reps) == 1:
        certainty = "hypothesis"
    else:
        certainty = "detected"
    return {
        "anchor": primary["key"],
        "name": neutral_name(reps, register),
        "nameSource": "native" if primary["origin"] in ("native", "midi") else "neutral",
        # Grouped only on partial evidence: shown as a proposal the user can undo.
        "provisional": any(p["relation"] == "probable-duplicate" for p in inside),
        "groupReasons": [reason for p in inside for reason in p["reasons"]],
        "certainty": certainty,
        "isDrum": primary["isDrum"],
        "family": primary.get("family") or "unclassified",
        "functions": primary.get("functions") or [],
        "representations": [
            {"key": r["key"], "label": r["label"], "origin": r["origin"], "scope": r["scope"], "role": roles[r["key"]],
             "separator": r.get("separator"), "notes": len(r["notes"]), "hasAudio": r["hasAudio"],
             "warnings": r.get("warnings", [])}
            for r in reps
        ],
        "audioKey": audio["key"] if audio else None,
        "audioKind": None if not audio else "native" if audio["origin"] == "native" else
        "rendered" if audio["origin"] == "midi" else "stem",
        "notesKey": notes_rep["key"] if notes_rep else None,
        "register": register,
        "instrumentCandidates": instrument_candidates(reps),
        "appearances": appearances(_union_regions(reps)),
    }


def build_elements(reps: list[dict], forced_groups: list[list[str]] = (), splits: set[str] = frozenset()) -> dict:
    """Elements, the relations between them and grouping suggestions, from audible representations."""
    pairs = [classify_pair(a, b) for a, b in combinations(reps, 2)]
    groups = group(reps, pairs, forced_groups, splits)
    elements = [describe(items, pairs) for items in groups]
    owner = {rep["key"]: el["anchor"] for el in elements for rep in el["representations"]}
    relations, suggestions = [], []
    for pair in pairs:
        a, b = owner[pair["a"]], owner[pair["b"]]
        if a == b or pair["relation"] in ("independent", *GROUPING):
            continue
        relations.append({"elements": [a, b], "type": pair["relation"], "reasons": pair["reasons"],
                          "representations": [pair["a"], pair["b"]], "match": pair["match"]})
        if pair["relation"] in ("possible-leakage", "contained-in-mixed"):
            suggestions.append({"type": "group", "elements": [a, b], "reasons": pair["reasons"]})
    _mark_secondary(elements, relations)
    unique_names(elements)
    return {"elements": elements, "relations": relations, "suggestions": suggestions, "pairs": pairs}


def unique_names(elements: list[dict]) -> None:
    """Equal neutral names are told apart by the instrument candidate, then by a number. Main elements first."""
    ordered = sorted(elements, key=lambda e: e.get("visibility") != "main")
    clashing = {e["name"] for e in ordered if sum(o["name"] == e["name"] for o in ordered) > 1}
    for element in ordered:
        if element["name"] in clashing and element["nameSource"] == "neutral" and element["instrumentCandidates"]:
            element["name"] = f"{element['name']} · posible {element['instrumentCandidates'][0]['name']}"
    seen: dict[str, int] = {}
    for element in ordered:
        count = seen.get(element["name"], 0) + 1
        seen[element["name"]] = count
        if count > 1:
            element["name"] = f"{element['name']} {count}"


def _mark_secondary(elements: list[dict], relations: list[dict]) -> None:
    """A catch-all source whose material other elements already show is kept, but out of the main view."""
    for element in elements:
        element["visibility"], element["visibilityReason"] = "main", None
        if all(r["scope"] == "mixed" for r in element["representations"]):
            contained = [r for r in relations if element["anchor"] in r["elements"] and r["type"] == "contained-in-mixed"]
            if contained:
                element["visibility"] = "secondary"
                element["visibilityReason"] = "Fuente de contenido mixto: su material ya aparece en otros elementos."
        seconds = sum(a["end"] - a["start"] for a in element["appearances"])
        if element["visibility"] == "main" and seconds < 3 and not element["isDrum"]:
            element["visibility"] = "secondary"
            element["visibilityReason"] = "Presencia mínima (menos de 3 s en toda la pieza)."


def profile(notes: list[dict], windows: list[tuple[float, float]]) -> dict:
    """Per window: attacks per second and median pitch. Summaries for the optional map layers."""
    starts = np.array([n["start"] for n in notes]) if notes else np.array([])
    pitches = np.array([n["pitch"] for n in notes]) if notes else np.array([])
    density, median = [], []
    for a, b in windows:
        inside = (starts >= a) & (starts < b)
        density.append(round(float(inside.sum()) / max(b - a, 1e-6), 2))
        median.append(float(np.median(pitches[inside])) if inside.any() else None)
    return {"density": density, "medianPitch": median}
