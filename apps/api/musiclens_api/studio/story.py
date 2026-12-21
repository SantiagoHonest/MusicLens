"""Composition Story and Composition Relationships: two readings built from the analyzers that already exist.

Story is the piece as a sequence of significant events at three scales (macro: piece, meso: section or phrase,
micro: a pattern, an attack, a silence), with a per-section map of what stays, appears, disappears or changes.
Relationships is how two or more layers live together: time, register, attacks and function, with localised
examples and listening steps. Neither one judges the music: they describe and point to evidence.
"""

from __future__ import annotations

import hashlib
from itertools import combinations

import numpy as np

from ..services.library import Song
from . import analyzers

MAX_EVENTS = 160
MAX_PAIRS = 6
ATTACK_TOLERANCE = 0.04


def _scale(start: float, end: float | None) -> str:
    length = (end or start) - start
    return "macro" if length >= 20 else "meso" if length >= 3 else "micro"


def _event(kind: str, time: float, title: str, *, end: float | None = None, scale: str | None = None,
           dimensions: list[str] | None = None, tracks: list[str] | None = None, evidence: list[str] | None = None,
           change: str = "punctual", provenance: str = "symbolic-inferred", insight: str | None = None) -> dict:
    return {
        "id": f"{kind}:{round(time, 2)}:{hashlib.sha1(title.encode()).hexdigest()[:6]}",
        "type": kind, "time": round(time, 3), "end": round(end, 3) if end is not None else None,
        "scale": scale or _scale(time, end), "change": change, "title": title, "dimensions": dimensions or [],
        "tracks": tracks or [], "evidenceIds": evidence or [], "provenance": provenance, "insightId": insight,
    }


def _safe(song: Song, analyzer_id: str, params: dict | None = None) -> dict | None:
    try:
        return analyzers.run_cached(song, analyzer_id, params or {})["data"]
    except analyzers.AnalyzerError:
        return None


def _section_map(song: Song, layers: dict | None, development: dict | None) -> list[dict]:
    """Per section: active layers, chords, and the measured changes from the previous section."""
    sections = song.sections()
    labels = {t["key"]: t["label"] for t in song.tracks()}
    chords = song.chords()
    steps = (development or {}).get("steps", [])
    result = []
    for index, section in enumerate(sections):
        active = []
        if layers and layers["layers"]:
            spans = layers["windows"]
            inside = [i for i, (a, b) in enumerate(spans) if a < section["end"] and b > section["start"]]
            for layer in layers["layers"]:
                share = np.mean([layer["activity"][i] >= 0.3 for i in inside]) if inside else 0
                if share >= 0.3:
                    active.append(layer["key"])
        names = sorted({c["label"] for c in chords if c["end"] > section["start"] and c["start"] < section["end"]
                        and c["label"] != "N"})
        step = steps[index - 1] if 0 < index <= len(steps) else None
        result.append({
            "id": section["id"], "label": section["label"], "start": section["start"], "end": section["end"],
            "layers": active, "layerLabels": [labels.get(k, k) for k in active], "chords": names[:12],
            "returnsTo": [s["index"] for s in section.get("similar_to", []) if s["index"] < index],
            "changes": {
                "added": [item["label"] for item in step["added"] if item["kind"] == "track"][:8] if step else [],
                "removed": [item["label"] for item in step["removed"] if item["kind"] == "track"][:8] if step else [],
                "modified": [item["label"] for item in step["modified"]][:8] if step else [],
                "text": [c["text"] for c in step["changes"]][:6] if step else [],
            },
        })
    return result


def _answers(song: Song, layers: dict | None, sections: list[dict]) -> dict:
    """Short answers for the whole piece: what stays, what appears later, what leaves, how much is new material."""
    labels = {t["key"]: t["label"] for t in song.tracks()}
    stays, appears, leaves = [], [], []
    if layers and layers["layers"]:
        for layer in layers["layers"]:
            if layer["permanence"] >= 0.85:
                stays.append(labels.get(layer["key"], layer["key"]))
    if sections:
        first, last = set(sections[0]["layers"]), set(sections[-1]["layers"])
        every = {k for s in sections for k in s["layers"]}
        appears = [labels.get(k, k) for k in every - first]
        leaves = [labels.get(k, k) for k in first - last]
    returns = sum(1 for s in sections if s["returnsTo"])
    return {"stays": stays, "appears": appears, "leaves": leaves, "sectionReturns": returns,
            "newSections": len(sections) - returns}


def run_story(song: Song, params: dict) -> dict:
    analyzers.require_analysis(song)
    duration = song.project.duration or 0
    labels = {t["key"]: t["label"] for t in song.tracks()}
    layers, development = _safe(song, "layers"), _safe(song, "development")
    energy, space, motifs = _safe(song, "energy"), _safe(song, "negative-space"), song.motifs()
    insights = (_safe(song, "insights") or {}).get("insights", [])
    events: list[dict] = []
    sections = song.sections()
    for index, section in enumerate(sections):
        back = [s for s in section.get("similar_to", []) if s["index"] < index]
        title = f"Sección {section['label']}" + (f" (vuelve {sections[back[0]['index']]['label']})" if back else "")
        events.append(_event("section", section["start"], title, end=section["end"], scale="macro",
                             dimensions=["form"], evidence=[section["id"]], provenance="audio-inferred"))
    for item in song.events():
        if item["type"] in ("entry", "exit"):
            events.append(_event(item["type"], item["time"], item["description"], scale="meso",
                                 dimensions=["layers"], tracks=item.get("track_keys", []), evidence=[item["id"]]))
    if energy and energy["peaks"]:
        peak = max(energy["peaks"], key=lambda p: p["value"])
        events.append(_event("peak", peak["start"], "Punto de mayor energía estimada", end=peak["end"],
                             dimensions=["dynamics", "tension"], provenance="pedagogical-interpretation"))
    for silence in (space or {}).get("silences", []):
        if silence["start"] > 1 and silence["end"] < duration - 1:
            events.append(_event("silence", silence["start"], "Silencio", end=silence["end"], scale="micro",
                                 dimensions=["negative_space"], provenance="audio-measured"))
    for motif in motifs[:6]:
        occurrences = motif["occurrences"]
        if not occurrences:
            continue
        name = labels.get(motif["trackKey"], motif["trackKey"])
        events.append(_event("motif", occurrences[0]["start"], f"Aparece un motivo en {name}",
                             end=occurrences[0]["end"], scale="meso", dimensions=["motifs"],
                             tracks=[motif["trackKey"]], evidence=[motif["id"]]))
        for previous, occurrence in zip(occurrences, occurrences[1:], strict=False):
            if occurrence["start"] - previous["end"] > 8:
                events.append(_event("motif", occurrence["start"], f"Vuelve el motivo de {name}",
                                     end=occurrence["end"], scale="meso", dimensions=["motifs"],
                                     tracks=[motif["trackKey"]], evidence=[motif["id"]]))
    for insight in insights:
        events.append(_event("insight", insight["start"], insight["title"], end=insight["end"],
                             dimensions=[insight["dimension"]], tracks=insight["elements"]["tracks"],
                             evidence=insight["evidenceIds"], change=insight.get("change") or "punctual",
                             provenance="pedagogical-interpretation", insight=insight["id"]))
    if song.project.source_type == "synthmate":
        scenes = _safe(song, "scene-architecture")
        for played in (scenes or {}).get("played", [])[:40]:
            if "start" in played:
                events.append(_event("scene", played["start"], f"Escena {played.get('sceneId', '')}",
                                     end=played.get("end"), scale="macro", dimensions=["native"],
                                     provenance="native-performed"))
    events.sort(key=lambda e: (e["time"], ["macro", "meso", "micro"].index(e["scale"])))
    section_map = _section_map(song, layers, development)
    return {
        "duration": duration,
        "events": events[:MAX_EVENTS],
        "sections": section_map,
        "answers": _answers(song, layers, section_map),
        "limitations": [
            "Los acontecimientos combinan medidas, detecciones e interpretaciones: cada uno dice su procedencia.",
            "El punto de mayor energía es una estimación compuesta, no una medida de la emoción.",
        ],
    }


# --- Relationships ----------------------------------------------------------------------------


def _attack_coincidence(a: list[float], b: list[float]) -> float | None:
    if not a or not b:
        return None
    other = np.asarray(sorted(b))
    hits = 0
    for time in a:
        index = int(np.searchsorted(other, time))
        near = [abs(other[i] - time) for i in (index - 1, index) if 0 <= i < len(other)]
        hits += bool(near) and min(near) <= ATTACK_TOLERANCE
    return round(hits / len(a), 3)


def _attacks(track: dict) -> list[float]:
    times, last = [], -1.0
    for note in sorted(track["notes"], key=lambda n: n["start"]):
        if note["start"] - last > 0.03:
            times.append(note["start"])
            last = note["start"]
    return times


def _register(track: dict) -> dict | None:
    pitches = [n["pitch"] for n in track["notes"]]
    if not pitches or track["isDrum"]:
        return None
    return {"low": int(min(pitches)), "high": int(max(pitches)), "median": float(np.median(pitches))}


def _range_share(a: dict | None, b: dict | None) -> float | None:
    if not a or not b:
        return None
    overlap = min(a["high"], b["high"]) - max(a["low"], b["low"])
    narrower = min(a["high"] - a["low"], b["high"] - b["low"]) or 1
    return round(max(0.0, overlap) / narrower, 2)


def _timeline(layers: dict, a: str, b: str) -> list[str]:
    """One letter per window: J (both), A, B or · (neither)."""
    act = {layer["key"]: layer["activity"] for layer in layers["layers"]}
    codes = []
    for x, y in zip(act.get(a, []), act.get(b, []), strict=False):
        codes.append("J" if x >= 0.3 and y >= 0.3 else "A" if x >= 0.3 else "B" if y >= 0.3 else "·")
    return codes


def _sentences(name_a: str, name_b: str, pair: dict) -> list[str]:
    """Plain descriptions, never a verdict."""
    out = []
    if pair["activity"]:
        overlap, alternation = pair["activity"]["overlap"], pair["activity"]["alternation"]
        if alternation >= 0.6:
            out.append(f"{name_a} y {name_b} se turnan: rara vez suenan a la vez.")
        elif overlap >= 0.6:
            out.append(f"{name_a} y {name_b} suenan juntas la mayor parte del tiempo.")
    if pair["register"] and pair["register"]["separation"] is not None:
        distance = abs(pair["register"]["separation"])
        if distance >= 12:
            out.append(f"Están a {distance:.0f} semitonos de distancia (medianas): ocupan registros distintos.")
        elif pair["register"]["rangeShare"] and pair["register"]["rangeShare"] >= 0.6:
            out.append("Comparten buena parte de su registro: pueden reforzarse o competir; escúchalas juntas.")
    if pair["attacks"] and pair["attacks"]["coincidence"] is not None:
        share = pair["attacks"]["coincidence"]
        if share <= 0.35:
            out.append(f"Solo el {share * 100:.0f} % de los ataques de {name_a} coincide con {name_b}: sus ritmos encajan.")
        elif share >= 0.7:
            out.append(f"El {share * 100:.0f} % de los ataques de {name_a} coincide con {name_b}: atacan juntas.")
    return out


def _examples(layers: dict | None, timeline: list[str]) -> list[dict]:
    if not layers:
        return []
    found, seen = [], set()
    for index, code in enumerate(timeline):
        if code in ("J", "A", "B") and code not in seen:
            seen.add(code)
            a, b = layers["windows"][index]
            found.append({"code": code, "start": a, "end": min(b + (b - a), layers["windows"][-1][1])})
    return found


def run_relationships(song: Song, params: dict) -> dict:
    analyzers.require_analysis(song)
    start, end = analyzers.region(song, params)
    tracks = {t["key"]: t for t in analyzers.track_inputs(song, start, end) if t["notes"] or t["hasAudio"]}
    layers = _safe(song, "layers", {"start": start, "end": end})
    wanted = [k for k in (params.get("trackKeys") or []) if k in tracks]
    if len(wanted) < 2:
        ranked = [k for k in (layers or {}).get("hierarchy", []) if k in tracks and not tracks[k]["isDrum"]]
        wanted = (wanted + [k for k in ranked if k not in wanted])[:4]
    if len(wanted) < 2:
        raise analyzers.AnalyzerError("Hacen falta al menos dos capas con notas o audio para relacionarlas.")
    pairs_by_key = {tuple(sorted(p["tracks"])): p for p in (layers or {}).get("pairs", [])}
    pairs = []
    for a, b in list(combinations(wanted, 2))[:MAX_PAIRS]:
        ta, tb = tracks[a], tracks[b]
        reg_a, reg_b = _register(ta), _register(tb)
        activity = pairs_by_key.get(tuple(sorted((a, b))))
        timeline = _timeline(layers, a, b) if layers and layers["layers"] else []
        pair = {
            "tracks": [a, b],
            "activity": {k: activity[k] for k in ("overlap", "alternation", "complementarity")} if activity else None,
            "register": {"a": reg_a, "b": reg_b,
                         "separation": round(reg_b["median"] - reg_a["median"], 1) if reg_a and reg_b else None,
                         "rangeShare": _range_share(reg_a, reg_b)} if reg_a or reg_b else None,
            "attacks": {"coincidence": _attack_coincidence(_attacks(ta), _attacks(tb)),
                        "countA": len(_attacks(ta)), "countB": len(_attacks(tb))} if ta["notes"] and tb["notes"]
            else None,
            "functions": {a: [f["label"] for f in ta["functions"]][:3], b: [f["label"] for f in tb["functions"]][:3]},
            "timeline": timeline,
            "examples": _examples(layers, timeline),
        }
        pair["sentences"] = _sentences(ta["label"], tb["label"], pair)
        pairs.append(pair)
    return {
        "start": start, "end": end,
        "tracks": [{"key": k, "label": tracks[k]["label"], "family": tracks[k]["family"],
                    "functions": [f["label"] for f in tracks[k]["functions"]][:3], "register": _register(tracks[k]),
                    "hasAudio": tracks[k]["hasAudio"], "attacks": len(_attacks(tracks[k]))} for k in wanted],
        "windows": (layers or {}).get("windows", []),
        "pairs": pairs,
        "limitations": [
            "Coincidir en registro o en el tiempo no es un defecto ni demuestra enmascaramiento: escúchalo.",
            "Las relaciones se calculan sobre notas transcritas o del archivo; la actividad, por ventanas.",
        ],
    }
