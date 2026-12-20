"""Objective comparison of results against a reference."""

from __future__ import annotations

import numpy as np

from .types import Chord, Note


def _match(
    reference: list[Note], estimated: list[Note], onset_tolerance: float, octave_free=False
) -> list[tuple[int, int]]:
    """Greedy one-to-one matching by onset distance, within the same pitch."""
    pairs = []
    by_pitch: dict[int, list[int]] = {}

    def pitch_key(note):
        return note.pitch % 12 if octave_free else note.pitch

    for index, note in enumerate(estimated):
        by_pitch.setdefault(pitch_key(note), []).append(index)
    for ref_index, ref in enumerate(reference):
        for est_index in by_pitch.get(pitch_key(ref), []):
            distance = abs(estimated[est_index].start - ref.start)
            if distance <= onset_tolerance + 1e-9:
                pairs.append((distance, ref_index, est_index))
    used_ref, used_est, matches = set(), set(), []
    for _, ref_index, est_index in sorted(pairs):
        if ref_index not in used_ref and est_index not in used_est:
            used_ref.add(ref_index)
            used_est.add(est_index)
            matches.append((ref_index, est_index))
    return matches


def compare_notes(
    reference: list[Note], estimated: list[Note], onset_tolerance: float = 0.05, octave_free: bool = False
) -> dict:
    """Precision, recall and F1 on onsets with exact pitch; offsets are reported separately."""
    matches = _match(reference, estimated, onset_tolerance, octave_free)
    precision = len(matches) / len(estimated) if estimated else 0.0
    recall = len(matches) / len(reference) if reference else 0.0
    offsets_ok = 0
    deviations = []
    for ref_index, est_index in matches:
        ref, est = reference[ref_index], estimated[est_index]
        deviations.append(est.start - ref.start)
        # Same rule as mir_eval: 50 ms or 20 % of the reference duration, whichever is larger.
        offsets_ok += abs(est.end - ref.end) <= max(0.05, 0.2 * ref.duration)
    return {
        "reference": len(reference),
        "estimated": len(estimated),
        "matched": len(matches),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(_f1(precision, recall), 3),
        "offsetAccuracy": round(offsets_ok / len(matches), 3) if matches else None,
        "meanOnsetDeviationMs": round(1000 * float(np.mean(deviations)), 1) if matches else None,
        "onsetToleranceMs": round(onset_tolerance * 1000),
    }


def _f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def compare_times(reference: list[float], estimated: list[float], tolerance: float = 0.07) -> dict:
    """F-measure for beats or section boundaries."""
    as_notes = [[Note(time, time, 0) for time in times] for times in (reference, estimated)]
    result = compare_notes(*as_notes, onset_tolerance=tolerance)
    deviations = [abs(estimated[e] - reference[r]) for r, e in _match(*as_notes, tolerance)]
    return {
        "precision": result["precision"],
        "recall": result["recall"],
        "f1": result["f1"],
        "meanAbsErrorMs": round(1000 * float(np.mean(deviations)), 1) if deviations else None,
    }


def compare_chords(reference: list[dict], estimated: list[Chord], simplify: bool = True) -> float:
    """Share of reference time covered by the right chord. `simplify` ignores bass and sevenths."""
    normalise = _triad if simplify else (lambda label: label)
    covered = total = 0.0
    for ref in reference:
        total += ref["end"] - ref["start"]
        for est in estimated:
            overlap = min(ref["end"], est.end) - max(ref["start"], est.start)
            if overlap > 0 and normalise(est.label) == normalise(ref["label"]):
                covered += overlap
    return round(covered / total, 3) if total else 0.0


def _triad(label: str) -> str:
    """Root and major/minor quality only."""
    from .harmony import parse_chord

    parsed = parse_chord(label)
    return (
        f"{parsed[0]}{'m' if parsed[1].startswith('m') and not parsed[1].startswith('maj') else ''}" if parsed else "N"
    )


def signal_to_distortion(reference: np.ndarray, estimate: np.ndarray) -> float:
    """Plain SDR in dB for separated stems with a known reference."""
    length = min(len(reference), len(estimate))
    error = reference[:length] - estimate[:length]
    return round(10 * float(np.log10((reference[:length] ** 2).sum() / ((error**2).sum() + 1e-12) + 1e-12)), 1)
