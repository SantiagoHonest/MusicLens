"""Musical material: tonal territory, local key per region, harmony blocks and ideas with their real notes.

- Pitch classes are weighed four ways (count, duration, accent, phrase end): a note that is frequent is not
  necessarily important, so each weighting is shown on its own.
- Harmony blocks never merge across a gap without detection (N): an unknown stretch stays unknown.
- Idea appearances carry the notes actually transcribed in that span, not the reference shape repeated.
"""

from __future__ import annotations

import numpy as np

from ..harmony import PITCH_CLASSES, estimate_key
from ..motifs import melodic_line
from ..types import Note

PHRASE_GAP = 0.4  # seconds of silence in the melodic line that end a phrase
BLOCK_JOIN = 0.1
ACCENT_SHARE = 0.25


def _normalise(weights: list[float]) -> list[float]:
    total = sum(weights)
    return [round(w / total, 3) for w in weights] if total else [0.0] * 12


def _line(notes: list[dict]) -> list[Note]:
    return melodic_line([Note(start=n["start"], end=n["end"], pitch=n["pitch"], velocity=n.get("velocity"))
                         for n in notes])


def pitch_class_views(notes: list[dict]) -> dict | None:
    """Four weightings of the twelve pitch classes, each normalised to 1."""
    if not notes:
        return None
    count, duration, accent, phrase_end = ([0.0] * 12 for _ in range(4))
    for note in notes:
        count[note["pitch"] % 12] += 1
        duration[note["pitch"] % 12] += max(note["end"] - note["start"], 0.02)
    velocities = [n["velocity"] for n in notes if n.get("velocity")]
    if len(velocities) >= len(notes) * 0.8 and len(set(velocities)) > 1:
        basis, values = "velocity", [n.get("velocity") or 0 for n in notes]
    else:
        basis, values = "length", [n["end"] - n["start"] for n in notes]
    threshold = float(np.quantile(values, 1 - ACCENT_SHARE))
    for note, value in zip(notes, values, strict=True):
        if value >= threshold:
            accent[note["pitch"] % 12] += 1
    line = _line(notes)
    for current, following in zip(line, [*line[1:], None], strict=True):
        if following is None or following.start - current.end >= PHRASE_GAP:
            phrase_end[current.pitch % 12] += 1
    return {"names": PITCH_CLASSES, "count": _normalise(count), "duration": _normalise(duration),
            "accent": _normalise(accent), "phraseEnd": _normalise(phrase_end), "accentBasis": basis,
            "notes": len(notes), "phrases": int(sum(phrase_end))}


def region_keys(regions: list[dict], notes: list[dict]) -> list[dict]:
    """Key candidates per region from the duration-weighted pitch classes of the main elements."""
    result = []
    for region in regions:
        chroma = np.zeros(12)
        for note in notes:
            overlap = min(note["end"], region["end"]) - max(note["start"], region["start"])
            if overlap > 0:
                chroma[note["pitch"] % 12] += overlap
        result.append({"region": region["id"], **estimate_key(chroma)})
    return result


def harmony_blocks(chords: list[dict]) -> list[dict]:
    """Consecutive equal chords become one block; N and gaps break blocks and appear as unknown stretches."""
    blocks: list[dict] = []
    for chord in sorted(chords, key=lambda c: c["start"]):
        label = chord["label"]
        unknown = label == "N"
        last = blocks[-1] if blocks else None
        joinable = (last and not unknown and last["label"] == label and not last["unknown"]
                    and chord["start"] - last["end"] <= BLOCK_JOIN)
        if joinable:
            last["end"], last["chords"] = chord["end"], last["chords"] + 1
            continue
        if last and chord["start"] - last["end"] > BLOCK_JOIN:
            blocks.append({"label": "N", "unknown": True, "start": last["end"], "end": chord["start"], "chords": 0})
        blocks.append({"label": label, "unknown": unknown, "start": chord["start"], "end": chord["end"], "chords": 1})
    for block in blocks:
        block["start"], block["end"] = round(block["start"], 2), round(block["end"], 2)
    return blocks


def appearance_notes(notes: list[dict], start: float, end: float) -> dict:
    """The melodic line actually transcribed in an appearance, and its own intervals."""
    line = [n for n in _line([n for n in notes if start - 0.02 <= n["start"] < end])]
    return {"notes": [{"pitch": n.pitch, "start": round(n.start, 3), "end": round(n.end, 3)} for n in line],
            "intervals": [b.pitch - a.pitch for a, b in zip(line, line[1:], strict=False)]}


def _contains(sequence: list[int], shape: list[int]) -> bool:
    return any(sequence[i:i + len(shape)] == shape for i in range(len(sequence) - len(shape) + 1))


def ideas_with_notes(ideas: list[dict], notes_of: dict[str, list[dict]]) -> list[dict]:
    """Attach the real notes to every appearance and say whether they keep the reference shape.

    `notes_of` maps representation keys to notes: each appearance is read in the representation that detected it.
    """
    result = []
    for idea in ideas:
        appearances = []
        for appearance in idea["appearances"]:
            source = next((k for k in appearance.get("detectedBy", []) if k in notes_of), None)
            real = appearance_notes(notes_of.get(source or "", []), appearance["start"], appearance["end"])
            appearances.append({**appearance, **real, "notesFrom": source,
                                "keepsShape": _contains(real["intervals"], idea["intervals"])})
        result.append({**idea, "appearances": appearances})
    return result
