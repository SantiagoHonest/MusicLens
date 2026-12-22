"""Studio analyzers against musical material with a known answer (ground truth built in the test)."""

import numpy as np
from musiclens_engine.functions import estimate_functions
from musiclens_engine.studio import (
    energy,
    harmony_lab,
    layers,
    motifs_lab,
    negative_space,
    register,
    rhythm_lab,
    spectrum,
    transitions,
    voices,
)


def line(pitches, start=0.0, step=0.5, length=0.45):
    return [{"start": start + i * step, "end": start + i * step + length, "pitch": p} for i, p in enumerate(pitches)]


def beats(count=32, beat=0.5, per_bar=4):
    return [{"time": i * beat, "index": i, "downbeat": i % per_bar == 0, "confidence": 1.0} for i in range(count)]


# --- Voices -------------------------------------------------------------------------------


def test_contrary_motion_between_two_voices():
    upper = {"id": "a:v0", "notes": line([72, 74, 76, 77, 79])}
    lower = {"id": "b:v0", "notes": line([60, 58, 56, 55, 53])}
    relation = voices.relationship(upper, lower)
    assert relation["motion"]["contrary"]["share"] == 1.0
    assert relation["rhythmicIndependence"] == 0.0
    assert not relation["crossings"]


def test_parallel_octaves_are_flagged():
    relation = voices.relationship({"id": "a", "notes": line([72, 74, 76])}, {"id": "b", "notes": line([60, 62, 64])})
    assert relation["motion"]["parallel"]["count"] == 2
    assert relation["perfectParallels"]


def test_crossing_and_alternation():
    a = {"id": "a", "notes": line([60, 62, 70, 72])}
    b = {"id": "b", "notes": line([66, 66, 64, 64])}
    assert voices.relationship(a, b)["crossings"]
    call = {"id": "c", "notes": line([70, 72], start=0, step=2, length=0.9)}
    answer = {"id": "d", "notes": line([60, 62], start=1, step=2, length=0.9)}
    assert voices.relationship(call, answer)["alternationShare"] > 0.4


def test_chords_are_split_into_ordered_voices():
    notes = []
    for i, chord in enumerate([(48, 64, 67, 72), (50, 65, 69, 74), (47, 62, 67, 71)]):
        notes += [{"start": i * 1.0, "end": i * 1.0 + 0.9, "pitch": p} for p in chord]
    found = voices.separate_voices("piano", notes)
    assert len(found) == 4
    assert [n["pitch"] for n in found[0]["notes"]] == [72, 74, 71]
    assert [n["pitch"] for n in found[-1]["notes"]] == [48, 50, 47]


# --- Functions and layers -------------------------------------------------------------------


def test_repeated_motif_becomes_an_ostinato_and_second_melody_a_countermelody():
    tracks = [
        {"key": "arp", "label": "Arpegio", "roles": [{"role": "pulso", "score": 0.9, "reasons": ["x"]}],
         "activity": {"regions": [{"start": 0, "end": 60}]}},
        {"key": "lead", "label": "Lead", "roles": [{"role": "melodia", "score": 0.9, "reasons": ["x"]}],
         "activity": {"regions": [{"start": 0, "end": 50}]}},
        {"key": "answer", "label": "Respuesta", "roles": [{"role": "melodia", "score": 0.7, "reasons": ["x"]}],
         "activity": {"regions": [{"start": 20, "end": 40}]}},
    ]
    motifs = [{"trackKey": "arp", "occurrences": [{"start": i * 4, "end": i * 4 + 3} for i in range(12)]}]
    result = estimate_functions(tracks, motifs, [], 60)
    assert result["arp"][0]["function"] == "ostinato"
    assert result["lead"][0]["function"] == "lead"
    assert result["answer"][0]["function"] == "countermelody"


def test_a_repeated_bass_stays_a_bass_with_ostinato_second():
    tracks = [{"key": "bass", "label": "Bajo", "roles": [{"role": "base", "score": 0.9, "reasons": ["x"]}],
               "activity": {"regions": [{"start": 0, "end": 60}]}}]
    motifs = [{"trackKey": "bass", "occurrences": [{"start": i * 4, "end": i * 4 + 3} for i in range(12)]}]
    result = estimate_functions(tracks, motifs, [], 60)
    assert [e["function"] for e in result["bass"][:2]] == ["bass", "ostinato"]


def test_layers_that_take_turns_are_complementary():
    windows = [(i * 2.0, i * 2.0 + 2) for i in range(8)]
    a = {"key": "a", "label": "A", "regions": [{"start": 0, "end": 8}], "notes": []}
    b = {"key": "b", "label": "B", "regions": [{"start": 8, "end": 16}], "notes": []}
    result = layers.analyze_layers([a, b], windows)
    pair = result["pairs"][0]
    assert pair["overlap"] == 0 and pair["alternation"] == 1.0
    assert result["density"] == [1] * 8
    assert any(f["title"] == "Capas que se turnan" for f in result["findings"])


# --- Harmony --------------------------------------------------------------------------------


def chord(i, label, start, end):
    return {"id": f"chord-{i}", "label": label, "start": start, "end": end, "score": 0.9, "alternatives": []}


def test_pedal_point_and_common_tones():
    chords = [chord(0, "C", 0, 2), chord(1, "F/C", 2, 4), chord(2, "G/C", 4, 6), chord(3, "C", 6, 8)]
    bass = [{"start": 0, "end": 8, "pitch": 36}]
    pedals = harmony_lab.pedal_points(chords, bass)
    assert pedals and pedals[0]["pitchClass"] == "C"
    common = harmony_lab.common_tones(chords)
    assert common[0]["common"] == ["C"]


def test_dorian_material_is_not_read_as_major():
    notes = line([62, 64, 65, 67, 69, 71, 72, 74, 62, 62, 62, 69], step=0.5)
    scales = harmony_lab.candidate_scales(harmony_lab.pitch_class_histogram(notes))
    assert scales[0]["label"] == "D dórico"


# --- Rhythm, motifs, energy, space ------------------------------------------------------------


def test_offbeat_pattern_and_microtiming():
    grid = beats(16)
    late = [{"time": b["time"] + 0.25 + 0.02} for b in grid[:-4]]
    reading = rhythm_lab.analyze_rhythm([{"key": "hat", "label": "Hat", "onsets": late}], grid, 0, 8)
    pattern = reading["layers"][0]["pattern"]
    assert pattern["strength"][2] == 1.0 and pattern["strength"][0] == 0
    assert 15 <= pattern["microtimingMs"][2] <= 25
    assert pattern["patternRepetition"] == 1.0


def test_three_against_two_is_a_polyrhythm_candidate():
    onsets = [i / 3 for i in range(30)]  # period 0.333 s against a 0.5 s beat
    assert rhythm_lab.polyrhythm_candidate(onsets, 0.5)["ratio"] == "3:2"


def test_motif_transformations_are_named():
    occurrence = {"transposition": 5, "differences": {"pitch": False, "rhythm": True, "register": False,
                                                      "speedRatio": 1.5}}
    assert motifs_lab.classify(occurrence) == ["transposed", "rhythmVariation", "contraction"]


def test_roughness_grows_with_clusters():
    assert energy.roughness([60, 61, 62]) > energy.roughness([60, 64, 67]) > 0


def test_novelty_peaks_at_the_change():
    vectors = np.array([[1, 0]] * 6 + [[0, 1]] * 6, dtype=float)
    assert int(np.argmax(energy.novelty(vectors))) == 6


def test_layer_gaps_and_density_valleys():
    gaps = negative_space.layer_gaps([{"start": 0, "end": 10}, {"start": 14, "end": 20}], 20)
    assert gaps == [{"start": 10, "end": 14}]
    valleys = negative_space.density_valleys([(i, i + 1) for i in range(5)], [4, 4, 1, 4, 4])
    assert valleys and valleys[0]["layers"] == 1


def test_transition_reports_entries_and_silence():
    tracks = [
        {"key": "pad", "label": "Pad", "regions": [{"start": 0, "end": 20}]},
        {"key": "drums", "label": "Batería", "regions": [{"start": 10, "end": 20}]},
    ]
    described = transitions.describe_transition(
        10, tracks=tracks, features=None, onsets=np.array([]), chords=[], silences=[{"start": 9.5, "end": 10}],
        duration=20,
    )
    assert described["entering"] == ["drums"]
    assert described["silence"]


def test_sonority_of_a_pure_tone(tmp_path):
    import soundfile

    rate = 44100
    t = np.arange(rate * 2) / rate
    tone = 0.3 * np.sin(2 * np.pi * 440 * t)
    path = tmp_path / "tone.wav"
    soundfile.write(path, np.stack([tone, tone], axis=1), rate)
    stereo, _ = spectrum.read_region(path, 0, 2)
    reading = spectrum.describe_sonority(stereo, rate)
    assert 380 < reading["measurements"]["centroidHz"] < 520
    assert reading["measurements"]["stereoCorrelation"] == 1.0
    bands = spectrum.band_energy_over_time(path)
    loudest = int(np.argmax(bands["db"].mean(axis=0)))
    assert spectrum.BAND_CENTERS[loudest] == 500


def test_sound_evolution_covers_the_whole_region_with_bounded_cost(tmp_path):
    import soundfile

    rate = 22050
    seconds = 120
    t = np.arange(seconds * rate) / rate
    # A tone that rises from 300 Hz to 3000 Hz: the centroid must follow it to the end, not stop at 45 s.
    frequency = 300 + 2700 * t / seconds
    tone = 0.3 * np.sin(2 * np.pi * np.cumsum(frequency) / rate)
    path = tmp_path / "rise.wav"
    soundfile.write(str(path), tone.astype(np.float32), rate)

    windows = spectrum.evolution_windows(0, seconds)
    assert windows[0][0] == 0 and abs(windows[-1][1] - seconds) < 1e-6 and len(windows) <= spectrum.MAX_WINDOWS
    result = spectrum.sonority_evolution(path, 0, seconds)
    centroids = [w["centroidHz"] for w in result["windows"]]
    assert centroids[-1] > 2 * centroids[0]
    assert result["windows"][-1]["end"] == seconds
    assert result["coverage"]["sampledSeconds"] <= spectrum.MAX_WINDOWS * spectrum.SAMPLE_SECONDS
    assert 0 < result["coverage"]["share"] <= 1


def test_register_names_a_stem_that_has_a_spectrum_but_no_pitch_reading():
    """Drums are measured spectrally only: their label must not be missing when masking is reported."""
    loud = np.full((20, len(spectrum.BAND_CENTERS)), -20.0)
    spectra = {"stem:bass": loud, "stem:drums": loud}
    bass = {"key": "stem:bass", "label": "Bajo", "family": "bass", "notes": line([36, 38, 40])}
    result = register.analyze_register([bass], spectra, 0.1, 0.0, None, {"stem:bass": "Bajo", "stem:drums": "Batería"})
    assert result["spectral"]["masking"][0]["labels"] == ["Bajo", "Batería"]
    assert list(result["pitch"]["tracks"]) == ["stem:bass"]
