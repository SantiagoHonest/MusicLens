"""Chord and tonal-centre candidates from chroma and weighted notes."""

from __future__ import annotations

import re

import numpy as np

from .features import mean_between
from .types import Chord, Note

PITCH_CLASSES = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
_NAMES = {name: i for i, name in enumerate(PITCH_CLASSES)} | {"C#": 1, "D#": 3, "Gb": 6, "G#": 8, "A#": 10}
NO_CHORD = "N"

# quality: (intervals, complexity penalty). Richer chords must earn their label with evidence.
QUALITIES = {
    "": ((0, 4, 7), 0.0),
    "m": ((0, 3, 7), 0.0),
    "7": ((0, 4, 7, 10), 0.035),
    "maj7": ((0, 4, 7, 11), 0.05),
    "m7": ((0, 3, 7, 10), 0.035),
    "sus2": ((0, 2, 7), 0.03),
    "sus4": ((0, 5, 7), 0.03),
    "dim": ((0, 3, 6), 0.03),
    "aug": ((0, 4, 8), 0.05),
    "m7b5": ((0, 3, 6, 10), 0.05),
    "5": ((0, 7), 0.11),
}
MIN_CHORD_SCORE = 0.62
CHANGE_COST = 0.09
# A bass note must hold this many windows (beats) to count as a separate inversion.
MIN_INVERSION_WINDOWS = 4

MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def parse_chord(label: str) -> tuple[str, str, str | None] | None:
    """Split 'Am7/G' into ('A', 'm7', 'G'). Returns None for no-chord or unknown text."""
    match = re.fullmatch(r"([A-G][b#]?)(maj7|m7b5|m7|m|7|sus2|sus4|dim|aug|5)?(?:/([A-G][b#]?))?", label)
    if not match or match.group(1) not in _NAMES:
        return None
    return PITCH_CLASSES[_NAMES[match.group(1)]], match.group(2) or "", match.group(3)


def _build_templates() -> tuple[list[tuple[int, str]], np.ndarray, np.ndarray]:
    names, rows, penalties = [], [], []
    for quality, (intervals, penalty) in QUALITIES.items():
        for root in range(12):
            row = np.zeros(12)
            row[[(root + i) % 12 for i in intervals]] = 1
            rows.append(row / np.linalg.norm(row))
            names.append((root, quality))
            penalties.append(penalty)
    return names, np.array(rows), np.array(penalties)


TEMPLATE_NAMES, TEMPLATES, PENALTIES = _build_templates()


def detect_chords(
    windows: list[tuple[float, float]],
    chroma: np.ndarray | None,
    rms_db: np.ndarray | None,
    notes: list[Note],
    bass_notes: list[Note],
) -> list[Chord]:
    """Label each window, smooth with Viterbi and merge equal neighbours."""
    if not windows:
        return []
    evidence = [_window_evidence(start, end, chroma, rms_db, notes, bass_notes) for start, end in windows]
    scores = np.array([item["scores"] for item in evidence])
    path = _smooth(scores)
    groups: list[list[int]] = []
    for index, state in enumerate(path):
        if groups and path[groups[-1][0]] == state:
            groups[-1].append(index)
        else:
            groups.append([index])
    parts = [part for group in groups for part in _split_by_bass(group, [evidence[i]["bass"] for i in group])]
    return [_build_chord(path[part[0]], part, windows, evidence, scores) for part in parts]


def _split_by_bass(group: list[int], basses: list[int | None]) -> list[list[int]]:
    """Separate inversions of one chord (C, then C/E). Short bass movement is left inside the chord."""
    runs: list[tuple[int | None, int]] = []  # bass class and length, counted in windows
    for bass in basses:
        bass_class = None if bass is None else bass % 12
        if runs and runs[-1][0] == bass_class:
            runs[-1] = (bass_class, runs[-1][1] + 1)
        else:
            runs.append((bass_class, 1))
    if any(length < MIN_INVERSION_WINDOWS for _, length in runs):
        return [group]
    parts, first = [], 0
    for _, length in runs:
        parts.append(group[first : first + length])
        first += length
    return parts


def _window_evidence(start, end, chroma, rms_db, notes, bass_notes) -> dict:
    from_notes, pitches = np.zeros(12), {}
    for note in notes:
        overlap = min(end, note.end) - max(start, note.start)
        if overlap > 0:
            weight = overlap * (note.velocity or 80) / 127
            from_notes[note.pitch % 12] += weight
            pitches[note.pitch] = pitches.get(note.pitch, 0) + weight
    from_audio = np.asarray(mean_between(chroma, start, end)) if chroma is not None else np.zeros(12)
    vector = _unit(np.sqrt(from_notes)) + _unit(from_audio) * (0.7 if from_notes.any() else 1.0)
    silent = rms_db is not None and mean_between(rms_db, start, end) < -45
    bass = _bass_pitch(start, end, bass_notes or notes)
    scores = np.full(len(TEMPLATES) + 1, -1.0)
    if vector.any() and not silent:
        scores[:-1] = TEMPLATES @ _unit(vector) - PENALTIES
        if bass is not None:
            # The lowest note is a strong but not decisive hint about the root.
            scores[:-1] += [0.05 if root == bass % 12 else 0.0 for root, _ in TEMPLATE_NAMES]
    scores[-1] = MIN_CHORD_SCORE
    return {"scores": scores, "bass": bass, "pitches": pitches, "vector": vector}


def _unit(vector: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(vector)
    return vector / norm if norm else vector


def _bass_pitch(start: float, end: float, notes: list[Note]) -> int | None:
    """Lowest pitch that sounds for a relevant part of the window."""
    durations: dict[int, float] = {}
    for note in notes:
        overlap = min(end, note.end) - max(start, note.start)
        if overlap > 0:
            durations[note.pitch] = durations.get(note.pitch, 0) + overlap
    relevant = [pitch for pitch, seconds in durations.items() if seconds >= 0.25 * max(durations.values())]
    return min(relevant) if relevant else None


def _smooth(scores: np.ndarray) -> list[int]:
    """Viterbi with a flat cost for changing chord."""
    best, back = scores[0].copy(), []
    for row in scores[1:]:
        origin = int(best.argmax())
        switch = best[origin] - CHANGE_COST
        stay = best >= switch
        back.append(np.where(stay, np.arange(len(row)), origin))
        best = np.where(stay, best, switch) + row
    state = int(best.argmax())
    path = [state]
    for pointers in reversed(back):
        state = int(pointers[state])
        path.append(state)
    return path[::-1]


def _build_chord(state: int, group: list[int], windows, evidence, scores) -> Chord:
    start, end = windows[group[0]][0], windows[group[-1]][1]
    mean_scores = scores[group].mean(axis=0)
    pitches: dict[int, float] = {}
    for index in group:
        for pitch, weight in evidence[index]["pitches"].items():
            pitches[pitch] = pitches.get(pitch, 0) + weight
    strongest = sorted(pitches, key=pitches.get, reverse=True)[:8]
    vector = sum(evidence[index]["vector"] for index in group)
    proof = {
        "pitches": sorted(strongest),
        "chroma": (vector / max(float(vector.max()), 1e-9)).round(2).tolist(),
        "source": "notes+chroma" if pitches else "chroma",
    }
    alternatives = [
        {"label": _label(*TEMPLATE_NAMES[i]), "score": round(float(mean_scores[i]), 3)}
        for i in np.argsort(mean_scores[:-1])[::-1][:4]
        if i != state
    ][:3]
    if state == len(TEMPLATES):
        return Chord(
            start,
            end,
            NO_CHORD,
            round(float(mean_scores[-1]), 3),
            None,
            None,
            [a for a in alternatives if a["score"] > 0.3],
            proof,
        )
    root, quality = TEMPLATE_NAMES[state]
    bass_class = _chord_bass([evidence[index]["bass"] for index in group])
    inversion = _inversion(root, quality, bass_class)
    label = _label(root, quality)
    if bass_class is not None and bass_class != root:
        label += f"/{PITCH_CLASSES[bass_class]}"
    return Chord(
        start,
        end,
        label,
        round(float(mean_scores[state]), 3),
        PITCH_CLASSES[bass_class] if bass_class is not None else None,
        inversion,
        alternatives,
        proof,
    )


def _chord_bass(basses: list[int | None]) -> int | None:
    """The bass heard when the chord starts defines the inversion; later notes may be passing tones."""
    known = [bass for bass in basses if bass is not None]
    if not known:
        return None
    opening = known[:2]
    return min(opening) % 12


def _label(root: int, quality: str) -> str:
    return PITCH_CLASSES[root] + quality


def _inversion(root: int, quality: str, bass_class: int | None) -> int | None:
    """0 root position, 1 first inversion... None when the bass is unknown or not a chord tone."""
    if bass_class is None:
        return None
    interval = (bass_class - root) % 12
    intervals = QUALITIES[quality][0]
    return intervals.index(interval) if interval in intervals else None


# --- Tonal centre -----------------------------------------------------------------------


def estimate_key(chroma: np.ndarray, first: str | None = None, last: str | None = None) -> dict:
    """Krumhansl-Schmuckler correlation plus a small bonus when the piece starts or ends on the tonic."""
    if chroma.sum() <= 0 or np.std(chroma) < 1e-6:
        return {"label": None, "ambiguous": True, "candidates": []}
    candidates = []
    for tonic in range(12):
        for mode, profile in (("mayor", MAJOR_PROFILE), ("menor", MINOR_PROFILE)):
            score = float(np.corrcoef(chroma, np.roll(profile, tonic))[0, 1])
            score += 0.06 * sum(_is_tonic(label, tonic, mode) for label in (first, last))
            candidates.append({"label": f"{PITCH_CLASSES[tonic]} {mode}", "score": round(score, 3)})
    candidates.sort(key=lambda c: -c["score"])
    ambiguous = candidates[0]["score"] < 0.6 or candidates[0]["score"] - candidates[1]["score"] < 0.07
    return {"label": candidates[0]["label"], "ambiguous": ambiguous, "candidates": candidates[:3]}


def _is_tonic(label: str | None, tonic: int, mode: str) -> bool:
    parsed = parse_chord(label) if label else None
    if not parsed or _NAMES[parsed[0]] != tonic:
        return False
    minor = parsed[1] in ("m", "m7")
    return minor == (mode == "menor") and parsed[1] in ("", "maj7", "m", "m7")


def estimate_local_keys(chords: list[Chord], duration: float, window: float = 20.0) -> list[dict]:
    """Key candidates over a sliding window, merged while the best candidate stays the same."""
    regions: list[dict] = []
    for start in np.arange(0, max(duration - window / 2, 1), window / 2):
        profile = chord_profile(chords, start, start + window)
        key = estimate_key(profile)
        end = min(float(start + window), duration)
        if not key["label"]:
            continue
        if regions and regions[-1]["label"] == key["label"]:
            regions[-1]["end"] = end
        else:
            if regions:
                regions[-1]["end"] = float(start + window / 4)
            regions.append({"start": regions[-1]["end"] if regions else 0.0, "end": end, **key})
    return regions


def chord_profile(chords: list[Chord], start: float, end: float) -> np.ndarray:
    profile = np.zeros(12)
    for chord in chords:
        overlap = min(end, chord.end) - max(start, chord.start)
        if overlap > 0 and chord.label != NO_CHORD:
            profile += overlap * np.asarray(chord.evidence.get("chroma", np.zeros(12)))
    return profile


def roman_numerals(chords: list[Chord], key_label: str | None) -> list[str | None]:
    """Scale degrees from music21. An aid for reading, relative to one candidate key."""
    if not key_label:
        return [None] * len(chords)
    from music21 import chord as m21_chord
    from music21 import key as m21_key
    from music21 import roman

    tonic, mode = key_label.split()
    tonal = m21_key.Key(tonic.replace("b", "-"), "major" if mode == "mayor" else "minor")
    cache: dict[str, str | None] = {}
    for label in {chord.label for chord in chords}:
        parsed = parse_chord(label)
        if not parsed:
            cache[label] = None
            continue
        root = _NAMES[parsed[0]]
        pitches = [60 + root + interval for interval in QUALITIES[parsed[1]][0]]
        figure = roman.romanNumeralFromChord(m21_chord.Chord(pitches), tonal).figure if len(pitches) > 2 else None
        cache[label] = re.sub(r"[#-](?=\d)", "", figure) if figure else None
    return [cache[chord.label] for chord in chords]


def voice_motion(before: Chord, after: Chord) -> dict | None:
    """Smallest movement between the detected pitches of two chords. A reading, not the score."""
    first, second = before.evidence.get("pitches", []), after.evidence.get("pitches", [])
    if not first or not second:
        return None
    moves = [{"from": p, "to": min(second, key=lambda q: abs(q - p))} for p in first]
    return {
        "common": sorted(set(first) & set(second)),
        "moves": [m for m in moves if m["from"] != m["to"]],
        "totalSemitones": sum(abs(m["from"] - m["to"]) for m in moves),
    }
