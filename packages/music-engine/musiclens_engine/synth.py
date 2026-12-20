"""Small additive synthesizer for fixtures, exercises and MIDI previews. Not a realistic instrument."""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from .types import Note

SAMPLE_RATE = 44100
KICK, SNARE, HAT = 36, 38, 42

# harmonics: relative partial amplitudes · attack/release in seconds · decay: exponential rate per second
TIMBRES = {
    "piano": {"harmonics": [1, 0.55, 0.32, 0.18, 0.1, 0.06], "attack": 0.004, "release": 0.12, "decay": 1.8},
    "bass": {"harmonics": [1, 0.6, 0.3, 0.12], "attack": 0.008, "release": 0.06, "decay": 0.8},
    "pad": {"harmonics": [1, 0.35, 0.2, 0.08], "attack": 0.35, "release": 0.6, "decay": 0.0},
    "pluck": {"harmonics": [1, 0.4, 0.25, 0.2, 0.1], "attack": 0.003, "release": 0.08, "decay": 5.0},
    "lead": {"harmonics": [1, 0.0, 0.45, 0.0, 0.2], "attack": 0.02, "release": 0.1, "decay": 0.4},
}


def render_notes(notes: list[Note], timbre: str, duration: float) -> np.ndarray:
    output = np.zeros(int(duration * SAMPLE_RATE), dtype=np.float32)
    render = _render_drum if timbre == "drums" else _render_tone
    for note in notes:
        start = int(round(note.start * SAMPLE_RATE))
        sound = render(note, timbre)[: max(0, len(output) - start)]
        output[start : start + len(sound)] += sound
    return output


def _render_tone(note: Note, timbre: str) -> np.ndarray:
    spec = TIMBRES[timbre]
    length = note.duration + spec["release"]
    time = np.arange(int(length * SAMPLE_RATE)) / SAMPLE_RATE
    frequency = 440.0 * 2 ** ((note.pitch - 69) / 12)
    signal = np.zeros_like(time)
    for number, amplitude in enumerate(spec["harmonics"], start=1):
        if amplitude and frequency * number < SAMPLE_RATE / 2:
            # Higher partials fade faster, as in struck and plucked strings.
            fade = np.exp(-spec["decay"] * (1 + 0.4 * (number - 1)) * time)
            signal += amplitude * fade * np.sin(2 * np.pi * frequency * number * time)
    attack = np.clip(time / spec["attack"], 0, 1)
    release = np.clip((length - time) / spec["release"], 0, 1)
    gain = (note.velocity or 80) / 127 * 0.16
    return (signal * attack * release * gain).astype(np.float32)


def _render_drum(note: Note, _timbre: str) -> np.ndarray:
    noise = np.random.default_rng(note.pitch)
    gain = (note.velocity or 80) / 127
    if note.pitch == KICK:
        time = np.arange(int(0.28 * SAMPLE_RATE)) / SAMPLE_RATE
        sweep = 48 * time + (110 / 28) * (1 - np.exp(-28 * time))
        return (0.7 * gain * np.exp(-13 * time) * np.sin(2 * np.pi * sweep)).astype(np.float32)
    if note.pitch == SNARE:
        time = np.arange(int(0.2 * SAMPLE_RATE)) / SAMPLE_RATE
        body = 0.4 * np.sin(2 * np.pi * 185 * time) + 0.6 * noise.uniform(-1, 1, len(time))
        return (0.35 * gain * np.exp(-22 * time) * body).astype(np.float32)
    time = np.arange(int(0.06 * SAMPLE_RATE)) / SAMPLE_RATE
    bright = sosfilt(butter(4, 7000, "highpass", fs=SAMPLE_RATE, output="sos"), noise.uniform(-1, 1, len(time)))
    return (0.2 * gain * np.exp(-70 * time) * bright).astype(np.float32)


def mix(layers: list[np.ndarray], peak: float = 0.85) -> tuple[np.ndarray, float]:
    """Sum layers and return the gain applied, so stems can be scaled by the same amount."""
    total = np.sum(layers, axis=0)
    gain = peak / max(float(np.abs(total).max()), 1e-9)
    return total * gain, gain


def timbre_for_program(program: int, is_drum: bool) -> str:
    """Map a General MIDI program to the closest available timbre."""
    if is_drum:
        return "drums"
    if 32 <= program < 40:
        return "bass"
    if 40 <= program < 56 or 88 <= program < 96:
        return "pad"
    if 56 <= program < 88:
        return "lead"
    if 24 <= program < 32 or 8 <= program < 16 or 104 <= program < 112:
        return "pluck"
    return "piano"
