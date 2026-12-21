"""Analyses that only exist for native projects: what the instrument configured, compared with what sounded.

Every value says where it comes from: `native-configured` (set in SynthMate), `native-performed` (played and
recorded there), `symbolic-inferred` (computed by MusicLens from those notes) or `audio-measured`. Findings
are observations with evidence, never verdicts.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from .native import TempoMap, native_function
from .taxonomy import FUNCTIONS

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_name(pitch: int) -> str:
    return f"{NOTE_NAMES[pitch % 12]}{pitch // 12 - 1}"


def _fact(value, provenance: str) -> dict:
    return {"value": value, "provenance": provenance}


def _range(notes: list[dict]) -> dict | None:
    if not notes:
        return None
    # 5th to 95th percentile: a single stray note does not define the register.
    pitches = sorted(n["pitch"] for n in notes)
    low, high = pitches[int(len(pitches) * 0.05)], pitches[min(len(pitches) - 1, int(len(pitches) * 0.95))]
    return {"low": low, "high": high, "label": f"{note_name(low)}–{note_name(high)}"}


def _active_seconds(notes: list[dict]) -> float:
    """Union of sounding intervals: how long the layer actually sounds."""
    total, end = 0.0, -1.0
    for note in sorted(notes, key=lambda n: n["start"]):
        if note["end"] <= end:
            continue
        total += note["end"] - max(note["start"], end)
        end = note["end"]
    return total


def _overlap(a: list[dict], b: list[dict]) -> float:
    """Seconds in which both layers sound at the same time."""
    spans_a = sorted((n["start"], n["end"]) for n in a)
    spans_b = sorted((n["start"], n["end"]) for n in b)
    i = j = 0
    total = 0.0
    while i < len(spans_a) and j < len(spans_b):
        start, end = max(spans_a[i][0], spans_b[j][0]), min(spans_a[i][1], spans_b[j][1])
        total += max(0.0, end - start)
        if spans_a[i][1] < spans_b[j][1]:
            i += 1
        else:
            j += 1
    return total


# --- Layer ecology ----------------------------------------------------------------------------


def layer_ecology(snapshot: dict, timeline: dict, estimated: dict[str, list[dict]] | None = None) -> dict:
    """Each layer's niche: configured role and register against what it played, and who shares its space."""
    estimated = estimated or {}
    tracks = {t["layerId"]: t for t in timeline["tracks"]}
    duration = max(timeline["duration"], 1e-6)
    bars = max(len(timeline["downbeats"]), 1)
    layers, findings = [], []
    for layer in snapshot.get("layers") or []:
        notes = tracks.get(layer["id"], {}).get("notes", [])
        configured = native_function(layer)
        guessed = [f["function"] for f in estimated.get(f"sm:{layer['id']}", []) if f.get("basis") != "native"]
        played = _range(notes)
        layers.append({
            "layerId": layer["id"],
            "name": layer.get("name") or layer["id"],
            "type": layer.get("type"),
            "configuredFunction": _fact(configured, "native-configured"),
            "configuredDescription": (layer.get("assignedFunction") or {}).get("description"),
            "estimatedFunctions": _fact(guessed[:2], "symbolic-inferred"),
            "configuredRegister": _fact(layer.get("configuredRegister"), "native-configured"),
            "effectiveRegister": _fact(layer.get("effectiveRegister"), "native-configured"),
            "playedRegister": _fact(played, "native-performed"),
            "presence": _fact(round(_active_seconds(notes) / duration, 3), "symbolic-inferred"),
            "notesPerBar": _fact(round(len(notes) / bars, 2), "symbolic-inferred"),
            "mix": _fact({k: layer.get(k) for k in ("volume", "pan", "mute", "solo")}, "native-configured"),
            "loops": len(layer.get("loopIds") or []),
            "state": layer.get("state"),
        })
        if configured and guessed and configured not in guessed:
            findings.append(_finding(
                "function-contrast", [layer["id"]],
                f"«{layer.get('name')}» está configurada como {FUNCTIONS[configured][0].lower()}, pero sus notas se "
                f"comportan como {FUNCTIONS[guessed[0]][0].lower()}.", "symbolic-inferred",
                {"configured": configured, "estimated": guessed[:2]},
            ))
        if layer.get("state") == "sounding" and not notes and not tracks.get(layer["id"], {}).get("audio"):
            # Generated layers (the Mate, generated drums) are not written down: only live events carry them.
            findings.append(_finding("unwritten-layer", [layer["id"]],
                                     f"«{layer.get('name')}» suena, pero sus notas no están escritas: se generan en "
                                     "directo y solo aparecen en los eventos capturados.",
                                     "native-configured", {"state": layer.get("state")}))
    findings.extend(_collisions(layers, tracks))
    return {"layers": layers, "findings": findings, "duration": timeline["duration"]}


def _collisions(layers: list[dict], tracks: dict[str, dict]) -> list[dict]:
    """Pairs that share register and time: candidates for masking, worth listening to."""
    found = []
    for a, b in combinations([layer for layer in layers if layer["playedRegister"]["value"]], 2):
        ra, rb = a["playedRegister"]["value"], b["playedRegister"]["value"]
        shared = min(ra["high"], rb["high"]) - max(ra["low"], rb["low"])
        if shared < 5:
            continue
        together = _overlap(tracks[a["layerId"]]["notes"], tracks[b["layerId"]]["notes"])
        if together < 2.0:
            continue
        found.append(_finding(
            "register-collision", [a["layerId"], b["layerId"]],
            f"«{a['name']}» y «{b['name']}» comparten {shared} semitonos de registro durante {together:.0f} s: "
            "escúchalas juntas para ver si se tapan.", "symbolic-inferred",
            {"sharedSemitones": shared, "secondsTogether": round(together, 1)},
        ))
    return found


TITLES = {
    "function-contrast": "Función configurada frente a la medida",
    "unwritten-layer": "Capa generada en directo",
    "register-collision": "Dos capas en el mismo registro",
    "loop-transformed": "Un loop que cambió",
    "loop-ostinato": "Un loop como suelo",
    "scene-contrast": "Cambio de escena fuerte",
    "scene-unplayed": "Escenas que no sonaron",
    "patch-signature": "La firma del sonido",
    "history-turn": "El giro de la composición",
    "missing-family": "Una familia que falta",
    "tempo-gap": "Diferencia de tempo",
    "form-pace": "Ritmo de la forma",
}


def _finding(kind: str, elements: list[str], text: str, provenance: str, evidence: dict) -> dict:
    """The shared finding shape (kind/title/body), plus where the data comes from."""
    return {"type": kind, "kind": "detection" if provenance.startswith("native") else "inference",
            "title": TITLES[kind], "body": text, "elements": elements, "provenance": provenance, "evidence": evidence}


# --- Loops ------------------------------------------------------------------------------------


def _note_key(note: dict) -> tuple:
    return (int(note["tick"]), int(note["pitch"]))


def loop_evolution(snapshot: dict, loop_events: list[dict] | None = None) -> dict:
    """What each loop became: original against effective content, overdubs, transformations and appearances."""
    ppq = int(snapshot["transport"].get("ppq") or 960)
    tempo = TempoMap.from_transport(snapshot["transport"])
    loops, findings = [], []
    events = Counter(e.get("loopId") for e in loop_events or [])
    for loop in snapshot.get("loops") or []:
        original = {_note_key(n): n for n in loop["content"]["original"]}
        effective = {_note_key(n): n for n in loop["content"]["effective"]}
        added, removed = set(effective) - set(original), set(original) - set(effective)
        instances = loop.get("instances") or []
        heard = sum(tempo.seconds(i["endTick"]) - tempo.seconds(i["startTick"]) for i in instances)
        item = {
            "loopId": loop["id"], "name": loop.get("name") or loop["id"], "layerId": loop["layerId"],
            "kind": loop["kind"], "madeBy": loop.get("madeBy"),
            "lengthBeats": _fact(round(loop["lengthTicks"] / ppq, 2), "native-configured"),
            "notes": _fact(len(effective), "native-performed"),
            "added": len(added), "removed": len(removed),
            "overdubs": _fact(int(loop.get("overdubs") or 0), "native-performed"),  # passes on top of the first take
            "transformations": _fact([t["kind"] for t in loop.get("transformations") or []], "native-performed"),
            "variations": len(loop.get("variations") or []),
            "lengthChanges": len(loop.get("lengthChanges") or []),
            "appearances": _fact(len(instances), "native-performed"),
            "secondsHeard": round(heard, 2),
            "scenes": sorted({i["sceneId"] for i in instances if i.get("sceneId")}),
            "liveEvents": events.get(loop["id"], 0),
            "revision": loop.get("revision"),
            "playback": loop.get("playback"),
        }
        loops.append(item)
        if added or removed:
            findings.append(_finding("loop-transformed", [loop["id"]],
                                     f"«{item['name']}» cambió desde que se grabó: {len(added)} notas nuevas y "
                                     f"{len(removed)} quitadas.", "native-performed",
                                     {"added": len(added), "removed": len(removed)}))
        if len(instances) >= 4 and not added and not removed:
            findings.append(_finding("loop-ostinato", [loop["id"]],
                                     f"«{item['name']}» se repite {len(instances)} veces sin cambios: funciona como "
                                     "suelo fijo de la pieza.", "native-performed", {"appearances": len(instances)}))
    return {"loops": loops, "findings": findings}


# --- Scenes -----------------------------------------------------------------------------------


def scene_architecture(snapshot: dict, timeline: dict) -> dict:
    """Saved scenes in order, how they differ from the previous one, and which ones were actually played."""
    played = Counter(s["sceneId"] for s in timeline.get("sections", []))
    names = {layer["id"]: layer.get("name") or layer["id"] for layer in snapshot.get("layers") or []}
    scenes, findings, previous = [], [], None
    for scene in sorted(snapshot.get("scenes") or [], key=lambda s: s.get("order", 0)):
        active = set(scene.get("activeLayers") or [])
        entering = sorted(active - previous) if previous is not None else sorted(active)
        leaving = sorted(previous - active) if previous is not None else []
        scenes.append({
            "sceneId": scene["id"], "name": scene.get("name") or scene["id"], "order": scene.get("order"),
            "activeLayers": _fact(sorted(active), "native-configured"),
            "entering": [names.get(i, i) for i in entering], "leaving": [names.get(i, i) for i in leaving],
            "durationBars": _fact(scene.get("durationBars"), "native-configured"),
            "repeats": (scene.get("transport") or {}).get("repeats"),
            "bpm": (scene.get("transport") or {}).get("bpm"),
            "transitions": scene.get("transitions"),
            "timesPlayed": _fact(played.get(scene["id"], 0), "native-performed"),
            "unsaved": scene.get("unsaved", False),
        })
        if previous is not None and len(entering) + len(leaving) >= 3:
            findings.append(_finding("scene-contrast", [scene["id"]],
                                     f"Al pasar a «{scene.get('name')}» cambian {len(entering) + len(leaving)} capas "
                                     "a la vez: es un contraste fuerte.", "native-configured",
                                     {"entering": entering, "leaving": leaving}))
        previous = active
    unused = [s for s in scenes if s["timesPlayed"]["value"] == 0]
    if timeline.get("sections") and unused:
        findings.append(_finding("scene-unplayed", [s["sceneId"] for s in unused],
                                 f"{len(unused)} escena(s) guardadas no sonaron en lo capturado.", "native-performed",
                                 {"scenes": [s["name"] for s in unused]}))
    return {"scenes": scenes, "played": timeline.get("sections", []), "findings": findings}


# --- Synth anatomy ----------------------------------------------------------------------------


def synth_anatomy(snapshot: dict, layer_id: str, manifest: dict | None = None) -> dict:
    """The sound of one layer as SynthMate built it, each parameter explained with the manifest's own words."""
    layer = next((item for item in snapshot.get("layers") or [] if item["id"] == layer_id), None)
    if layer is None:
        raise ValueError(f"La capa {layer_id[:40]} no está en el proyecto.")
    instrument = next((i for i in snapshot.get("instruments") or [] if i.get("id") == layer.get("instrumentId")), None)
    patch = next((p for p in snapshot.get("synthPatches") or [] if p.get("layerId") == layer_id), None)
    effects = [e for e in snapshot.get("effects") or [] if e.get("layerId") == layer_id]
    known = {p["id"]: p for p in (manifest or {}).get("parameters") or []}
    groups: dict[str, list[dict]] = {}
    for parameter in (patch or instrument or {}).get("parameters") or []:
        spec = known.get(parameter["id"], {})
        groups.setdefault(spec.get("group", "otros"), []).append({
            "id": parameter["id"],
            "label": spec.get("label", parameter["id"]),
            "value": parameter["value"],  # normalised 0..1 as SynthMate stores it
            "unitValue": parameter.get("unitValue"),
            "unit": spec.get("unit"),
            "range": spec.get("range"),
            "default": spec.get("defaultValue"),
            "changedFromDefault": spec.get("defaultValue") is not None
            and abs(float(parameter["value"]) - float(spec["defaultValue"])) > 0.02,
            "provenance": "native-configured",
        })
    blocks = {name: (instrument or {}).get(name) for name in ("oscillators", "envelopes", "filters", "lfos",
                                                               "modulation") if (instrument or {}).get(name)}
    changed = [p for group in groups.values() for p in group if p["changedFromDefault"]]
    findings = []
    if changed:
        findings.append(_finding("patch-signature", [layer_id],
                                 f"Lo que distingue este sonido de su punto de partida: "
                                 f"{', '.join(p['label'] for p in changed[:5])}.", "native-configured",
                                 {"parameters": [p["id"] for p in changed]}))
    return {
        "layerId": layer_id, "name": layer.get("name"), "preset": layer.get("preset"),
        "instrument": {k: (instrument or {}).get(k) for k in ("id", "name", "family", "engine", "version")},
        "groups": groups, "blocks": blocks, "fm": (instrument or {}).get("fm"),
        "effects": [{"id": e["id"], "kind": e["kind"], "bypassed": e.get("bypassed"),
                     "parameters": e.get("parameters")} for e in effects],
        "unsupported": [u for u in (snapshot.get("capabilities") or {}).get("unsupportedFields") or []
                        if u.get("path", "").startswith(("instruments", "synthPatches", "effects"))],
        "findings": findings,
    }


# --- History ----------------------------------------------------------------------------------


def revision_summary(snapshot: dict) -> dict:
    loops = snapshot.get("loops") or []
    return {
        "revision": snapshot["projectRevision"],
        "capturedAt": snapshot.get("capturedAt"),
        "bpm": snapshot["transport"].get("bpm"),
        "tonality": (snapshot.get("metadata") or {}).get("tonality"),
        "layers": sorted(layer["id"] for layer in snapshot.get("layers") or []),
        "scenes": sorted(scene["id"] for scene in snapshot.get("scenes") or []),
        "loops": {loop["id"]: (loop.get("revision"), len(loop["content"]["effective"])) for loop in loops},
    }


def composition_history(summaries: list[dict]) -> dict:
    """What changed between consecutive revisions, oldest first: the path the piece took."""
    ordered = sorted(summaries, key=lambda s: s["revision"])
    steps, findings = [], []
    for before, after in zip(ordered, ordered[1:], strict=False):
        changed_loops = [k for k in after["loops"] if k in before["loops"] and after["loops"][k] != before["loops"][k]]
        step = {
            "from": before["revision"], "to": after["revision"], "capturedAt": after["capturedAt"],
            "layersAdded": sorted(set(after["layers"]) - set(before["layers"])),
            "layersRemoved": sorted(set(before["layers"]) - set(after["layers"])),
            "scenesAdded": sorted(set(after["scenes"]) - set(before["scenes"])),
            "loopsAdded": sorted(set(after["loops"]) - set(before["loops"])),
            "loopsChanged": changed_loops,
            "tempo": [before["bpm"], after["bpm"]] if before["bpm"] != after["bpm"] else None,
            "tonality": [before["tonality"], after["tonality"]] if before["tonality"] != after["tonality"] else None,
        }
        step["size"] = sum(len(step[k]) for k in ("layersAdded", "layersRemoved", "scenesAdded", "loopsAdded",
                                                     "loopsChanged")) + bool(step["tempo"]) + bool(step["tonality"])
        steps.append(step)
    if steps:
        biggest = max(steps, key=lambda s: s["size"])
        if biggest["size"]:
            findings.append(_finding("history-turn", [str(biggest["to"])],
                                     f"El mayor cambio llegó en la revisión {biggest['to']}.", "native-performed",
                                     {k: biggest[k] for k in ("layersAdded", "loopsAdded", "loopsChanged",
                                                              "scenesAdded")}))
    return {"revisions": [{k: s[k] for k in ("revision", "capturedAt", "bpm", "tonality")} for s in ordered],
            "steps": steps, "findings": findings}


# --- Reference bridge -------------------------------------------------------------------------


def profile_of(overview: dict) -> dict:
    """The comparable outline of a song from MusicLens's own analysis (works for audio and native alike)."""
    families = Counter()
    registers: dict[str, list[int]] = {}
    for track in overview["tracks"]:
        family = track.get("family") or "unclassified"
        families[family] += 1
        if track.get("pitchRange"):
            registers.setdefault(family, []).extend(track["pitchRange"])
    sections = overview.get("sections") or []
    return {
        "tempo": overview.get("tempo"),
        "key": overview.get("key"),
        "families": dict(families),
        "registers": {f: [min(v), max(v)] for f, v in registers.items() if v},
        "sections": len(sections),
        "meanSectionSeconds": round(sum(s["end"] - s["start"] for s in sections) / len(sections), 1) if sections else None,
        "notesPerSecond": overview.get("notesPerSecond"),
    }


def reference_bridge(own: dict, reference: dict) -> dict:
    """Your piece next to a reference: the same measurements side by side, and the largest gaps as ideas to try."""
    mine, theirs = profile_of(own), profile_of(reference)
    rows, findings = [], []
    for family in sorted(set(mine["families"]) | set(theirs["families"])):
        rows.append({"family": family, "own": mine["families"].get(family, 0),
                     "reference": theirs["families"].get(family, 0),
                     "ownRegister": mine["registers"].get(family), "referenceRegister": theirs["registers"].get(family)})
        if theirs["families"].get(family) and not mine["families"].get(family):
            findings.append(_finding("missing-family", [family],
                                     f"La referencia usa capas de la familia «{family}» y tu pieza no.",
                                     "symbolic-inferred", {"reference": theirs["families"][family]}))
    if mine["tempo"] and theirs["tempo"] and abs(mine["tempo"] - theirs["tempo"]) > 8:
        findings.append(_finding("tempo-gap", [], f"Tu pieza va a {mine['tempo']:.0f} BPM y la referencia a "
                                 f"{theirs['tempo']:.0f}.", "audio-measured",
                                 {"own": mine["tempo"], "reference": theirs["tempo"]}))
    if mine["meanSectionSeconds"] and theirs["meanSectionSeconds"]:
        ratio = mine["meanSectionSeconds"] / theirs["meanSectionSeconds"]
        if ratio < 0.6 or ratio > 1.6:
            findings.append(_finding("form-pace", [], f"Tus secciones duran de media {mine['meanSectionSeconds']} s; "
                                     f"las de la referencia, {theirs['meanSectionSeconds']} s.", "symbolic-inferred",
                                     {"ratio": round(ratio, 2)}))
    return {"own": mine, "reference": theirs, "families": rows, "findings": findings,
            "limitations": ["La referencia se analiza desde audio: sus notas y funciones son estimaciones."]}
