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
}


def write_fixture(name: str, folder: Path) -> Path:
    """Write mix.wav, per-layer stems, reference.mid and truth.json. Returns the fixture folder."""
    piece = FIXTURES[name]()
    target = folder / name
    (target / "stems").mkdir(parents=True, exist_ok=True)
    layers = {
        layer: render_notes(notes, timbre, piece["duration"]) for layer, (timbre, notes) in piece["tracks"].items()
    }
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
