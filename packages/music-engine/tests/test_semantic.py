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
