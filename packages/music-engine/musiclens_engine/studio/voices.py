"""Musical voices inside a track and the relationships between two voices.

A track may hold several voices (a piano plays bass, inner voices and a melody). Voices are separated by pitch
continuity: each onset cluster is assigned, in pitch order, to the voices whose last pitch is closest. It is a
reading of the transcription, not of the score.
"""

from __future__ import annotations

import numpy as np

CLUSTER_SECONDS = 0.05
MAX_VOICES = 4
MOTION_LABELS = {
    "parallel": "Paralelo",
    "similar": "Directo",
    "contrary": "Contrario",
    "oblique": "Oblicuo",
}


def _clusters(notes: list[dict]) -> list[list[dict]]:
    """Notes that start together (within 50 ms), each cluster sorted from high to low."""
    ordered = sorted(notes, key=lambda n: (n["start"], -n["pitch"]))
    clusters: list[list[dict]] = []
    for note in ordered:
        if clusters and note["start"] - clusters[-1][0]["start"] < CLUSTER_SECONDS:
            clusters[-1].append(note)
        else:
            clusters.append([note])
    return [sorted(c, key=lambda n: -n["pitch"]) for c in clusters]


def voice_count(notes: list[dict]) -> int:
    """Typical number of simultaneous attacks, capped. Chords of a pad still count as voices."""
    if not notes:
        return 0
    sizes = [len(c) for c in _clusters(notes)]
    return int(min(MAX_VOICES, max(1, round(float(np.percentile(sizes, 75))))))


def _assign(cluster: list[dict], last: list[float | None]) -> list[int]:
    """Order-preserving assignment of a cluster (high to low) to voices (high to low) with least movement.

    With more notes than voices the outer notes keep the outer voices and inner notes join the nearest inner voice.
    """
    voices = len(last)
    if len(cluster) >= voices:
        assignment = []
        for index in range(len(cluster)):
            if index == len(cluster) - 1:
                assignment.append(voices - 1)
            else:
                assignment.append(min(index, voices - 2) if voices > 1 else 0)
        return assignment
    # Dynamic programming: choose which voices sound, keeping pitch order.
    reference = [p if p is not None else 60.0 for p in last]
    count = len(cluster)
    best = np.full((count + 1, voices + 1), np.inf)
    best[0, :] = 0
    choice = np.zeros((count + 1, voices + 1), dtype=int)
    for i in range(1, count + 1):
        for j in range(i, voices + 1):
            skip = best[i, j - 1]
            take = best[i - 1, j - 1] + abs(cluster[i - 1]["pitch"] - reference[j - 1])
            best[i, j], choice[i, j] = (take, 1) if take <= skip else (skip, 0)
    assignment, i, j = [0] * count, count, voices
    while i > 0:
        if choice[i, j] == 1:
            assignment[i - 1] = j - 1
            i -= 1
        j -= 1
    return assignment


def separate_voices(track_key: str, notes: list[dict]) -> list[dict]:
    """Split a track into voices. Each voice: id, label, notes (start, end, pitch) and register summary."""
    count = voice_count(notes)
    if count == 0:
        return []
    groups: list[list[dict]] = [[] for _ in range(count)]
    last: list[float | None] = [None] * count
    for cluster in _clusters(notes):
        for note, voice in zip(cluster, _assign(cluster, last), strict=True):
            groups[voice].append({"start": note["start"], "end": note["end"], "pitch": note["pitch"]})
            last[voice] = note["pitch"]
    return [_describe(track_key, index, count, group) for index, group in enumerate(groups) if group]


def _voice_label(index: int, count: int) -> str:
    if count == 1:
        return "Voz única"
    if index == 0:
        return "Voz superior"
    if index == count - 1:
        return "Voz inferior"
    return f"Voz interior {index}"


def _describe(track_key: str, index: int, count: int, notes: list[dict]) -> dict:
    pitches = np.array([n["pitch"] for n in notes])
    steps = np.abs(np.diff(pitches)) if len(pitches) > 1 else np.array([])
    return {
        "id": f"{track_key}:v{index}",
        "trackKey": track_key,
        "index": index,
        "label": _voice_label(index, count),
        "notes": notes,
        "noteCount": len(notes),
        "register": {
            "low": int(np.percentile(pitches, 10)),
            "median": float(np.median(pitches)),
            "high": int(np.percentile(pitches, 90)),
        },
        "contour": {
            "stepShare": round(float(np.mean(steps <= 2)), 2) if steps.size else None,
            "leapShare": round(float(np.mean(steps >= 5)), 2) if steps.size else None,
            "repeatShare": round(float(np.mean(steps == 0)), 2) if steps.size else None,
        },
    }


# --- Relationships ------------------------------------------------------------------------


def sounding_pitches(notes: list[dict], times: list[float], hold: float = 0.25) -> list[float | None]:
    """Pitch of the most recent note sounding at each time (highest if several start together).

    A short rest (`hold`) keeps the previous pitch, so a breathing voice does not count as silent.
    """
    if not notes:
        return [None] * len(times)
    starts = np.array([n["start"] for n in notes])
    ends = np.array([n["end"] for n in notes]) + hold
    pitches = np.array([n["pitch"] for n in notes], dtype=float)
    result: list[float | None] = []
    # Blocks keep the boolean matrix small on long voices.
    for first in range(0, len(times), 512):
        block = np.array(times[first : first + 512])[:, None]
        sounding = (starts[None, :] <= block) & (block < ends[None, :])
        # Latest start wins; the pitch only breaks ties between notes of the same attack.
        rank = np.where(sounding, starts[None, :] * 1000 + pitches[None, :] / 1000, -np.inf)
        chosen = rank.argmax(axis=1)
        found = np.isfinite(rank.max(axis=1))
        result.extend(float(pitches[c]) if ok else None for c, ok in zip(chosen, found, strict=True))
    return result


def classify_motion(a0: float, a1: float, b0: float, b1: float) -> str | None:
    da, db = a1 - a0, b1 - b0
    if da == 0 and db == 0:
        return None
    if da == 0 or db == 0:
        return "oblique"
    if np.sign(da) != np.sign(db):
        return "contrary"
    return "parallel" if abs(abs(a1 - b1) - abs(a0 - b0)) <= 1 else "similar"


def _onsets(notes: list[dict]) -> np.ndarray:
    return np.unique(np.round([n["start"] for n in notes], 2))


def relationship(a: dict, b: dict, start: float = 0.0, end: float | None = None) -> dict:
    """How two voices move together: motion types, crossings, convergence, coincidence and alternation."""
    limit = float("inf") if end is None else end
    notes_a = [n for n in a["notes"] if n["end"] > start and n["start"] < limit]
    notes_b = [n for n in b["notes"] if n["end"] > start and n["start"] < limit]
    times = sorted({*(n["start"] for n in notes_a), *(n["start"] for n in notes_b)})
    samples = list(zip(times, sounding_pitches(notes_a, times), sounding_pitches(notes_b, times), strict=True))
    both = [(t, pa, pb) for t, pa, pb in samples if pa is not None and pb is not None]
    motions = {key: 0 for key in MOTION_LABELS}
    examples: dict[str, list[float]] = {key: [] for key in MOTION_LABELS}
    crossings, converging, diverging = [], 0, 0
    perfect_parallels = []
    for (_t0, a0, b0), (t1, a1, b1) in zip(both[:-1], both[1:], strict=True):
        kind = classify_motion(a0, a1, b0, b1)
        if kind:
            motions[kind] += 1
            if len(examples[kind]) < 5:
                examples[kind].append(round(t1, 2))
            interval = abs(a1 - b1) % 12
            if kind == "parallel" and interval in (0, 7) and a0 != a1:
                perfect_parallels.append(round(t1, 2))
        if np.sign(a0 - b0) != np.sign(a1 - b1) and a1 != b1 and a0 != b0:
            crossings.append(round(t1, 2))
        gap_before, gap_after = abs(a0 - b0), abs(a1 - b1)
        converging += gap_after < gap_before
        diverging += gap_after > gap_before
    total = max(sum(motions.values()), 1)
    onsets_a, onsets_b = _onsets(notes_a), _onsets(notes_b)
    coincident = sum(np.min(np.abs(onsets_b - t)) <= CLUSTER_SECONDS for t in onsets_a) if onsets_b.size else 0
    union = len(onsets_a) + len(onsets_b) - coincident
    # Alternation needs strict sounding (no breathing margin): who actually plays at each onset.
    strict_a, strict_b = sounding_pitches(notes_a, times, hold=0), sounding_pitches(notes_b, times, hold=0)
    alone = [(pa is None) != (pb is None) for pa, pb in zip(strict_a, strict_b, strict=True)]
    intervals = [abs(pa - pb) for _, pa, pb in both]
    return {
        "voices": [a["id"], b["id"]],
        "samples": len(both),
        "motion": {k: {"count": v, "share": round(v / total, 2), "label": MOTION_LABELS[k]} for k, v in motions.items()},
        "examples": examples,
        "crossings": crossings[:20],
        "perfectParallels": perfect_parallels[:10],
        "converging": converging,
        "diverging": diverging,
        "meanIntervalSemitones": round(float(np.mean(intervals)), 1) if intervals else None,
        "onsetCoincidence": round(coincident / union, 2) if union else None,
        "rhythmicIndependence": round(1 - coincident / union, 2) if union else None,
        "alternationShare": round(float(np.mean(alone)), 2) if alone else None,
    }


def describe_relationship(rel: dict) -> list[str]:
    """Plain sentences for the inspector, each one traceable to a number in `rel`."""
    sentences = []
    motion = rel["motion"]
    dominant = max(motion, key=lambda k: motion[k]["count"])
    if motion[dominant]["count"]:
        sentences.append(f"Predomina el movimiento {motion[dominant]['label'].lower()} ({motion[dominant]['share']:.0%}).")
    if rel["rhythmicIndependence"] is not None:
        level = "alta" if rel["rhythmicIndependence"] > 0.6 else "media" if rel["rhythmicIndependence"] > 0.3 else "baja"
        sentences.append(
            f"Independencia rítmica {level}: coinciden el {rel['onsetCoincidence']:.0%} de los ataques."
        )
    if rel["crossings"]:
        sentences.append(f"Las voces se cruzan {len(rel['crossings'])} veces.")
    if rel["alternationShare"] and rel["alternationShare"] > 0.3:
        sentences.append(f"Se alternan: el {rel['alternationShare']:.0%} de los ataques suena solo una de las dos.")
    if rel["perfectParallels"]:
        sentences.append(f"Hay {len(rel['perfectParallels'])} quintas u octavas paralelas candidatas: son un recurso "
                         "frecuente en muchos estilos, no un error.")
    return sentences
