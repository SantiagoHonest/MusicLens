"""Semantic layer on controlled cases with known truth (case E of the redesign: complex mixes).

Each case builds representations by hand, so the expected grouping is exact: what must be merged (two writings of
the same material) and what must stay apart (doubling, unison, leakage, a catch-all stem that only partly matches).
"""

import random

from musiclens_engine.semantic import elements as el
from musiclens_engine.semantic import events, ideas, regions
from musiclens_engine.semantic.evidence import note_match, onset_tolerance


def line(pitches, start=0.0, step=0.5, length=0.4, jitter=0.0, seed=1):
    rng = random.Random(seed)
    return [{"start": round(start + i * step + rng.uniform(-jitter, jitter), 3),
             "end": round(start + i * step + length, 3), "pitch": p} for i, p in enumerate(pitches)]


def rep(key, notes, origin="stem", scope="instrument", separator="demucs", label=None, drum=False, audio=None):
    regions_ = [{"start": min(n["start"] for n in notes), "end": max(n["end"] for n in notes)}] if notes else []
    return {"key": key, "label": label or key, "origin": origin, "scope": scope, "separator": separator,
            "hasAudio": origin != "mix-transcription" if audio is None else audio, "isDrum": drum,
            "regions": regions_, "notes": notes, "instrument": None, "functions": [], "family": "unclassified",
            "warnings": []}


MELODY = [60, 62, 64, 65, 67, 65, 64, 62] * 6
BASS = [36, 38, 41, 43] * 12


def anchors(result):
    return sorted(sorted(r["key"] for r in e["representations"]) for e in result["elements"])


def test_two_transcriptions_of_the_same_material_are_one_element():
    stem = rep("stem:piano", line(MELODY))
    mix = rep("mix:yourmt3:0", line(MELODY, jitter=0.02), origin="mix-transcription", separator=None)
    result = el.build_elements([stem, mix])
    assert anchors(result) == [["mix:yourmt3:0", "stem:piano"]]
    element = result["elements"][0]
    assert element["audioKey"] == "stem:piano" and element["audioKind"] == "stem"


def test_unison_doubling_by_two_real_sources_stays_apart():
    a = rep("native:violin", line(MELODY), origin="native", separator=None)
    b = rep("native:flute", line(MELODY), origin="native", separator=None)
    result = el.build_elements([a, b])
    assert len(result["elements"]) == 2
    assert result["relations"][0]["type"] == "unison-doubling"


def test_octave_doubling_is_a_relation_not_an_identity():
    a = rep("stem:piano", line(MELODY), separator="demucs-6s")
    b = rep("stem:bass", line([p - 24 for p in MELODY]))
    result = el.build_elements([a, b])
    assert len(result["elements"]) == 2
    assert result["relations"][0]["type"] == "octave-doubling"


def test_leakage_between_stems_is_only_suggested():
    piano = rep("stem:piano", line(MELODY + BASS[:16]), separator="demucs-6s")
    guitar = rep("stem:guitar", line(MELODY[:30]), separator="demucs-6s")
    result = el.build_elements([piano, guitar])
    assert len(result["elements"]) == 2
    assert result["relations"][0]["type"] == "possible-leakage"
    assert result["suggestions"] and result["suggestions"][0]["type"] == "group"
    guitar_element = next(e for e in result["elements"] if e["anchor"] == "stem:guitar")
    assert guitar_element["certainty"] == "hypothesis"


def test_catch_all_stem_is_not_merged_when_only_part_matches():
    piano = rep("stem:piano", line(MELODY), separator="demucs-6s")
    pad = line([48, 52, 55, 59] * 20, step=0.3, seed=4)
    other = rep("stem:other", line(MELODY) + pad, scope="mixed", label="Otros")
    result = el.build_elements([piano, other])
    assert len(result["elements"]) == 2
    assert result["relations"][0]["type"] == "contained-in-mixed"


def test_catch_all_that_is_the_instrument_joins_it_but_never_bridges_two_instruments():
    piano = rep("stem:piano", line(MELODY), separator="demucs-6s")
    bass = rep("stem:bass", line(BASS))
    mix = rep("mix:basic-pitch", line(MELODY), origin="mix-transcription", scope="mixed", separator=None)
    result = el.build_elements([piano, bass, mix])
    assert anchors(result) == [["mix:basic-pitch", "stem:piano"], ["stem:bass"]]


def test_forced_group_and_split_override_the_proposal():
    stem = rep("stem:piano", line(MELODY))
    mix = rep("mix:yourmt3:0", line(MELODY), origin="mix-transcription", separator=None)
    guitar = rep("stem:guitar", line(BASS), separator="demucs-6s")
    split = el.build_elements([stem, mix, guitar], splits={"mix:yourmt3:0"})
    assert len(split["elements"]) == 3
    forced = el.build_elements([stem, mix, guitar], forced_groups=[["stem:piano", "stem:guitar"]])
    assert anchors(forced) == [["mix:yourmt3:0", "stem:guitar", "stem:piano"]]


def test_drums_never_group_with_pitched_material():
    drums = rep("stem:drums", line([36, 38] * 20), drum=True)
    bass = rep("stem:bass", line([36, 38] * 20))
    assert len(el.build_elements([drums, bass])["elements"]) == 2


def test_adaptive_tolerance_absorbs_a_systematic_model_offset():
    a = line(MELODY)
    b = [{**n, "start": n["start"] + 0.045, "end": n["end"] + 0.045} for n in a]
    assert onset_tolerance(a, b) >= 0.05
    assert note_match(a, b)["exactA"] == 1.0
    assert note_match(a, b, tolerance=0.03)["exactA"] == 0.0


def test_neutral_names_and_instrument_agreement():
    stem = rep("stem:piano", line(MELODY), label="Piano (experimental)", separator="demucs-6s")
    mix = rep("mix:yourmt3:0", line(MELODY), origin="mix-transcription", separator=None,
              label="Acoustic Grand Piano (candidato)")
    mix["instrument"] = "Acoustic Grand Piano"
    element = el.build_elements([stem, mix])["elements"][0]
    assert element["name"] == "Figura de registro medio"
    assert element["instrumentCandidates"][0] == {"name": "piano", "models": ["demucs-6s", "mix-transcription"],
                                                  "agreement": 2}


def test_appearances_merge_flicker_and_keep_brief_accents():
    found = el.appearances([{"start": 0, "end": 3}, {"start": 3.5, "end": 6}, {"start": 20, "end": 20.4}])
    assert found == [{"start": 0, "end": 6, "punctual": False}, {"start": 20, "end": 20.4, "punctual": True}]


def test_events_come_from_appearances_and_keep_accents():
    element = {"anchor": "a", "name": "Elemento grave", "visibility": "main",
               "appearances": [{"start": 10, "end": 30, "punctual": False}, {"start": 31, "end": 40, "punctual": False},
                               {"start": 60, "end": 61.5, "punctual": False}, {"start": 70, "end": 70.4, "punctual": True}]}
    found = events.element_events(element, 100)
    assert [(e["type"], e["time"]) for e in found] == [
        ("entry", 10), ("exit", 40), ("return", 60), ("exit", 61.5), ("accent", 70)]


def test_regions_group_variants_and_respect_layer_changes():
    sections = [{"id": f"s{i}", "label": label, "start": a, "end": b} for i, (label, a, b) in enumerate(
        [("A", 0, 10), ("B", 10, 40), ("B'", 40, 70), ("B''", 70, 100), ("C", 100, 110), ("B'''", 110, 140),
         ("D", 140, 150)])]
    bass = {"anchor": "bass", "visibility": "main", "appearances": [{"start": 70, "end": 100}]}
    found = regions.build_regions(sections, [bass], 150)
    assert [(r["letter"], r["start"], r["end"]) for r in found] == [
        ("A", 0, 10), ("B", 10, 70), ("B", 70, 100), ("C", 100, 110), ("B", 110, 140), ("D", 140, 150)]
    assert [r["name"] for r in found] == ["Apertura", None, None, "Contraste", "Regreso", "Cierre"]


def test_meter_states_are_distinguished():
    assert regions.meter_state({"pulse": {"score": None, "steadyShare": None}}, [], 100)["state"] == "none"
    # Same shape as rhythm.infer_meter_regions: contiguous regions with start and numerator only.
    assert regions.meter_state({}, [{"start": 2, "numerator": 4, "bars": 40}], 100)["state"] == "stable"
    assert regions.meter_state({}, [{"start": 0, "numerator": 4}, {"start": 50, "numerator": 3}], 100)["state"] == "variable"
    assert regions.meter_state({}, [{"start": 60, "numerator": 4}], 100)["state"] == "variable"
    assert regions.meter_state({"pulse": {"score": 0.9}}, [], 100)["state"] == "uncertain"
    assert regions.meter_state({"pulse": {"score": 0.1}}, [], 100)["state"] == "none"


def test_ideas_merge_detections_but_keep_real_repetitions():
    occurrences = [{"start": t, "end": t + 1.5, "transposition": 0, "similarity": 1.0, "differences": {}}
                   for t in (10, 30, 50)]
    motifs = [
        {"id": "stem:piano#m1", "trackKey": "stem:piano", "intervals": [2, 2, -4], "rhythm": [1, 1, 1],
         "pitches": [60, 62, 64, 60], "occurrences": occurrences},
        {"id": "mix:yourmt3:0#m1", "trackKey": "mix:yourmt3:0", "intervals": [2, 2, -4], "rhythm": [1, 1, 1],
         "pitches": [60, 62, 64, 60], "occurrences": [{**o, "start": o["start"] + 0.03} for o in occurrences]},
    ]
    found = ideas.build_ideas(motifs, {"stem:piano": "piano", "mix:yourmt3:0": "piano"})
    assert len(found) == 1
    assert len(found[0]["appearances"]) == 3
    assert found[0]["appearances"][0]["detectedBy"] == ["mix:yourmt3:0", "stem:piano"]
    assert [a["kind"] for a in found[0]["appearances"]] == ["reference", "repetition", "repetition"]


def test_partial_agreement_with_the_same_instrument_is_grouped_provisionally():
    stem = rep("stem:piano", line(MELODY[:30]) + line(BASS[:40], start=40), label="Piano (experimental)",
               separator="demucs-6s")
    mix = rep("mix:yourmt3:0", line(MELODY[:30]) + line([70, 72] * 15, start=40, step=0.7), origin="mix-transcription",
              separator=None, label="Acoustic Grand Piano (candidato)")
    element = el.build_elements([stem, mix])["elements"]
    assert len(element) == 1 and element[0]["provisional"] is True
    other = rep("mix:yourmt3:48", mix["notes"], origin="mix-transcription", separator=None, label="Strings (candidato)")
    assert len(el.build_elements([stem, other])["elements"]) == 2


# --- Region comparison ----------------------------------------------------------------------------

from musiclens_engine.semantic import compare  # noqa: E402


def _notes(start: float, end: float, pitch: int, step: float = 0.5) -> list[dict]:
    count = int((end - start) / step)
    return [{"start": start + i * step, "end": start + i * step + step * 0.8, "pitch": pitch + (i % 3)} for i in range(count)]


def test_compare_statuses_and_measured_change():
    a, b = {"start": 10, "end": 20}, {"start": 30, "end": 40}
    elements = [
        {"id": "stays", "notesKey": "s", "appearances": [{"start": 0, "end": 50}]},
        {"id": "moves", "notesKey": "m", "appearances": [{"start": 0, "end": 50}]},
        {"id": "new", "notesKey": "n", "appearances": [{"start": 30, "end": 40}]},
        {"id": "back", "notesKey": "b", "appearances": [{"start": 0, "end": 5}, {"start": 30, "end": 40}]},
        {"id": "gone", "notesKey": "g", "appearances": [{"start": 10, "end": 20}]},
        {"id": "drums", "notesKey": None, "appearances": [{"start": 0, "end": 50}]},
    ]
    notes = {"s": _notes(0, 50, 60), "m": _notes(0, 25, 48) + _notes(25, 50, 67, step=0.2), "n": _notes(30, 40, 70),
             "b": _notes(0, 5, 50) + _notes(30, 40, 50), "g": _notes(10, 20, 55)}
    rows = {r["element"]: r for r in compare.compare_regions(elements, notes, a, b)}
    assert rows["stays"]["status"] == "stays" and rows["stays"]["changes"] == []
    assert rows["moves"]["status"] == "transforms"
    assert {c["descriptor"] for c in rows["moves"]["changes"]} >= {"density", "register"}
    assert rows["new"]["status"] == "appears"
    assert rows["back"]["status"] == "returns"
    assert rows["gone"]["status"] == "disappears"
    # Without notes the content cannot be compared: it is undetermined, not "stays".
    assert rows["drums"]["status"] == "undetermined"


def test_texture_gaps_are_minor_and_absence_scales_with_duration():
    from musiclens_engine.semantic import events as ev
    assert ev.absence_for(100) == 8.0 and ev.absence_for(600) == 18.0
    # Comes and goes every 20 s for ten minutes: a texture, so its exits and returns are minor.
    appearances = [{"start": i * 40.0, "end": i * 40.0 + 20, "punctual": False} for i in range(15)]
    found = ev.element_events({"name": "X", "anchor": "x", "appearances": appearances}, 600)
    assert found[0]["type"] == "entry" and found[0]["significance"] == "major"
    inner = [e for e in found if e["type"] in ("exit", "return") and e["time"] < 580]  # the final exit is real
    assert inner and all(e["significance"] == "minor" for e in inner)
    # One long absence in a sparse element stays major.
    sparse = [{"start": 0, "end": 100, "punctual": False}, {"start": 200, "end": 300, "punctual": False}]
    kinds = {(e["type"], e["significance"]) for e in ev.element_events({"name": "Y", "anchor": "y", "appearances": sparse}, 600)}
    assert ("return", "major") in kinds and ("exit", "major") in kinds


def test_vertical_coexistence_register_and_figure():
    from musiclens_engine.semantic import vertical
    melody = [{"start": i * 0.5, "end": i * 0.5 + 0.4, "pitch": 76 + (i % 4)} for i in range(40)]
    bass = [{"start": i * 1.0, "end": i * 1.0 + 0.9, "pitch": 40 + (i % 3)} for i in range(20)]
    chords = [{"start": t, "end": t + 1.8, "pitch": p} for t in range(0, 20, 2) for p in (60, 64, 67)]
    answer = [{"start": 10 + i * 0.5, "end": 10 + i * 0.5 + 0.4, "pitch": 62} for i in range(20)]
    elements = [
        {"id": "m", "notesKey": "m", "visibility": "main", "appearances": [{"start": 0, "end": 20}]},
        {"id": "b", "notesKey": "b", "visibility": "main", "appearances": [{"start": 0, "end": 20}]},
        {"id": "c", "notesKey": "c", "visibility": "main", "appearances": [{"start": 0, "end": 10}]},
        {"id": "a", "notesKey": "a", "visibility": "main", "appearances": [{"start": 10, "end": 20}]},
    ]
    result = vertical.analyze_vertical(elements, {"m": melody, "b": bass, "c": chords, "a": answer}, 0, 20)
    pairs = {tuple(sorted(p["elements"])): p for p in result["pairs"]}
    assert pairs[("b", "m")]["together"] == 1.0 and pairs[("b", "m")]["register"]["kind"] == "separate"
    assert pairs[("a", "c")]["together"] == 0.0 and "releva" in pairs[("a", "c")]["sentence"]
    assert result["figure"]["element"] == "m" and result["figure"]["kind"] == "interpretation"
    rows = {r["element"]: r for r in result["elements"]}
    assert rows["c"]["polyphony"] == 3.0 and rows["c"]["activeShare"] == 0.5


def test_sound_comparison_thresholds_and_wording():
    from musiclens_engine.semantic import sound
    base = {"measurements": {"centroidHz": 1100, "rmsDb": -20.0, "sideToMidDb": -12.0, "flatness": 0.1},
            "bands": [{"hz": 100, "db": -30.0}, {"hz": 2000, "db": -40.0}]}
    same = {"measurements": {"centroidHz": 1040, "rmsDb": -21.0, "sideToMidDb": -11.0, "flatness": 0.11},
            "bands": [{"hz": 100, "db": -31.0}, {"hz": 2000, "db": -41.0}]}
    assert sound.compare_sound(base, same) == []
    assert "no descarta" in sound.verdict([])  # no measured change is not "no transformation"
    quiet = {"measurements": {**base["measurements"], "rmsDb": -86.8}, "bands": base["bands"]}
    assert sound.silent_side(quiet, base).startswith("En A") and sound.verdict([], "x").startswith("Indeterminado")
    brighter = {"measurements": {**base["measurements"], "centroidHz": 1600}, "bands": [{"hz": 100, "db": -30.0},
                                                                                        {"hz": 2000, "db": -33.0}]}
    kinds = {c["descriptor"] for c in sound.compare_sound(base, brighter)}
    assert kinds == {"centroid", "band:2000"}


def test_language_views_blocks_and_real_idea_notes():
    from musiclens_engine.semantic import language
    # Many short Ds, few long Gs that end phrases: frequent is not the same as important.
    notes = [{"start": i * 0.25, "end": i * 0.25 + 0.1, "pitch": 62} for i in range(12)]
    notes += [{"start": 3.5 + i * 2, "end": 3.5 + i * 2 + 1.0, "pitch": 67} for i in range(3)]
    views = language.pitch_class_views(notes)
    assert views["count"][2] > views["count"][7]
    assert views["duration"][7] > views["duration"][2]
    assert views["phraseEnd"][7] > views["phraseEnd"][2] and views["accentBasis"] == "length"
    chords = [{"label": "C", "start": 0, "end": 2}, {"label": "C", "start": 2, "end": 4}, {"label": "N", "start": 4, "end": 6},
              {"label": "C", "start": 6, "end": 8}, {"label": "G", "start": 10, "end": 12}]
    blocks = language.harmony_blocks(chords)
    assert [b["label"] for b in blocks] == ["C", "N", "C", "N", "G"]  # never merged across an unknown stretch
    assert blocks[0]["chords"] == 2 and blocks[3]["unknown"]
    idea = {"intervals": [2, 2], "appearances": [{"element": "e", "start": 0, "end": 1.5, "detectedBy": ["k"]}]}
    line = [{"start": 0, "end": 0.4, "pitch": 60}, {"start": 0, "end": 0.4, "pitch": 48},
            {"start": 0.5, "end": 0.9, "pitch": 62}, {"start": 1.0, "end": 1.4, "pitch": 65}]
    found = language.ideas_with_notes([idea], {"k": line})[0]["appearances"][0]
    assert [n["pitch"] for n in found["notes"]] == [60, 62, 65] and found["keepsShape"] is False


def test_rare_pitch_is_distinct_from_absence():
    from musiclens_engine.semantic import language

    views = language.pitch_class_views([{"pitch": 60, "start": 0, "end": 100},
                                       {"pitch": 61, "start": 101, "end": 101.02}])
    assert 0 < views["duration"][1] < 0.0005
    assert views["duration"][2] == 0


def test_uncertain_meter_text_never_quotes_a_missing_reason():
    clear = regions.meter_state({"pulse": {"score": 0.9, "reason": None}}, [], 100)["text"]
    assert "None" not in clear and "métrica" in clear
    unsteady = regions.meter_state({"pulse": {"score": 0.9, "reason": "La distancia entre pulsos varía demasiado."}}, [], 100)
    assert "la distancia entre pulsos varía demasiado." in unsteady["text"]
