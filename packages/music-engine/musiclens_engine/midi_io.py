"""MIDI import and export. Export keeps performed timing: notes are never quantised."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pretty_midi

from .types import Note

TrackTuple = tuple[str, int, bool, list[Note]]  # name, GM program, is drum, notes


def write_midi(path: Path, tracks: list[TrackTuple], beats: list[float] | None = None) -> bool:
    """Write tracks. Returns True when the beat map was embedded as a tempo map."""
    tempo_map = _tempo_map(beats or [])
    midi = pretty_midi.PrettyMIDI(resolution=960, initial_tempo=tempo_map[0][1] if tempo_map else 120.0)
    if tempo_map:
        _apply_tempo_map(midi, tempo_map)
    for name, program, is_drum, notes in tracks:
        instrument = pretty_midi.Instrument(program=program, is_drum=is_drum, name=name)
        instrument.notes = [
            pretty_midi.Note(note.velocity or 80, note.pitch, max(0.0, note.start), max(note.end, note.start + 0.01))
            for note in notes
        ]
        midi.instruments.append(instrument)
    path.parent.mkdir(parents=True, exist_ok=True)
    midi.write(str(path))
    return bool(tempo_map)


def _tempo_map(beats: list[float]) -> list[tuple[float, float]]:
    """Tempo changes between consecutive beats; changes under 0.5 % are merged."""
    if len(beats) < 4:
        return []
    changes: list[tuple[float, float]] = []
    for start, end in zip(beats[:-1], beats[1:], strict=True):
        tempo = 60 / max(end - start, 1e-3)
        if not changes or abs(tempo - changes[-1][1]) / changes[-1][1] > 0.005:
            changes.append((start, tempo))
    # A MIDI file starts at tick 0, so the first tempo also covers the lead-in.
    changes[0] = (0.0, changes[0][1])
    return changes


def _apply_tempo_map(midi: pretty_midi.PrettyMIDI, tempo_map: list[tuple[float, float]]) -> None:
    """pretty_midi has no public setter for tempo changes, so its tick scale table is filled directly."""
    scales, tick, previous_time, previous_scale = [], 0, 0.0, None
    for time, tempo in tempo_map:
        if previous_scale is not None:
            tick += int(round((time - previous_time) / previous_scale))
        scale = 60.0 / (tempo * midi.resolution)
        scales.append((tick, scale))
        previous_time, previous_scale = time, scale
    midi._tick_scales = scales
    midi._update_tick_to_time(scales[-1][0] + 1)


def read_midi(path: Path) -> dict:
    """Read a MIDI file as exact notes plus its own tempo map."""
    try:
        midi = pretty_midi.PrettyMIDI(str(path))
    except Exception as error:  # pretty_midi and mido raise many unrelated types on bad input
        raise ValueError("El archivo MIDI no es válido o está dañado.") from error
    tracks = []
    for index, instrument in enumerate(midi.instruments):
        if not instrument.notes:
            continue
        program_name = "Percusión" if instrument.is_drum else pretty_midi.program_to_instrument_name(instrument.program)
        tracks.append(
            {
                "key": f"midi-file:{index}",
                "name": instrument.name.strip() or program_name,
                "program": instrument.program,
                "instrument": program_name,
                "isDrum": instrument.is_drum,
                "notes": sorted(
                    (Note(n.start, n.end, n.pitch, n.velocity) for n in instrument.notes),
                    key=lambda n: (n.start, n.pitch),
                ),
            }
        )
    if not tracks:
        raise ValueError("El archivo MIDI no contiene notas.")
    _, tempi = midi.get_tempo_changes()
    signatures = [
        {"start": s.time, "numerator": s.numerator, "denominator": s.denominator} for s in midi.time_signature_changes
    ]
    return {
        "tracks": tracks,
        "duration": midi.get_end_time(),
        "beats": np.asarray(midi.get_beats()).tolist(),
        "downbeats": np.asarray(midi.get_downbeats()).tolist(),
        "tempi": np.asarray(tempi).tolist(),
        "timeSignatures": signatures,
    }
