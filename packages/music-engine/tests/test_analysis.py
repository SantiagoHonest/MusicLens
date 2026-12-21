"""Symbolic analysis against known answers. No models and no network."""

import numpy as np
import pytest
from musiclens_engine import activity, evaluate, fixtures, harmony, meter, midi_io, motifs, rhythm, roles
from musiclens_engine.compare import compare_regions, describe_region
from musiclens_engine.transcription import clean_transcription
from musiclens_engine.types import Beat, Chord, Note


def pitched_notes(piece):
    return [n for name, (_, notes) in piece["tracks"].items() if name != "drums" for n in notes]


def windows(beats):
    return list(zip(beats[:-1], beats[1:], strict=True))


# --- Harmony ----------------------------------------------------------------------------


def test_chords_and_inversions_from_exact_notes():
    piece = fixtures.piano_chords()
    chords = harmony.detect_chords(windows(piece["beats"]), None, None, pitched_notes(piece), [])
    assert evaluate.compare_chords(piece["chords"], chords, simplify=False) > 0.95
    first_inversion = next(c for c in chords if c.label == "C/E")
    assert (first_inversion.inversion, first_inversion.bass) == (1, "E")


def test_no_chord_when_nothing_sounds():
    chords = harmony.detect_chords([(0, 1), (1, 2)], np.zeros((12, 100)), np.full(100, -80.0), [], [])
    assert [c.label for c in chords] == ["N"]


def test_key_is_ambiguous_without_evidence():
    assert harmony.estimate_key(np.ones(12))["ambiguous"]
    assert harmony.estimate_key(np.zeros(12)) == {"label": None, "ambiguous": True, "candidates": []}


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Am7/G", ("A", "m7", "G")),
        ("F#m", ("F#", "m", None)),
        ("C", ("C", "", None)),
        ("H7", None),
        ("N", None),
    ],
)
def test_parse_chord(label, expected):
    assert harmony.parse_chord(label) == expected


def test_roman_numerals_relative_to_key():
    chords = [Chord(0, 1, label) for label in ("C", "Am", "F", "G", "N")]
    assert harmony.roman_numerals(chords, "C mayor") == ["I", "vi", "IV", "V", None]


def test_voice_motion_counts_common_tones():
    motion = harmony.voice_motion(
        Chord(0, 1, "C", evidence={"pitches": [60, 64, 67]}), Chord(1, 2, "Am", evidence={"pitches": [60, 64, 69]})
    )
    assert motion["common"] == [60, 64]
    assert motion["totalSemitones"] == 2


# --- Rhythm -----------------------------------------------------------------------------


def beat_objects(times, per_bar=4):
    return [Beat(float(t), i, i % per_bar == 0) for i, t in enumerate(times)]


def test_meter_is_inferred_not_assumed():
    regions = rhythm.infer_meter_regions(beat_objects(np.arange(30) * 0.5, per_bar=3))
    assert [(r["numerator"], r["denominator"]) for r in regions] == [(3, None)]


def test_accelerando_is_a_clear_but_unstable_pulse():
    times = np.array(fixtures.variable_tempo()["beats"])
    envelope = np.zeros(2000)
    envelope[(times * 22050 / 512).astype(int)] = 10
    assert rhythm.assess_pulse(times, [0.9] * len(times), envelope)["clear"]
    assert not rhythm.tempo_summary(times)["stable"]


def test_erratic_beats_are_reported_as_unclear():
    times = np.cumsum(np.random.default_rng(1).uniform(0.3, 1.6, 30))
    verdict = rhythm.assess_pulse(times, [0.9] * 30, np.ones(4000))
    assert not verdict["clear"]
    assert verdict["reason"]


def test_beat_corrections():
    beats = beat_objects(np.arange(16) * 0.5)
    moved = rhythm.set_downbeat(beats, 1.02, 3)
    assert [b.time for b in moved if b.downbeat][:3] == [0.0, 1.0, 2.5]
    assert len(rhythm.scale_tempo(beats, "halve")) == 8
    assert len(rhythm.scale_tempo(beats, "double")) == 31
    grid = rhythm.regular_grid(beats, 2.0, 4.0, 60, 4)
    assert [b.time for b in grid if 1.9 < b.time < 4.1] == [2.0, 3.0, 4.0]


def test_onset_grid_finds_offbeat_accents():
    beats = beat_objects(np.arange(17) * 0.5)
    onsets = [bar * 2 + 0.25 for bar in range(4)] + [bar * 2 + 1.0 for bar in range(4)]
    grid = rhythm.onset_grid(onsets, beats, 0, 8.01)
    assert grid["strength"][2] == 1
    assert grid["strength"][8] == 1
    assert 2 in grid["syncopation"]["steps"]


# --- Layers -----------------------------------------------------------------------------


def test_activity_has_hysteresis_and_ignores_residue():
    frames = int(20 * 22050 / 512)
    levels = np.full(frames, -70.0)
    levels[200:500] = -15
    levels[340:345] = -40  # a short dip is not an exit
    mix = np.full(frames, -12.0)
    result = activity.audio_activity(levels, mix)
    assert result["presence"] == "present"
    assert len(result["regions"]) == 1
    assert activity.audio_activity(np.full(frames, -55.0), mix)["presence"] == "residual"


def test_motif_survives_transposition():
    piece = fixtures.aba()
    found = motifs.find_motifs("piano", piece["tracks"]["piano"][1])
    shifts = {o["transposition"] for o in found[0]["occurrences"]}
    assert {0, 12} <= shifts
    assert any(o["differences"]["register"] for o in found[0]["occurrences"])


def test_roles_come_with_reasons_and_may_be_unknown():
    piece = fixtures.ensemble()
    best = {name: roles.estimate_roles(notes, 28, name == "drums")[0] for name, (_, notes) in piece["tracks"].items()}
    assert {name: role["role"] for name, role in best.items()} == {
        "bass": "base",
        "pad": "colchon",
        "pluck": "pulso",
        "drums": "ritmo",
    }
    assert all(role["reasons"] for role in best.values())
    assert roles.estimate_roles([Note(0, 1, 60)], 1) == []


def test_overtones_are_removed_but_strong_octaves_stay():
    raw = [
        {"start": 0, "end": 1, "pitch": 48, "confidence": 0.9},
        {"start": 0.01, "end": 1, "pitch": 60, "confidence": 0.4},
        {"start": 0, "end": 1, "pitch": 55, "confidence": 0.85},
        {"start": 0, "end": 1, "pitch": 67, "confidence": 0.8},
    ]
    assert [n.pitch for n in clean_transcription(raw)] == [48, 55, 67]


def test_compare_lists_what_enters_and_what_stays():
    tracks = [
        {"key": "pad", "label": "Pad", "regions": [{"start": 0, "end": 20}], "notes": []},
        {"key": "arp", "label": "Arp", "regions": [{"start": 10, "end": 20}], "notes": []},
    ]
    chords = [{"start": 0, "end": 10, "label": "C"}, {"start": 10, "end": 20, "label": "Am"}]
    a, b = (
        describe_region(s, s + 10, features=None, onsets=np.array([]), chords=chords, tracks=tracks, motifs=[])
        for s in (0, 10)
    )
    result = compare_regions(a, b)
    assert [i["ref"] for i in result["common"]] == ["pad"]
    assert [i["ref"] for i in result["added"]] == ["arp", "Am"]
    assert [i["ref"] for i in result["removed"]] == ["C"]


# --- Evaluation and MIDI ----------------------------------------------------------------


def test_note_metrics():
    reference = [Note(0, 1, 60), Note(1, 2, 62)]
    estimated = [Note(0.04, 1, 60), Note(0.04, 1, 60), Note(1.2, 2, 62)]
    result = evaluate.compare_notes(reference, estimated)
    assert (result["precision"], result["recall"]) == (0.333, 0.5)
    assert evaluate.compare_notes(reference, [])["f1"] == 0


@pytest.mark.parametrize("name", ["aba", "variable_tempo"])
def test_midi_round_trip_keeps_timing(tmp_path, name):
    folder = fixtures.write_fixture(name, tmp_path)
    piece, data = fixtures.FIXTURES[name](), midi_io.read_midi(folder / "reference.mid")
    original = pitched_notes(piece)
    restored = [n for t in data["tracks"] if not t["isDrum"] for n in t["notes"]]
    assert evaluate.compare_notes(original, restored, 0.002)["f1"] == 1
    assert np.allclose(data["beats"][:40], piece["beats"][:40], atol=0.002)


def test_invalid_midi_is_rejected(tmp_path):
    (tmp_path / "bad.mid").write_bytes(b"MThd nonsense")
    with pytest.raises(ValueError, match="MIDI"):
        midi_io.read_midi(tmp_path / "bad.mid")


# --- Metric syncopation -----------------------------------------------------------------


def test_metric_weights_rank_downbeat_half_bar_beats_and_offbeats():
    weights = meter.metric_weights(4, 4)
    assert weights[0] > weights[8] > weights[4] > weights[2] > weights[1]
    assert meter.metric_weights(3, 3)[0] > meter.metric_weights(3, 3)[3] > meter.metric_weights(3, 3)[1]


def test_straight_eighths_are_offbeat_but_not_syncopated():
    beats = beat_objects(np.arange(17) * 0.5)
    onsets = [i * 0.25 for i in range(32)]
    grid = rhythm.onset_grid(onsets, beats, 0, 8.01)
    assert grid["offbeatShare"] > 0.4
    assert grid["syncopation"]["perBar"] == 0 and grid["syncopation"]["steps"] == []


def test_offbeat_tied_over_the_beat_is_syncopated():
    beats = beat_objects(np.arange(17) * 0.5)
    # Per bar: beat 1, the "and" of 2, then silence on beat 3, attack on beat 4.
    onsets = [bar * 2 + offset for bar in range(4) for offset in (0.0, 0.75, 1.5)]
    grid = rhythm.onset_grid(onsets, beats, 0, 8.01)
    assert 6 in grid["syncopation"]["steps"]
    assert grid["syncopation"]["perBar"] >= 1


def test_attack_tied_over_the_bar_line_is_syncopated():
    weights = meter.metric_weights(4, 4)
    events = meter.find_syncopations([{0, 14}, {4}], weights)
    assert any(e["bar"] == 0 and e["step"] == 14 for e in events)


def test_triplets_choose_a_ternary_subdivision():
    beats = beat_objects(np.arange(17) * 0.5)
    onsets = [i * 0.5 / 3 for i in range(48)]
    grid = rhythm.onset_grid(onsets, beats, 0, 8.01)
    assert grid["subdivisions"] == 3
    assert grid["syncopation"]["perBar"] == 0


def test_accent_is_checked_only_with_velocities():
    weights = meter.metric_weights(4, 4)
    bars = [{0, 6, 12}] * 4
    assert meter.summarize(bars, weights)["accentChecked"] is False
    loud = {(b, s): (110.0 if s == 6 else 60.0) for b in range(4) for s in (0, 6, 12)}
    summary = meter.summarize(bars, weights, loud)
    assert summary["accentChecked"] and summary["accentedShare"] == 1.0
