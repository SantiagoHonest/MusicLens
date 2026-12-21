"""Original test pieces with known notes, beats, chords and sections. No third-party music is used."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import soundfile as sf

from .midi_io import write_midi
from .synth import HAT, KICK, SAMPLE_RATE, SNARE, mix, render_notes
from .types import Note

GM_PROGRAMS = {"piano": 0, "bass": 33, "pad": 89, "pluck": 11, "lead": 81, "drums": 0}


def _bars(tempo: float, count: int, beats_per_bar: int = 4) -> tuple[np.ndarray, float]:
    beat = 60 / tempo
    return np.arange(count * beats_per_bar + 1) * beat, beat


def _chord_notes(pitches: list[int], start: float, end: float, velocity: int = 78) -> list[Note]:
    return [Note(start, end, pitch, velocity) for pitch in pitches]


def piano_chords() -> dict:
    """Solo piano: close-position chords with inversions, 90 bpm, 4/4."""
    progression = [
        ("C", [48, 60, 64, 67]),
        ("C/E", [52, 60, 64, 67]),
        ("F", [53, 60, 65, 69]),
        ("G/B", [47, 62, 67, 71]),
        ("Am", [45, 60, 64, 69]),
        ("F/A", [45, 60, 65, 69]),
        ("Dm", [50, 62, 65, 69]),
        ("G", [43, 62, 67, 71]),
        ("C", [48, 60, 64, 67]),
        ("Em/G", [43, 59, 64, 67]),
        ("F", [41, 60, 65, 69]),
        ("C", [36, 60, 64, 67]),
    ]
    beats, beat = _bars(90, len(progression))
    notes, chords = [], []
    for bar, (label, pitches) in enumerate(progression):
        start = bar * 4 * beat
        for half in (0, 2):
            notes += _chord_notes(pitches, start + half * beat, start + (half + 1.85) * beat)
        chords.append({"start": start, "end": start + 4 * beat, "label": label})
    return _piece("piano_chords", "Acordes e inversiones", beats, chords, {"piano": ("piano", notes)}, key="C major")


def ensemble() -> dict:
    """Bass, pad, arpeggio and drums over Am–F–C–G, 100 bpm."""
    progression = [("Am", 45, [57, 60, 64]), ("F", 41, [57, 60, 65]), ("C", 48, [55, 60, 64]), ("G", 43, [55, 59, 62])]
    beats, beat = _bars(100, 12)
    layers = {"bass": [], "pad": [], "pluck": [], "drums": []}
    chords = []
    for bar in range(12):
        label, root, pad = progression[bar % 4]
        start = bar * 4 * beat
        chords.append({"start": start, "end": start + 4 * beat, "label": label})
        layers["pad"] += _chord_notes(pad, start, start + 3.95 * beat, 62)
        layers["bass"] += [Note(start + o * beat, start + (o + 0.9) * beat, root, 92) for o in (0, 1.5, 2, 3)]
        layers["pluck"] += _arpeggio([p + 12 for p in pad], start, beat)
        layers["drums"] += _drum_bar(start, beat)
    timbres = {name: (name, notes) for name, notes in layers.items()}
    return _piece("ensemble", "Bajo, colchón, arpegio y ritmo", beats, chords, timbres, key="A minor")


def _arpeggio(pitches: list[int], start: float, beat: float, velocity: int = 74) -> list[Note]:
    order = [0, 1, 2, 1, 0, 2, 1, 2]
    return [
        Note(start + step * beat / 2, start + (step + 0.8) * beat / 2, pitches[index], velocity)
        for step, index in enumerate(order)
    ]


def _drum_bar(start: float, beat: float) -> list[Note]:
    hits = [(0, KICK), (2, KICK), (1, SNARE), (3, SNARE)] + [(step / 2, HAT) for step in range(8)]
    return [Note(start + at * beat, start + at * beat + 0.05, pitch, 88) for at, pitch in hits]


def aba(repeats: int = 1, name: str = "aba") -> dict:
    """A (pad and bass), B (arpeggio, lead and drums over new chords), A' (A with a varied motif)."""
    part_a = [("Dm", 38, [57, 62, 65]), ("Bb", 34, [58, 62, 65]), ("F", 41, [57, 60, 65]), ("C", 36, [55, 60, 64])]
    part_b = [("Gm", 43, [58, 62, 67]), ("Dm", 38, [57, 62, 65]), ("Eb", 39, [58, 63, 67]), ("A", 33, [57, 61, 64])]
    bars_per_part = 8
    total_bars = 3 * bars_per_part * repeats
    beats, beat = _bars(110, total_bars)
    layers = {"bass": [], "pad": [], "piano": [], "pluck": [], "drums": []}
    chords, sections = [], []
    for bar in range(total_bars):
        part = (bar // bars_per_part) % 3
        start = bar * 4 * beat
        label, root, pad = (part_b if part == 1 else part_a)[bar % 4]
        chords.append({"start": start, "end": start + 4 * beat, "label": label})
        if bar % bars_per_part == 0:
            sections.append({"start": start, "end": start + bars_per_part * 4 * beat, "label": ["A", "B", "A'"][part]})
        layers["pad"] += _chord_notes(pad, start, start + 3.95 * beat, 66)
        bass_hits = (0, 1, 1.5, 2.5, 3) if part == 1 else (0, 2)
        layers["bass"] += [
            Note(start + o * beat, start + (o + 0.45 * 4 / len(bass_hits)) * beat, root, 92) for o in bass_hits
        ]
        if part == 1:
            layers["pluck"] += _arpeggio([p + 12 for p in pad], start, beat, 80)
            layers["drums"] += _drum_bar(start, beat)
        elif bar % 2 == 0:
            layers["piano"] += _motif(start, beat, transpose=12 if part == 2 else 0)
    timbres = {layer: (layer, notes) for layer, notes in layers.items()}
    return _piece(name, "Forma A / B / A'", beats, chords, timbres, sections=sections, key="D minor")


def _motif(start: float, beat: float, transpose: int) -> list[Note]:
    """Same interval pattern in A and A'; only the register changes."""
    pattern = [(0, 1, 69), (1, 0.5, 72), (1.5, 0.5, 74), (2, 1.5, 72), (4, 1, 69), (5, 2, 67)]
    return [
        Note(start + at * beat, start + (at + length * 0.92) * beat, pitch + transpose, 84)
        for at, length, pitch in pattern
    ]


def variable_tempo() -> dict:
    """Accelerando from 76 to 116 bpm: the beat map cannot be a single number."""
    tempi = np.linspace(76, 116, 48)
    beats = np.concatenate([[0], np.cumsum(60 / tempi)])
    progression = [("C", [48, 60, 64, 67]), ("Am", [45, 60, 64, 69]), ("F", [41, 60, 65, 69]), ("G", [43, 59, 62, 67])]
    notes, chords = [], []
    for bar in range(12):
        label, pitches = progression[bar % 4]
        chords.append({"start": beats[bar * 4], "end": beats[bar * 4 + 4], "label": label})
        for index in range(4):
            start, end = beats[bar * 4 + index], beats[bar * 4 + index + 1]
            notes += _chord_notes(pitches if index == 0 else pitches[1:], start, start + (end - start) * 0.85)
    return _piece("variable_tempo", "Tempo variable", beats, chords, {"piano": ("piano", notes)}, key="C major")


def no_pulse() -> dict:
    """Slow overlapping pads at irregular times: there is no metre to find."""
    starts = [0.0, 5.3, 12.1, 16.9, 24.6, 31.2]
    voicings = [[50, 57, 64], [48, 55, 64, 67], [53, 60, 67], [45, 52, 60, 64], [50, 57, 65], [43, 50, 59, 62]]
    notes = []
    for start, voicing in zip(starts, voicings, strict=True):
        for index, pitch in enumerate(voicing):
            notes.append(Note(start + index * 0.83, start + 8.2 + index * 0.4, pitch, 70))
    return _piece("no_pulse", "Sin pulso claro", np.array([]), [], {"pad": ("pad", notes)}, duration=42.0)


def impulses() -> dict:
    """One click per second, for measuring synchronisation."""
    audio = np.zeros(int(12 * SAMPLE_RATE), dtype=np.float32)
    for second in range(1, 12):
        audio[second * SAMPLE_RATE : second * SAMPLE_RATE + 32] = 0.9
    return {
        "name": "impulses",
        "title": "Impulsos",
        "duration": 12.0,
        "audio": audio,
        "beats": [],
        "downbeats": [],
        "chords": [],
        "sections": [],
        "tracks": {},
        "impulses": list(range(1, 12)),
    }


def pedagogy() -> dict:
    """A study piece with known compositional techniques, used to test Composition Insights.

    A (bars 0–7): Dm–Bb–F–C; a two-bar melody motif and a two-bar counter-melody take turns (bars 0–1, 4–5 and 2–3,
    6–7);
    bass far below the melody. B (bars 8–15): Dm only, an arpeggio enters in quarters and moves to sixteenths at
    bar 12, where drums enter (motion and density with stable harmony). Bar 16: silence. A' (bars 17–24): the motif
    returns literally over other chords (recontextualised) and transposed with a varied rhythm.
    """
    beats, beat = _bars(96, 25)
    bar = 4 * beat
    prog_a = [("Dm", 38, [57, 62, 65]), ("Bb", 34, [58, 62, 65]), ("F", 41, [57, 60, 65]), ("C", 36, [55, 60, 64])]
    prog_a2 = [("Bb", 34, [58, 62, 65]), ("Dm", 38, [57, 62, 65]), ("C", 36, [55, 60, 64]), ("F", 41, [57, 60, 65])]
    layers = {"bass": [], "pad": [], "melodia": [], "contramelodia": [], "arpegio": [], "drums": []}
    chords = []

    def harmony(start: float, label: str, root: int, voicing: list[int]) -> None:
        chords.append({"start": start, "end": start + bar, "label": label})
        layers["pad"].extend(_chord_notes(voicing, start, start + 3.9 * beat, 62))
        layers["bass"].extend([Note(start, start + 1.8 * beat, root, 90), Note(start + 2 * beat, start + 3.8 * beat, root, 86)])

    for index in range(8):  # A
        start = index * bar
        harmony(start, *prog_a[index % 4])
        if index % 4 == 0:
            layers["melodia"] += _motif(start, beat, transpose=5)
        elif index % 4 == 2:
            layers["contramelodia"] += _counter(start, beat)
    for index in range(8, 16):  # B: one chord, growing activity
        start = index * bar
        harmony(start, *prog_a[0])
        step = 1.0 if index < 12 else 0.25
        tones = [62, 65, 69, 74]
        layers["arpegio"] += [
            Note(start + k * step * beat, start + (k + 0.8) * step * beat, tones[k % 4], 78) for k in range(int(4 / step))
        ]
        if index >= 12:
            layers["drums"] += _drum_bar(start, beat)
    for index in range(17, 25):  # A' after one silent bar
        start = index * bar
        harmony(start, *prog_a2[(index - 17) % 4])
        if index == 17:
            layers["melodia"] += _motif(start, beat, transpose=5)
        elif index == 21:
            layers["melodia"] += _varied_motif(start, beat)
        elif (index - 17) % 4 == 2:
            layers["contramelodia"] += _counter(start, beat)
    sections = [{"start": 0.0, "end": 8 * bar, "label": "A"}, {"start": 8 * bar, "end": 16 * bar, "label": "B"},
                {"start": 17 * bar, "end": 25 * bar, "label": "A'"}]
    timbres = {"bass": ("bass", layers["bass"]), "pad": ("pad", layers["pad"]), "melodia": ("lead", layers["melodia"]),
               "contramelodia": ("piano", layers["contramelodia"]), "arpegio": ("pluck", layers["arpegio"]),
               "drums": ("drums", layers["drums"])}
    piece = _piece("pedagogy", "Estudio pedagógico", beats, chords, timbres, sections=sections, key="D minor")
    piece["expected"] = [
        {"technique": "stable-harmony-motion", "start": 8 * bar, "end": 16 * bar},
        {"technique": "density-change", "start": 11 * bar, "end": 13 * bar},
        {"technique": "silence-contrast", "start": 16 * bar, "end": 17 * bar},
        {"technique": "motif-variation", "start": 0.0, "end": 25 * bar},
        {"technique": "pattern-recontextualization", "start": 17 * bar, "end": 25 * bar},
        {"technique": "register-contrast", "start": 0.0, "end": 8 * bar},
        {"technique": "prominence-alternation", "start": 0.0, "end": 8 * bar},
    ]
    piece["absent"] = ["timbral-development"]
    return piece


def _counter(start: float, beat: float) -> list[Note]:
    """A two-bar answer in the middle register, while the melody rests."""
    pattern = [(0.5, 0.5, 64), (1, 0.5, 65), (1.5, 1, 67), (3, 1, 65), (4.5, 0.5, 64), (5, 0.5, 62), (5.5, 1.5, 60)]
    return [Note(start + at * beat, start + (at + length * 0.9) * beat, pitch, 76) for at, length, pitch in pattern]


def _varied_motif(start: float, beat: float) -> list[Note]:
    """The motif's intervals a fourth higher, with a dotted rhythm."""
    pattern = [(0, 1.5, 79), (1.5, 0.5, 82), (2, 0.5, 84), (2.5, 1.5, 82), (4.5, 1, 79), (5.5, 1.5, 77)]
    return [Note(start + at * beat, start + (at + length * 0.92) * beat, pitch, 84) for at, length, pitch in pattern]


def timbre_sweep() -> dict:
    """The same arpeggio on A minor for 16 bars while a low-pass filter opens (bars 4–12). Audio only."""
    beats, beat = _bars(100, 16)
    tones = [57, 60, 64, 69, 72, 69, 64, 60]
    notes, chords = [], []
    for index in range(16):
        start = index * 4 * beat
        chords.append({"start": start, "end": start + 4 * beat, "label": "Am"})
        notes += [Note(start + k * 0.5 * beat, start + (k + 0.45) * 0.5 * beat, tones[k], 80) for k in range(8)]
        notes += _chord_notes([45, 52], start, start + 3.9 * beat, 70)
    piece = _piece("timbre_sweep", "Barrido de filtro", beats, chords, {"synth": ("pluck", notes)}, key="A minor")
    piece["sweep"] = {"start": 4 * 4 * beat, "end": 12 * 4 * beat, "from": 350.0, "to": 9000.0}
    piece["expected"] = [{"technique": "timbral-development", "start": 4 * 4 * beat, "end": 12 * 4 * beat}]
    piece["absent"] = ["stable-harmony-motion", "silence-contrast"]
    return piece


def _sweep(signal: np.ndarray, spec: dict) -> np.ndarray:
    """Time-varying low-pass: the cut-off moves exponentially between `from` and `to` inside [start, end]."""
    from scipy.signal import butter, sosfilt

    block = 2048
    output = np.zeros_like(signal)
    for begin in range(0, len(signal), block):
        time = begin / SAMPLE_RATE
        share = np.clip((time - spec["start"]) / (spec["end"] - spec["start"]), 0, 1)
        cutoff = spec["from"] * (spec["to"] / spec["from"]) ** share
        sos = butter(2, min(cutoff, SAMPLE_RATE / 2 - 100), btype="low", fs=SAMPLE_RATE, output="sos")
        # Filter with some context before the block to avoid clicks at block edges.
        lead = min(begin, block)
        chunk = sosfilt(sos, signal[begin - lead : begin + block])
        output[begin : begin + block] = chunk[lead:]
    return output


def _piece(name, title, beats, chords, layers, sections=None, key=None, duration=None) -> dict:
    return {
        "name": name,
        "title": title,
        "key": key,
        "duration": float(duration or beats[-1] + 1.5),
        "beats": [float(t) for t in beats[:-1]],
        "downbeats": [float(t) for t in beats[:-1:4]],
        "chords": [{**c, "start": float(c["start"]), "end": float(c["end"])} for c in chords],
        "sections": sections or [],
        "tracks": layers,
    }


FIXTURES = {
    "piano_chords": piano_chords,
    "ensemble": ensemble,
    "aba": aba,
    "variable_tempo": variable_tempo,
    "no_pulse": no_pulse,
    "impulses": impulses,
    "long_form": lambda: aba(repeats=4, name="long_form"),
    "pedagogy": pedagogy,
    "timbre_sweep": timbre_sweep,
}


def write_fixture(name: str, folder: Path) -> Path:
    """Write mix.wav, per-layer stems, reference.mid and truth.json. Returns the fixture folder."""
    piece = FIXTURES[name]()
    target = folder / name
    (target / "stems").mkdir(parents=True, exist_ok=True)
    layers = {
        layer: render_notes(notes, timbre, piece["duration"]) for layer, (timbre, notes) in piece["tracks"].items()
    }
    if piece.get("sweep"):
        layers = {layer: _sweep(signal, piece["sweep"]) for layer, signal in layers.items()}
    if layers:
        audio, gain = mix(list(layers.values()))
        for layer, signal in layers.items():
            _write_stereo(target / "stems" / f"{layer}.wav", signal * gain)
        write_midi(
            target / "reference.mid",
            [
                (layer, GM_PROGRAMS[timbre], timbre == "drums", notes)
                for layer, (timbre, notes) in piece["tracks"].items()
            ],
            piece["beats"],
        )
    else:
        audio = piece["audio"]
    _write_stereo(target / "mix.wav", audio)
    truth = {key: value for key, value in piece.items() if key not in ("tracks", "audio")}
    truth["tracks"] = {
        layer: {"timbre": timbre, "notes": [vars(note) for note in notes]}
        for layer, (timbre, notes) in piece["tracks"].items()
    }
    (target / "truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
    return target


def _write_stereo(path: Path, signal: np.ndarray) -> None:
    sf.write(str(path), np.column_stack([signal, signal]), SAMPLE_RATE, subtype="PCM_16")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Generate the MusicLens test pieces")
    parser.add_argument("--out", default="fixtures/generated")
    folder = Path(parser.parse_args().out)
    for name in FIXTURES:
        print(write_fixture(name, folder))


if __name__ == "__main__":
    main()
