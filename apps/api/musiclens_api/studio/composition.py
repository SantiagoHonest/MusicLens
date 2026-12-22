"""Composition map: the semantic reading of a song (elements, ideas, regions, events) for the main view.

Technical tracks become representations; the engine groups them into elements. User corrections (`element.*`)
are applied here and reconciled after re-analysis: a correction whose representations no longer exist is reported
as a conflict, never applied to something else.
"""

from __future__ import annotations

from musiclens_engine.features import find_silences
from musiclens_engine.semantic import compare, events, ideas, language, regions, sound, vertical
from musiclens_engine.semantic import elements as semantic

from ..services import analysis
from ..services.library import Song
from . import analyzers

MIXED_KEYS = ("stem:other", "mix:basic-pitch")
ELEMENT_COLORS = 8
MAX_IDEAS = 8


def _origin(track: dict) -> str:
    if track["source"] == "synthmate":
        return "native"
    if track["source"] == "midi-file":
        return "midi"
    return "mix-transcription" if track["key"].startswith("mix:") else "stem"


def representations(song: Song) -> tuple[list[dict], list[dict]]:
    """Audible tracks as representations, and the sources that were found empty (silent or residual)."""
    reps, absent = [], []
    audible = {t["key"] for t in analysis.audible_tracks(song)}
    for track in song.tracks():
        if track["key"] == "original":
            continue
        if track["key"] not in audible:
            absent.append({"key": track["key"], "label": track["label"], "presence": track["activity"].get("presence")})
            continue
        reps.append({
            "key": track["key"], "label": track["label"], "origin": _origin(track),
            "scope": "mixed" if track["key"] in MIXED_KEYS else "instrument",
            "separator": track["source"] if _origin(track) == "stem" else None,
            "hasAudio": track["hasAudio"], "isDrum": track["isDrum"],
            "regions": track["activity"].get("regions", []),
            "notes": song.notes(track) if track["activeSource"] else [],
            "instrument": track["instrument"], "functions": track["functions"], "family": track["family"],
            "levelVsMixDb": track["activity"].get("levelVsMixDb"), "warnings": track["warnings"],
        })
    return reps, absent


# --- Corrections ---------------------------------------------------------------------------------


def _structural_overrides(song: Song, keys: set[str]) -> tuple[list[list[str]], set[str], list[dict]]:
    groups, splits, conflicts = [], set(), []
    for correction in song.corrections:
        data = correction.payload
        if correction.kind == "element.group":
            present = [k for k in data["keys"] if k in keys]
            if len(present) < 2:
                conflicts.append(_conflict(correction, "Las representaciones agrupadas ya no existen en este análisis."))
                continue
            groups.append(present)
            splits.difference_update(present)
        elif correction.kind == "element.split":
            if data["key"] not in keys:
                conflicts.append(_conflict(correction, "La representación separada ya no existe en este análisis."))
                continue
            splits.add(data["key"])
            groups = [[k for k in g if k != data["key"]] for g in groups]
    return [g for g in groups if len(g) > 1], splits, conflicts


def _conflict(correction, reason: str) -> dict:
    return {"correctionId": correction.id, "kind": correction.kind, "reason": reason}


def _matches(element: dict, ref: dict) -> bool:
    """The element still speaks for the same material: it holds the anchor and most of the original keys."""
    keys = {r["key"] for r in element["representations"]}
    wanted = set(ref.get("keys") or [ref["anchor"]])
    return ref["anchor"] in keys and len(keys & wanted) * 2 >= len(wanted)


def _apply_descriptive(song: Song, found: list[dict], conflicts: list[dict]) -> None:
    for correction in song.corrections:
        if not correction.kind.startswith("element.") or correction.kind in ("element.group", "element.split"):
            continue
        data = correction.payload
        element = next((e for e in found if _matches(e, data["ref"])), None)
        if element is None:
            conflicts.append(_conflict(correction, "El elemento corregido ya no se identifica con seguridad."))
            continue
        element.setdefault("corrections", []).append(correction.id)
        if correction.kind == "element.rename":
            element["name"], element["nameSource"] = data["name"], "user"
        elif correction.kind == "element.function":
            element["functions"] = [{"id": f, "source": "user", "score": None, "reasons": ["Asignado por ti"]}
                                    for f in data["functions"]]
        elif correction.kind == "element.visibility":
            element["visibility"] = data["visibility"]
            element["visibilityReason"] = "Decisión tuya" if data["visibility"] != "main" else None
        elif correction.kind == "element.confirm":
            element["certainty"] = "confirmed" if data["identity"] == "confirmed" else (
                "hypothesis" if data["identity"] == "uncertain" else element["certainty"])
            element["identity"] = data["identity"]
            if data.get("instrument"):
                element["instrumentConfirmed"] = data["instrument"]


# --- Map ----------------------------------------------------------------------------------------


def _order_and_colour(found: list[dict]) -> list[dict]:
    """Main elements by first entry, then secondary ones. Colour index is stable within the reading."""
    def first(e: dict) -> float:
        return e["appearances"][0]["start"] if e["appearances"] else 1e9
    rank = {"main": 0, "secondary": 1, "hidden": 2}
    ordered = sorted(found, key=lambda e: (rank.get(e["visibility"], 1), first(e)))
    for index, element in enumerate(ordered):
        element["id"] = f"el-{index + 1}"
        element["colorIndex"] = index % ELEMENT_COLORS
    return ordered


def _energy(song: Song) -> dict | None:
    try:
        data = analyzers.run_cached(song, "energy", {})["data"]
    except analyzers.AnalyzerError:
        return None
    return {"windows": data["windows"], "values": data["composite"]["values"], "peaks": data["peaks"],
            "note": data["composite"]["note"]}


def _region_changes(found_regions: list[dict]) -> None:
    for index, region in enumerate(found_regions):
        previous = set(found_regions[index - 1]["elements"]) if index else set()
        current = set(region["elements"])
        region["changes"] = {"added": sorted(current - previous) if index else [],
                             "removed": sorted(previous - current)}


def _functions(estimates: list[dict]) -> list[dict]:
    """Track function estimates in the element contract: id, confidence, reasons and where they come from."""
    return [{"id": f["function"], "confidence": f.get("confidence"), "reasons": f.get("reasons", []),
             "source": f.get("basis", "rules")} for f in estimates if f.get("function")]


def _merge_relations(relations: list[dict], found: list[dict]) -> list[dict]:
    """One relation per pair of elements and type; for containment, say which element is the mixed container."""
    mixed = {e["id"] for e in found if all(r["scope"] == "mixed" for r in e["representations"])}
    merged: dict[tuple, dict] = {}
    for relation in relations:
        key = (relation["type"], *sorted(relation["elements"]))
        entry = merged.setdefault(key, {**relation, "representations": [], "reasons": []})
        entry["representations"].append(relation["representations"])
        entry["reasons"].extend(r for r in relation["reasons"] if r not in entry["reasons"])
        if relation["type"] == "contained-in-mixed":
            entry["container"] = next((e for e in relation["elements"] if e in mixed), relation["elements"][1])
    return list(merged.values())


def run_composition(song: Song, params: dict) -> dict:
    analyzers.require_analysis(song)
    duration = song.project.duration or 0
    reps, absent = representations(song)
    keys = {r["key"] for r in reps}
    groups, splits, conflicts = _structural_overrides(song, keys)
    proposals = [item for op in song.operations if op.domain == "elements" and op.op == "add" for item in op.items]
    for item in proposals:
        if len(item.refs) > 1 and set(item.refs) <= keys:
            groups.append(item.refs)
            splits.difference_update(item.refs)
    built = semantic.build_elements(reps, groups, splits)
    found = built["elements"]
    _apply_descriptive(song, found, conflicts)
    found = _order_and_colour(found)
    for item in proposals:
        for element in found:
            if item.label and set(item.refs) == {r["key"] for r in element["representations"]}:
                element.update(name=item.label, nameSource="studio")
    for op in song.operations:
        if op.domain == "elements" and op.op == "relabel":
            for element in found:
                if element["id"] in op.targets:
                    element.update(name=op.label, nameSource="studio")
    anchor_to_id = {e["anchor"]: e["id"] for e in found}
    windows = analyzers.windows(song)
    notes_by_key = {r["key"]: r["notes"] for r in reps}
    for element in found:
        if all(f.get("source") != "user" for f in element["functions"]):
            element["functions"] = _functions(element["functions"])
        element["profile"] = semantic.profile(notes_by_key.get(element["notesKey"]) or [], windows)
    owner = {rep["key"]: anchor_to_id[el["anchor"]] for el in found for rep in el["representations"]}

    beat_map = song.beat_map()
    summary = song.artifact("summary", {}) or {}
    meter = regions.meter_state({**summary, "pulse": beat_map.get("pulse") or summary.get("pulse") or {}},
                                beat_map.get("meterRegions", []), duration)
    keyed = [{**e, "anchor": e["id"]} for e in found]
    found_regions = regions.build_regions(song.sections(), keyed, duration)
    for op in song.operations:
        if op.domain == "regions" and op.op == "relabel":
            for region in found_regions:
                if region["id"] in op.targets:
                    region.update(name=op.label, nameKind="interpretation")
    _region_changes(found_regions)
    found_ideas = ideas.build_ideas(song.motifs(), owner)[:MAX_IDEAS]
    energy = _energy(song)
    features = song.features()
    silences = [s for s in (find_silences(features["rms_db"], 1.0) if features is not None else [])
                if s["start"] > 1 and s["end"] < duration - 1]
    found_events = events.significant_events(keyed, found_regions, silences, [
        {"time": p["start"]} for p in (energy or {}).get("peaks", [])[:1]], song.events(), duration)

    for relation in built["relations"]:
        relation["elements"] = [anchor_to_id[a] for a in relation["elements"]]
    relations = _merge_relations(built["relations"], found)
    suggestions: dict[tuple, dict] = {}
    for suggestion in built["suggestions"]:
        ids = [anchor_to_id[a] for a in suggestion["elements"]]
        entry = suggestions.setdefault((suggestion["type"], *sorted(ids)), {**suggestion, "elements": ids, "reasons": []})
        entry["reasons"].extend(r for r in suggestion["reasons"] if r not in entry["reasons"])
    downbeats = [b["time"] for b in song.beats() if b["downbeat"]] if meter["state"] == "stable" else []
    return {
        "duration": duration,
        "meter": meter,
        "axis": "bars" if downbeats else "time",
        "downbeats": downbeats,
        "key": song.global_key() if any(o.domain == "key" for o in song.operations) else summary.get("key"),
        "windows": windows,
        "elements": found,
        "relations": relations,
        "suggestions": list(suggestions.values()),
        "conflicts": conflicts,
        "absentSources": absent,
        "regions": found_regions,
        "sections": [{"id": s["id"], "label": s["label"], "start": s["start"], "end": s["end"]} for s in song.sections()],
        "ideas": found_ideas,
        "events": found_events,
        "energy": energy,
        "limitations": [
            "Los elementos agrupan representaciones técnicas con reglas explícitas; en caso de duda quedan separados.",
            "Los nombres son neutrales salvo que procedan de datos nativos o los cambies tú.",
            "Una región sin actividad detectada no es un silencio confirmado.",
        ],
    }


# --- Region comparison ----------------------------------------------------------------------------


def _span(params: dict, prefix: str, duration: float) -> dict:
    try:
        start, end = float(params[f"{prefix}Start"]), float(params[f"{prefix}End"])
    except (KeyError, TypeError, ValueError) as error:
        raise analyzers.AnalyzerError("Indica el inicio y el fin de las dos regiones.") from error
    start, end = max(0.0, start), min(duration, end)
    if end - start < 1:
        raise analyzers.AnalyzerError("Cada región debe durar al menos un segundo.")
    return {"start": start, "end": end}


def _mean_energy(energy: dict | None, span: dict) -> float | None:
    if not energy:
        return None
    values = [v for (a, b), v in zip(energy["windows"], energy["values"], strict=False)
              if v is not None and a >= span["start"] and b <= span["end"]]
    return round(sum(values) / len(values), 3) if values else None


def run_composition_compare(song: Song, params: dict) -> dict:
    """What each element does in region B compared with region A, measured on its own notes."""
    reading = analyzers.run_cached(song, "composition", {})["data"]
    duration = reading["duration"]
    a, b = _span(params, "a", duration), _span(params, "b", duration)
    reps, _ = representations(song)
    notes_by_key = {r["key"]: r["notes"] for r in reps}
    rows = compare.compare_regions(reading["elements"], notes_by_key, a, b)
    energy = {"a": _mean_energy(reading["energy"], a), "b": _mean_energy(reading["energy"], b)}
    return {
        "a": a, "b": b, "elements": rows, "energy": energy,
        "limitations": [
            "«Permanece» significa sin cambios medibles en densidad, registro y alturas; puede cambiar el sonido, "
            "la articulación o la mezcla, que estos descriptores no ven.",
            "Un elemento sin notas suficientes en alguna región queda indeterminado.",
        ],
    }


# --- Coexistence (Voces) --------------------------------------------------------------------------


def run_composition_vertical(song: Song, params: dict) -> dict:
    """Register, activity, coexistence and motion of the elements in the whole piece or in one span."""
    reading = analyzers.run_cached(song, "composition", {})["data"]
    start, end = analyzers.region(song, params)
    reps, _ = representations(song)
    notes_by_key = {r["key"]: r["notes"] for r in reps}
    result = vertical.analyze_vertical(reading["elements"], notes_by_key, start, end)
    return {**result, "limitations": [
        "El movimiento entre dos elementos se mide entre ataques de la transcripción: con acordes es aproximado.",
        "Figura y fondo son una interpretación a partir del registro, la textura y la presencia; no de la mezcla.",
        "Compartir registro no significa ser el mismo elemento: solo indica que pueden enmascararse.",
    ]}


# --- Sound character ------------------------------------------------------------------------------

SOUND_SECONDS = 20.0


def _sound_source(song: Song, reading: dict, element_id: str | None) -> tuple[str, str, str | None]:
    """(track key, source kind, why the element itself could not be measured)."""
    if not element_id:
        return "original", "mix", None
    element = next((e for e in reading["elements"] if e["id"] == element_id), None)
    if element is None:
        raise analyzers.AnalyzerError("Ese elemento no existe en la lectura actual.")
    if element["audioKey"] and element["audioKind"] in ("native", "stem"):
        return element["audioKey"], element["audioKind"], None
    return "original", "mix", f"«{element['name']}» no tiene audio propio: se mide la mezcla."


def _measure(song: Song, track_key: str, span: dict) -> dict:
    from musiclens_engine.studio import spectrum

    path = analyzers._audio_file(song, analyzers._audio_track(song, track_key))
    middle = (span["start"] + span["end"]) / 2
    start = max(span["start"], middle - SOUND_SECONDS / 2)
    end = min(span["end"], start + SOUND_SECONDS)
    stereo, rate = spectrum.read_region(path, start, end)
    return {**spectrum.describe_sonority(stereo, rate), "measured": {"start": round(start, 2), "end": round(end, 2)}}


def run_composition_sound(song: Song, params: dict) -> dict:
    """Sound character of a source in two spans: what changes beyond each descriptor's threshold."""
    reading = analyzers.run_cached(song, "composition", {})["data"]
    duration = reading["duration"]
    a, b = _span(params, "a", duration), _span(params, "b", duration)
    track_key, source, fallback = _sound_source(song, reading, params.get("element"))
    measured_a, measured_b = _measure(song, track_key, a), _measure(song, track_key, b)
    silent = sound.silent_side(measured_a, measured_b)
    changes = [] if silent else sound.compare_sound(measured_a, measured_b)
    limitations = [sound.SOURCE_NOTES[source],
                   f"Cada tramo se mide en un máximo de {SOUND_SECONDS:.0f} s centrales.",
                   "El centroide espectral se relaciona con el brillo, pero no es el brillo percibido."]
    if fallback:
        limitations.insert(0, fallback)
    keep = ("centroidHz", "rmsDb", "sideToMidDb", "flatness")
    return {
        "a": a, "b": b, "trackKey": track_key, "source": source, "fallback": fallback, "changes": changes,
        "status": "undetermined" if silent else "changes" if changes else "no-measured-change",
        "verdict": sound.verdict(changes, silent),
        "measurements": {"a": {k: measured_a["measurements"][k] for k in keep},
                         "b": {k: measured_b["measurements"][k] for k in keep}},
        "measured": {"a": measured_a["measured"], "b": measured_b["measured"]},
        "limitations": limitations,
    }


# --- Musical material (Lenguaje) ------------------------------------------------------------------


def run_composition_language(song: Song, params: dict) -> dict:
    """Tonal territory in four weightings, local key per region, harmony blocks and ideas with their real notes."""
    reading = analyzers.run_cached(song, "composition", {})["data"]
    start, end = analyzers.region(song, params)
    reps, _ = representations(song)
    notes_by_key = {r["key"]: r["notes"] for r in reps}
    main = [e for e in reading["elements"] if e["visibility"] == "main" and not e["isDrum"] and e["notesKey"]]
    notes_of = {e["id"]: notes_by_key.get(e["notesKey"], []) for e in reading["elements"] if e["notesKey"]}
    chosen = [e for e in main if not params.get("element") or e["id"] == params["element"]]

    def inside(notes: list[dict]) -> list[dict]:
        return [n for n in notes if start <= n["start"] < end]

    pooled = [n for e in chosen for n in inside(notes_of[e["id"]])]
    chords = [c for c in song.chords() if c["end"] > start and c["start"] < end]
    return {
        "start": start, "end": end, "element": params.get("element"),
        "key": reading["key"],
        "territory": language.pitch_class_views(pooled),
        "byElement": [{"element": e["id"], "views": language.pitch_class_views(inside(notes_of[e["id"]]))}
                      for e in chosen],
        "regionKeys": language.region_keys(reading["regions"], [n for e in main for n in notes_of[e["id"]]]),
        "harmony": language.harmony_blocks(chords),
        "ideas": language.ideas_with_notes(reading["ideas"], notes_by_key),
        "limitations": [
            "Las alturas vienen de transcripciones: son estimaciones, no la partitura.",
            "La tonalidad por región se estima con las notas de los elementos principales; la global, con los acordes.",
            "Los tramos sin acorde detectado (N) quedan como desconocidos: no se rellenan con el acorde vecino.",
            "El acento se aproxima con la velocidad de ataque si la transcripción la da; si no, con la duración.",
        ],
    }
