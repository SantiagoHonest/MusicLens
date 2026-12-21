"""Harmonic reading beyond chord labels: common tones, pedals, harmonic rhythm, candidate modes and ambiguity.

Modal and minimalist music is not forced into tonal functions: modes are ranked by how well the sounding pitch
classes fit them, and every candidate is reported with its fit.
"""

from __future__ import annotations

import numpy as np

from ..harmony import _NAMES, NO_CHORD, PITCH_CLASSES, QUALITIES, parse_chord

SCALES = {
    "jónico (mayor)": (0, 2, 4, 5, 7, 9, 11),
    "dórico": (0, 2, 3, 5, 7, 9, 10),
    "frigio": (0, 1, 3, 5, 7, 8, 10),
    "lidio": (0, 2, 4, 6, 7, 9, 11),
    "mixolidio": (0, 2, 4, 5, 7, 9, 10),
    "eólico (menor natural)": (0, 2, 3, 5, 7, 8, 10),
    "menor armónica": (0, 2, 3, 5, 7, 8, 11),
    "menor melódica": (0, 2, 3, 5, 7, 9, 11),
    "pentatónica mayor": (0, 2, 4, 7, 9),
    "pentatónica menor": (0, 3, 5, 7, 10),
}


def chord_pitch_classes(label: str) -> set[int]:
    parsed = parse_chord(label)
    if not parsed:
        return set()
    root = _NAMES[parsed[0]]
    classes = {(root + i) % 12 for i in QUALITIES[parsed[1]][0]}
    if parsed[2]:
        classes.add(_NAMES[parsed[2]])
    return classes


def pitch_class_histogram(notes: list[dict]) -> np.ndarray:
    """Duration-weighted pitch classes of the sounding notes."""
    histogram = np.zeros(12)
    for note in notes:
        histogram[note["pitch"] % 12] += max(note["end"] - note["start"], 0.05)
    return histogram


def candidate_scales(histogram: np.ndarray, limit: int = 6) -> list[dict]:
    """Share of sounding time covered by each scale on each tonic, with a penalty for larger scales."""
    total = histogram.sum()
    if total <= 0:
        return []
    candidates = []
    for name, degrees in SCALES.items():
        for tonic in range(12):
            members = [(tonic + d) % 12 for d in degrees]
            coverage = histogram[members].sum() / total
            # The tonic should be prominent; it separates relative modes that share the same notes.
            tonic_weight = histogram[tonic] / total
            score = coverage - 0.01 * len(degrees) + 0.5 * tonic_weight
            candidates.append(
                {
                    "label": f"{PITCH_CLASSES[tonic]} {name}",
                    "tonic": PITCH_CLASSES[tonic],
                    "coverage": round(float(coverage), 3),
                    "score": round(float(score), 3),
                    "outside": [PITCH_CLASSES[p] for p in range(12) if p not in members and histogram[p] / total > 0.02],
                }
            )
    candidates.sort(key=lambda c: -c["score"])
    return candidates[:limit]


def common_tones(chords: list[dict]) -> list[dict]:
    """Pitch classes kept between consecutive chords: the glue of smooth progressions."""
    result = []
    real = [c for c in chords if c["label"] != NO_CHORD]
    for before, after in zip(real[:-1], real[1:], strict=False):
        a, b = chord_pitch_classes(before["label"]), chord_pitch_classes(after["label"])
        if not a or not b:
            continue
        kept = sorted(a & b)
        result.append(
            {
                "from": before["id"],
                "to": after["id"],
                "time": round(after["start"], 2),
                "common": [PITCH_CLASSES[p] for p in kept],
                "share": round(len(kept) / max(len(a | b), 1), 2),
            }
        )
    return result


def pedal_points(chords: list[dict], bass_notes: list[dict], min_chords: int = 3) -> list[dict]:
    """A bass pitch class sustained or repeated under at least `min_chords` different chords."""
    pedals = []
    if not bass_notes:
        return pedals
    lowest = []
    for chord in chords:
        sounding = [n for n in bass_notes if n["start"] < chord["end"] and n["end"] > chord["start"]]
        lowest.append(min(sounding, key=lambda n: n["pitch"])["pitch"] % 12 if sounding else None)
    run_start = 0
    for index in range(1, len(chords) + 1):
        if index < len(chords) and lowest[index] is not None and lowest[index] == lowest[run_start]:
            continue
        labels = {c["label"] for c in chords[run_start:index]}
        if lowest[run_start] is not None and len(labels) >= min_chords:
            pedals.append(
                {
                    "pitchClass": PITCH_CLASSES[lowest[run_start]],
                    "start": round(chords[run_start]["start"], 2),
                    "end": round(chords[index - 1]["end"], 2),
                    "chords": sorted(labels),
                }
            )
        run_start = index
    return pedals


def harmonic_rhythm(chords: list[dict], beats: list[dict]) -> dict:
    real = [c for c in chords if c["label"] != NO_CHORD]
    durations = [c["end"] - c["start"] for c in real]
    if not durations:
        return {"meanSeconds": None, "meanBeats": None, "changes": 0}
    times = np.array([b["time"] for b in beats])
    beat = float(np.median(np.diff(times))) if len(times) > 2 else None
    return {
        "meanSeconds": round(float(np.mean(durations)), 2),
        "meanBeats": round(float(np.mean(durations)) / beat, 1) if beat else None,
        "changes": len(real) - 1,
        "longest": round(float(np.max(durations)), 2),
    }


def ambiguous_chords(chords: list[dict], gap: float = 0.05) -> list[dict]:
    """Chords whose best alternative scored almost as high: two readings are plausible."""
    result = []
    for chord in chords:
        alternatives = chord.get("alternatives") or []
        if alternatives and chord.get("score") is not None:
            best = alternatives[0]
            if chord["score"] - best.get("score", 0) < gap:
                result.append({"id": chord["id"], "label": chord["label"], "alternative": best["label"]})
    return result


def passing_tones(melody: list[dict], chords: list[dict]) -> list[dict]:
    """Short melody notes outside the chord, reached and left by step: candidate passing tones."""
    found = []
    for previous, note, following in zip(melody[:-2], melody[1:-1], melody[2:], strict=False):
        chord = next((c for c in chords if c["start"] <= note["start"] < c["end"]), None)
        if not chord or chord["label"] == NO_CHORD:
            continue
        classes = chord_pitch_classes(chord["label"])
        stepwise = abs(note["pitch"] - previous["pitch"]) <= 2 and abs(following["pitch"] - note["pitch"]) <= 2
        same_direction = np.sign(note["pitch"] - previous["pitch"]) == np.sign(following["pitch"] - note["pitch"])
        if note["pitch"] % 12 not in classes and stepwise and same_direction and note["end"] - note["start"] < 0.5:
            found.append({"time": round(note["start"], 2), "pitch": note["pitch"], "chord": chord["label"]})
    return found[:40]


def analyze_harmony(chords: list[dict], key: dict, beats: list[dict], notes: list[dict], bass: list[dict],
                    melody: list[dict]) -> dict:
    histogram = pitch_class_histogram(notes)
    scales = candidate_scales(histogram)
    real = [c for c in chords if c["label"] != NO_CHORD]
    tonic = (key.get("global") or {}).get("label")
    tonic_share = None
    if tonic and real:
        tonic_pc = _NAMES[tonic.split()[0]]
        on_tonic = sum(c["end"] - c["start"] for c in real if parse_chord(c["label"])
                       and _NAMES[parse_chord(c["label"])[0]] == tonic_pc)
        tonic_share = round(on_tonic / sum(c["end"] - c["start"] for c in real), 2)
    pedals = pedal_points(chords, bass)
    ambiguity = ambiguous_chords(chords)
    findings = []
    if scales and len(scales) > 1 and scales[0]["score"] - scales[1]["score"] < 0.03:
        findings.append({
            "kind": "inference",
            "title": "Centro modal ambiguo",
            "body": f"{scales[0]['label']} y {scales[1]['label']} encajan casi igual con las notas que suenan.",
            "evidence": {"candidates": scales[:2]},
            "confidence": "baja",
        })
    if pedals:
        findings.append({
            "kind": "detection",
            "title": "Nota pedal en el bajo",
            "body": f"{pedals[0]['pitchClass']} se mantiene bajo {len(pedals[0]['chords'])} acordes distintos.",
            "start": pedals[0]["start"],
            "end": pedals[0]["end"],
            "evidence": pedals[0],
            "confidence": "media",
        })
    return {
        "key": key,
        "pitchClasses": {PITCH_CLASSES[i]: round(float(v), 2) for i, v in enumerate(histogram)},
        "scales": scales,
        "commonTones": common_tones(chords),
        "pedals": pedals,
        "rhythm": harmonic_rhythm(chords, beats),
        "ambiguous": ambiguity,
        "passingTones": passing_tones(melody, chords),
        "tonicShare": tonic_share,
        "findings": findings,
        "limitations": [
            "Los acordes proceden de chroma y notas transcritas: son candidatos.",
            "Los modos candidatos miden encaje de notas, no intención del compositor.",
        ],
    }
