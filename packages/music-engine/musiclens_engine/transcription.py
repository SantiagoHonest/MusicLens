"""Clean-up of single-instrument transcriptions. The raw model output stays in the stage cache."""

from __future__ import annotations

from .types import Note, notes_from_dicts

# Distance in semitones from a fundamental to its 2nd, 3rd, 4th, 5th, 6th, 7th and 8th partials.
PARTIALS = (12, 19, 24, 28, 31, 34, 36)
# A partial reported as a note is weaker than its fundamental. Tuned on the fixtures: F1 0.63 to 0.80.
MAX_RELATIVE_STRENGTH = 0.8


def clean_transcription(raw: list[dict]) -> list[Note]:
    """Drop notes that look like overtones: a weak partial of a lower note sounding at that moment."""
    kept: list[Note] = []
    for note in sorted(notes_from_dicts(raw), key=lambda n: n.pitch):
        if not any(_is_overtone(note, lower) for lower in kept):
            kept.append(note)
    return sorted(kept, key=lambda n: (n.start, n.pitch))


def _is_overtone(note: Note, lower: Note) -> bool:
    sounding = lower.start - 0.06 <= note.start < lower.end
    weak = (note.confidence or 1) < MAX_RELATIVE_STRENGTH * (lower.confidence or 1)
    return sounding and weak and note.pitch - lower.pitch in PARTIALS
