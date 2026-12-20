"""Original practice material. It transfers a technique; it never copies notes from the analysed song."""

from __future__ import annotations

import random
from pathlib import Path

from musiclens_engine.harmony import PITCH_CLASSES, QUALITIES, parse_chord
from musiclens_engine.midi_io import write_midi
from musiclens_engine.types import Note

from .library import ROLE_LABELS, Song

TECHNIQUES = {
    "layering": {
        "title": "Construir por capas",
        "objective": "Crear una forma A / A' donde solo cambie qué capas suenan.",
        "steps": [
            "Toca la progresión solo con el colchón durante cuatro compases.",
            "Añade la base sin cambiar los acordes y escucha qué peso aporta.",
            "En A' añade el pulso. No toques la armonía.",
            "Retira una capa, en lugar de añadir otra, para cerrar la forma.",
        ],
        "layers": ("colchon", "base", "pulso"),
    },
    "motif": {
        "title": "Transformar un motivo",
        "objective": "Obtener tres variaciones de una misma célula cambiando un solo parámetro cada vez.",
        "steps": [
            "Memoriza la célula propuesta y cántala.",
            "Repítela en otro registro, sin cambiar el ritmo.",
            "Mantén las alturas y cambia solo el ritmo.",
            "Cambia solo la última nota para que apunte al acorde siguiente.",
        ],
        "layers": ("colchon", "melodia"),
    },
    "pulse": {
        "title": "Movimiento sin cambiar la armonía",
        "objective": "Generar avance sobre un solo acorde usando ritmo y registro.",
        "steps": [
            "Mantén un único acorde durante ocho compases.",
            "Añade un arpegio de corcheas que cambie de acento cada dos compases.",
            "Sube el arpegio una octava en los últimos cuatro compases.",
            "Graba dos versiones: una que crece por densidad y otra por registro.",
        ],
        "layers": ("colchon", "pulso"),
    },
    "voice_leading": {
        "title": "Conectar acordes con inversiones",
        "objective": "Enlazar la progresión moviendo cada voz lo menos posible.",
        "steps": [
            "Toca la progresión en estado fundamental y fíjate en los saltos.",
            "Usa la disposición propuesta y localiza las notas comunes.",
            "Cambia el bajo por la tercera del acorde en dos puntos.",
            "Compara la tensión de cada versión.",
        ],
        "layers": ("teclas", "base"),
    },
}

# Generic degree patterns (semitones from the tonic, quality). They belong to no particular song.
PROGRESSIONS = {
    "mayor": [
        [(0, ""), (9, "m"), (5, ""), (7, "")],
        [(0, ""), (4, "m"), (5, ""), (5, "m")],
        [(5, ""), (0, ""), (2, "m"), (9, "m")],
    ],
    "menor": [
        [(0, "m"), (8, ""), (3, ""), (10, "")],
        [(0, "m"), (5, "m"), (8, ""), (7, "")],
        [(0, "m"), (10, ""), (8, ""), (5, "m")],
    ],
}
CELLS = [[0, 2, 3, 2], [0, 4, 3, 1], [2, 0, 1, 4], [0, 1, 4, 2]]


def create_spec(
    song: Song, technique: str, start: float | None = None, end: float | None = None, seed: int | None = None
) -> dict:
    """Build a SynthMateExercise v1. Only tempo and mode come from the song; the notes are new."""
    plan = TECHNIQUES[technique]
    generator = random.Random(seed)
    key = song.artifact("key", {}).get("global") or {}
    mode = "menor" if (key.get("label") or "").endswith("menor") else "mayor"
    original_tonic = PITCH_CLASSES.index(key["label"].split()[0]) if key.get("label") else 0
    # Another tonic, so the result cannot be mistaken for the song's own progression.
    tonic = (original_tonic + generator.choice([2, 3, 5, 7, 9])) % 12
    tempo_info = song.beat_map().get("tempo")
    tempo = round(min(140, max(60, tempo_info["median"]))) if tempo_info else 80
    song_labels = {c["label"].split("/")[0] for c in song.chords()}
    progression = _pick_progression(generator, mode, tonic, song_labels, technique)
    return {
        "schema": "SynthMateExercise",
        "version": 1,
        "technique": technique,
        "title": plan["title"],
        "objective": plan["objective"],
        "instructions": plan["steps"],
        "tempo": tempo,
        "beatsPerBar": 4,
        "key": f"{PITCH_CLASSES[tonic]} {mode}",
        "progression": progression,
        "structure": [{"label": "A", "bars": 4}, {"label": "A'", "bars": 4}],
        "layers": [{"role": role, "pattern": _pattern(role, generator)} for role in plan["layers"]],
        "sourceRefs": [
            {"projectId": song.project.id, "runId": song.run_id, "start": start, "end": end, "uses": ["tempo", "mode"]}
        ],
        "originality": "Material generado por reglas. No contiene notas de la canción analizada.",
    }


def _pick_progression(generator, mode: str, tonic: int, song_labels: set[str], technique: str) -> list[str]:
    options = [
        [PITCH_CLASSES[(tonic + degree) % 12] + quality for degree, quality in pattern]
        for pattern in PROGRESSIONS[mode]
    ]
    if technique == "pulse":
        return [options[0][0]] * 4
    fresh = [option for option in options if not set(option) <= song_labels]
    return generator.choice(fresh or options)


def _pattern(role: str, generator) -> dict:
    """Steps are eighth notes inside a 4/4 bar; `cell` indexes chord tones from the lowest."""
    patterns = {
        "colchon": {"steps": [0], "lengthSteps": 8, "register": 57, "cell": "chord"},
        "teclas": {"steps": [0, 3, 6], "lengthSteps": 2, "register": 57, "cell": "chord"},
        "base": {"steps": generator.choice([[0, 4], [0, 3, 6], [0, 5]]), "lengthSteps": 3, "register": 36, "cell": [0]},
        "pulso": {"steps": list(range(8)), "lengthSteps": 1, "register": 69, "cell": generator.choice(CELLS)},
        "melodia": {
            "steps": generator.choice([[0, 3, 4, 6], [1, 2, 5, 6], [0, 2, 3, 6]]),
            "lengthSteps": 2,
            "register": 69,
            "cell": generator.choice(CELLS),
        },
    }
    return patterns[role]


def spec_to_tracks(spec: dict) -> list[tuple[str, int, bool, list[Note]]]:
    """Render the spec as notes. The last layer waits until A' so the form can be heard."""
    programs = {"colchon": 89, "teclas": 4, "base": 33, "pulso": 11, "melodia": 81}
    step = 60 / spec["tempo"] / 2
    bar = step * 8
    tracks = []
    for index, layer in enumerate(spec["layers"]):
        notes: list[Note] = []
        first_bar = 4 if index == len(spec["layers"]) - 1 and len(spec["layers"]) > 2 else 0
        previous: list[int] | None = None
        for number in range(first_bar, 8):
            voicing = _voicing(
                spec["progression"][number % len(spec["progression"])], layer["pattern"]["register"], previous
            )
            if layer["pattern"]["cell"] == "chord":
                previous = voicing
            notes += _bar_notes(layer["pattern"], voicing, number * bar, step)
        tracks.append((ROLE_LABELS[layer["role"]], programs[layer["role"]], False, notes))
    return tracks


def _voicing(label: str, register: int, previous: list[int] | None) -> list[int]:
    """Chord tones near the register, or near the previous voicing for smooth voice leading."""
    root_name, quality, _ = parse_chord(label)
    root = PITCH_CLASSES.index(root_name)
    classes = [(root + interval) % 12 for interval in QUALITIES[quality][0]]
    if previous is None:
        return (
            [register + (c - register) % 12 for c in classes]
            if register < 48
            else sorted(register + (c - register) % 12 for c in classes)
        )
    centre = sum(previous) / len(previous)
    return sorted(min((c + 12 * octave for octave in range(11)), key=lambda p: abs(p - centre)) for c in classes)


def _bar_notes(pattern: dict, voicing: list[int], start: float, step: float) -> list[Note]:
    notes = []
    for position, at in enumerate(pattern["steps"]):
        begin, end = start + at * step, start + min(8, at + pattern["lengthSteps"]) * step * 0.96
        if pattern["cell"] == "chord":
            notes += [Note(begin, end, pitch, 70) for pitch in voicing]
        else:
            index = pattern["cell"][position % len(pattern["cell"])]
            notes.append(Note(begin, end, voicing[index % len(voicing)] + 12 * (index // len(voicing)), 84))
    return notes


def write_exercise_midi(spec: dict, path: Path) -> None:
    beat = 60 / spec["tempo"]
    write_midi(path, spec_to_tracks(spec), [i * beat for i in range(33)])
