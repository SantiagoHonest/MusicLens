"""Validation cases B and D of the redesign and the edge cases, on synthetic material with known truth.

Case B: a polyphonic piano (melody, accompaniment and bass played by one instrument).
Case D: an evolving electronic piece (ostinato, gradual entries, withdrawal and return, climax, timbre change).
Edge cases: no stems, no motifs, silent sources, no clear key, contradictory instrument names.
These are synthetic fixtures, not recordings: they check the rules, not the models.
"""

from musiclens_engine.semantic import compare, events, ideas, language, sound
from musiclens_engine.semantic import elements as el
from musiclens_engine.studio.voices import separate_voices


def line(pitches, start=0.0, step=0.5, length=0.4):
    return [{"start": start + i * step, "end": start + i * step + length, "pitch": p} for i, p in enumerate(pitches)]


def rep(key, notes, origin="stem", separator="demucs", label=None):
    regions = [{"start": min(n["start"] for n in notes), "end": max(n["end"] for n in notes)}] if notes else []
    return {"key": key, "label": label or key, "origin": origin, "scope": "instrument", "separator": separator,
            "hasAudio": origin != "mix-transcription", "isDrum": False, "regions": regions, "notes": notes,
            "instrument": None, "functions": [], "family": "unclassified", "warnings": []}


def span_notes(start, end, pitches, step=0.5, length=0.4):
    """A repeated figure filling [start, end)."""
    count = int((end - start) / step)
    return [{"start": round(start + i * step, 3), "end": round(start + i * step + length, 3),
             "pitch": pitches[i % len(pitches)]} for i in range(count)]


# --- Case B: one instrument, three voices -------------------------------------------------------------------------

def piano_texture():
    melody = span_notes(0, 32, [76, 77, 79, 77, 76, 74], step=0.5)
    chords = [{"start": t, "end": t + 0.9, "pitch": p} for t in range(0, 32) for p in (60, 64)]
    bass = span_notes(0, 32, [41, 43, 45, 43], step=1.0, length=0.9)
    return sorted(melody + chords + bass, key=lambda n: (n["start"], -n["pitch"]))


def test_case_b_one_instrument_is_one_element_with_several_voices():
    notes = piano_texture()
    stem = rep("stem:piano", notes, separator="demucs-6s")
    transcription = rep("mix:basic-pitch", [{**n, "start": n["start"] + 0.02} for n in notes],
                        origin="mix-transcription", separator=None)
    result = el.build_elements([stem, transcription])
    # Instrument ≠ voice: the piano and its transcription are one element, not three.
    assert len(result["elements"]) == 1
    element = result["elements"][0]
    assert element["audioKey"] == "stem:piano"
    assert any(c["name"] == "piano" for c in element["instrumentCandidates"])
    # The voices live inside the element and are read from its notes.
    voices = separate_voices("stem:piano", notes)
    assert len(voices) >= 3
    highest, lowest = voices[0], voices[-1]
    assert highest["register"]["low"] >= 72 and lowest["register"]["high"] <= 48


# --- Case D: an evolving electronic piece -------------------------------------------------------------------------

DURATION = 240.0


def electronic_piece():
    ostinato = span_notes(0, 240, [48, 55, 60, 55], step=0.25, length=0.2)
    pad = span_notes(60, 240, [64, 67, 71], step=2.0, length=1.9)
    lead = span_notes(120, 180, [72, 74, 76, 79], step=0.5) + span_notes(210, 236, [72, 74, 76, 79], step=0.5)
    reps = [rep("native:ostinato", ostinato, origin="native", separator=None, label="Ostinato"),
            rep("native:pad", pad, origin="native", separator=None, label="Pad"),
            rep("native:lead", lead, origin="native", separator=None, label="Lead")]
    # Native regions are the real activity: the lead is absent between 180 and 210.
    reps[2]["regions"] = [{"start": 120, "end": 180}, {"start": 210, "end": 236}]
    return reps


def test_case_d_entries_withdrawal_and_return_are_events():
    result = el.build_elements(electronic_piece())
    by_name = {e["name"]: e for e in result["elements"]}
    assert set(by_name) == {"Ostinato", "Pad", "Lead"}  # native names are kept, nothing is inferred
    assert all(e["certainty"] == "native" for e in result["elements"])

    ostinato = events.element_events(by_name["Ostinato"], DURATION)
    assert [e["type"] for e in ostinato] == ["entry"]  # constant until the end: no invented changes
    pad = events.element_events(by_name["Pad"], DURATION)
    assert pad[0]["type"] == "entry" and pad[0]["time"] == 60  # gradual entry of layers
    lead = {(e["type"], round(e["time"])): e["significance"] for e in events.element_events(by_name["Lead"], DURATION)}
    assert lead[("exit", 180)] == "major" and lead[("return", 210)] == "major"


def test_case_d_region_comparison_follows_the_arrangement():
    result = el.build_elements(electronic_piece())
    for element in result["elements"]:
        element["id"] = element["anchor"]
    notes = {r["key"]: r["notes"] for r in electronic_piece()}
    rows = {r["element"]: r for r in compare.compare_regions(
        result["elements"], notes, {"start": 120, "end": 180}, {"start": 182, "end": 208})}
    names = {e["anchor"]: e["name"] for e in result["elements"]}
    status = {names[key]: row["status"] for key, row in rows.items()}
    assert status == {"Ostinato": "stays", "Pad": "stays", "Lead": "disappears"}
    climax_vs_close = {names[r["element"]]: r["status"] for r in compare.compare_regions(
        result["elements"], notes, {"start": 0, "end": 50}, {"start": 210, "end": 236})}
    assert climax_vs_close["Pad"] == "appears" and climax_vs_close["Lead"] == "appears"


def test_case_d_timbre_and_automation_are_measured_not_assumed():
    dark = {"measurements": {"centroidHz": 900, "rmsDb": -24.0, "sideToMidDb": -14.0, "flatness": 0.08},
            "bands": [{"hz": 100, "db": -30.0}, {"hz": 4000, "db": -48.0}]}
    # The filter opens and the level rises: an automated sweep.
    open_ = {"measurements": {"centroidHz": 1500, "rmsDb": -19.0, "sideToMidDb": -14.0, "flatness": 0.08},
             "bands": [{"hz": 100, "db": -30.0}, {"hz": 4000, "db": -38.0}]}
    kinds = {c["descriptor"] for c in sound.compare_sound(dark, open_)}
    assert {"centroid", "level", "band:4000"} <= kinds
    assert "no descarta" not in sound.verdict(sound.compare_sound(dark, open_))


# --- Edge cases ---------------------------------------------------------------------------------------------------

def test_without_stems_mix_transcriptions_stay_hypotheses_without_audio():
    sparse = rep("mix:yourmt3:0", line([60, 62, 64, 65] * 5), origin="mix-transcription", separator=None)
    result = el.build_elements([sparse])
    element = result["elements"][0]
    assert element["certainty"] == "hypothesis"
    assert element["audioKey"] is None  # nothing to isolate: listening says so instead of faking it


def test_without_motifs_there_are_no_ideas():
    assert ideas.build_ideas([], {}) == []
    once = {"id": "m1", "trackKey": "k", "intervals": [2, 2], "rhythm": [1, 1], "pitches": [60, 62, 64],
            "occurrences": [{"start": 0.0, "end": 1.5}]}
    assert ideas.build_ideas([once], {"k": "el"}) == []  # a single appearance is not a recurring idea


def test_silent_window_is_undetermined_not_unchanged():
    base = {"measurements": {"centroidHz": 1000, "rmsDb": -20.0, "sideToMidDb": -12.0, "flatness": 0.1}, "bands": []}
    silent = {"measurements": {**base["measurements"], "rmsDb": -90.0}, "bands": []}
    side = sound.silent_side(base, silent)
    assert side and side.startswith("En B")
    assert sound.verdict(sound.compare_sound(base, silent), side).startswith("Indeterminado")


def test_atonal_material_gives_a_weak_key_and_flat_views():
    chromatic = [{"start": i * 0.5, "end": i * 0.5 + 0.4, "pitch": 60 + i % 12} for i in range(96)]
    views = language.pitch_class_views(chromatic)
    assert max(views["count"]) - min(views["count"]) < 1e-6  # no pitch class stands out
    tonal = span_notes(0, 48, [60, 64, 67, 72, 67, 64], step=0.5)
    weak = language.region_keys([{"id": "r", "start": 0, "end": 48}], chromatic)[0]
    strong = language.region_keys([{"id": "r", "start": 0, "end": 48}], tonal)[0]
    assert weak["ambiguous"] and not strong["ambiguous"]


def test_contradictory_instrument_names_are_shown_as_candidates_not_decided():
    notes = line([60, 62, 64, 65, 67, 65, 64, 62] * 6)
    piano = rep("stem:piano", notes, separator="demucs-6s")
    guitar = rep("stem:guitar-other-model", [{**n, "start": n["start"] + 0.01} for n in notes], separator="htdemucs")
    guitar["label"] = "Guitarra"
    result = el.build_elements([piano, guitar])
    names = {c["name"] for e in result["elements"] for c in e["instrumentCandidates"]}
    assert {"piano", "guitarra"} <= names
    # The element name stays neutral: two models disagree on the instrument.
    assert all(e["nameSource"] == "neutral" for e in result["elements"])


def test_tracks_without_measured_activity_take_their_appearances_from_notes():
    notes = span_notes(0, 10, [60, 62]) + span_notes(30, 40, [60, 62])
    midi = rep("midi:0", notes, origin="midi", separator=None, label="Piano")
    midi["regions"] = []
    element = el.build_elements([midi])["elements"][0]
    assert [(a["start"], a["end"]) for a in element["appearances"]] == [(0.0, 9.9), (30.0, 39.9)]
