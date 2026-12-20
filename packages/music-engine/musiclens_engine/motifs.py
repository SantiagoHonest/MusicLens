"""Recurring melodic cells: same interval contour and rhythm, allowing transposition and small changes."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .types import Note

LENGTHS = (8, 7, 6, 5, 4)
MAX_MOTIFS = 8
MIN_SIMILARITY = 0.75


@dataclass(frozen=True)
class _Cell:
    first: int
    intervals: tuple[int, ...]
    rhythm: tuple[float, ...]  # inter-onset times relative to their mean


def melodic_line(notes: list[Note]) -> list[Note]:
    """Highest note of each attack. A simple reading of the melody in polyphonic layers."""
    line: list[Note] = []
    for note in sorted(notes, key=lambda n: (n.start, -n.pitch)):
        if line and note.start - line[-1].start < 0.05:
            if note.pitch > line[-1].pitch:
                line[-1] = note
        else:
            line.append(note)
    return line


def find_motifs(track_key: str, notes: list[Note]) -> list[dict]:
    line = melodic_line(notes)
    motifs: list[dict] = []
    covered: set[int] = set()
    for length in LENGTHS:
        cells = [cell for cell in _cells(line, length) if not covered & set(range(cell.first, cell.first + length))]
        for group in _group(cells, length):
            if covered & set(range(group[0].first, group[0].first + length)):
                continue
            for cell in group:
                covered |= set(range(cell.first, cell.first + length))
            motifs.append(_describe(track_key, line, group, length))
    motifs.sort(key=lambda m: (-len(m["occurrences"]) * len(m["intervals"]), m["occurrences"][0]["start"]))
    motifs = motifs[:MAX_MOTIFS]
    for number, motif in enumerate(motifs, start=1):
        motif["id"] = f"{track_key}#m{number}"
    return motifs


def _cells(line: list[Note], length: int) -> list[_Cell]:
    cells = []
    for first in range(len(line) - length + 1):
        window = line[first : first + length]
        gaps = np.diff([note.start for note in window])
        intervals = tuple(int(b.pitch - a.pitch) for a, b in zip(window[:-1], window[1:], strict=True))
        # Skip repeated notes and cells that cross a long rest: they are not melodic ideas.
        if gaps.max() > 2.5 or len(set(intervals)) < 2:
            continue
        cells.append(_Cell(first, intervals, tuple((gaps / gaps.mean()).round(3))))
    return cells


def similarity(a: _Cell, b: _Cell) -> float:
    """1 means same contour and rhythm, in any key and at any speed."""
    pitch_error = np.mean([min(abs(x - y), 4) / 4 for x, y in zip(a.intervals, b.intervals, strict=True)])
    rhythm_error = np.mean(np.minimum(np.abs(np.subtract(a.rhythm, b.rhythm)), 1))
    return float(1 - 0.6 * pitch_error - 0.4 * rhythm_error)


def _group(cells: list[_Cell], length: int) -> list[list[_Cell]]:
    """Greedy grouping around each cell, keeping occurrences that do not overlap in time."""
    groups, used = [], set()
    for seed in cells:
        if seed.first in used:
            continue
        group, last_end = [], -1
        for cell in cells:
            if cell.first >= last_end and cell.first not in used and similarity(seed, cell) >= MIN_SIMILARITY:
                group.append(cell)
                last_end = cell.first + length
        exact = sum(similarity(seed, cell) > 0.93 for cell in group)
        if exact >= 2:
            groups.append(group)
            used |= {cell.first for cell in group}
    return groups


def _describe(track_key: str, line: list[Note], group: list[_Cell], length: int) -> dict:
    model = group[0]
    reference = line[model.first : model.first + length]
    occurrences = []
    for cell in group:
        window = line[cell.first : cell.first + length]
        transposition = window[0].pitch - reference[0].pitch
        stretch = (window[-1].start - window[0].start) / max(reference[-1].start - reference[0].start, 1e-6)
        occurrences.append(
            {
                "start": round(window[0].start, 3),
                "end": round(window[-1].end, 3),
                "transposition": int(transposition),
                "similarity": round(similarity(model, cell), 3),
                "differences": {
                    "pitch": cell.intervals != model.intervals,
                    "rhythm": bool(np.max(np.abs(np.subtract(cell.rhythm, model.rhythm))) > 0.2),
                    "register": abs(transposition) >= 12,
                    "speedRatio": round(1 / stretch, 2),
                },
            }
        )
    return {
        "trackKey": track_key,
        "intervals": list(model.intervals),
        "rhythm": [float(r) for r in model.rhythm],
        "pitches": [note.pitch for note in reference],
        "occurrences": occurrences,
    }
