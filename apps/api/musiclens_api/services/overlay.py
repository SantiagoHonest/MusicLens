"""User corrections applied on top of analysis results.

Items are matched by content (pitch and time), not by id, so corrections survive re-analysis.
"""

from __future__ import annotations

from typing import Any

from musiclens_engine import functions, rhythm
from musiclens_engine.types import Beat
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Correction

MATCH_SECONDS = 0.06


def active_corrections(session: Session, project_id: str) -> list[Correction]:
    query = select(Correction).where(Correction.project_id == project_id, Correction.undone.is_(False))
    return list(session.scalars(query.order_by(Correction.id)))


def apply_to_notes(notes: list[dict], track_key: str, corrections: list[Correction]) -> list[dict]:
    result = [dict(note) for note in notes]
    for correction in corrections:
        data = correction.payload
        if data.get("trackKey") != track_key:
            continue
        if correction.kind == "note.add":
            result.append(
                {
                    "id": f"c{correction.id}",
                    "source": "user",
                    "confidence": None,
                    "velocity": 80,
                    **data["note"],
                }
            )
        elif correction.kind in ("note.update", "note.delete"):
            index = _find_note(result, data["match"])
            if index is None:
                continue
            if correction.kind == "note.delete":
                result.pop(index)
            else:
                result[index] = {**result[index], **data["changes"], "corrected": True}
    return sorted(result, key=lambda note: (note["start"], note["pitch"]))


def _find_note(notes: list[dict], match: dict) -> int | None:
    candidates = [
        (abs(note["start"] - match["start"]), index)
        for index, note in enumerate(notes)
        if note["pitch"] == match["pitch"]
    ]
    distance, index = min(candidates, default=(None, None))
    return index if distance is not None and distance <= MATCH_SECONDS else None


def apply_to_chords(chords: list[dict], corrections: list[Correction]) -> list[dict]:
    """A corrected chord replaces whatever it covers; neighbours are trimmed."""
    result = [dict(chord) for chord in chords]
    for correction in corrections:
        if correction.kind != "chord.set":
            continue
        data = correction.payload
        start, end = data["start"], data["end"]
        trimmed: list[dict] = []
        for chord in result:
            if chord["end"] <= start + 1e-3 or chord["start"] >= end - 1e-3:
                trimmed.append(chord)
                continue
            if chord["start"] < start - 1e-3:
                trimmed.append({**chord, "end": start})
            if chord["end"] > end + 1e-3:
                trimmed.append({**chord, "id": f"{chord['id']}b", "start": end})
        original = next((c for c in result if c["start"] <= start + 1e-3 < c["end"]), None)
        trimmed.append(
            {
                "id": f"c{correction.id}",
                "start": start,
                "end": end,
                "label": data["label"],
                "score": None,
                "corrected": True,
                "bass": data["label"].split("/")[1] if "/" in data["label"] else None,
                "inversion": None,
                "numeral": None,
                "alternatives": original["alternatives"] if original else [],
                "evidence": original["evidence"] if original else {},
                "detectedLabel": (original.get("detectedLabel") or original["label"]) if original else None,
            }
        )
        result = sorted(trimmed, key=lambda chord: chord["start"])
    return result


def apply_to_sections(sections: list[dict], corrections: list[Correction]) -> list[dict]:
    result = [dict(section) for section in sections]
    for correction in corrections:
        data = correction.payload
        if not correction.kind.startswith("section."):
            continue
        index = next((i for i, s in enumerate(result) if s["start"] <= data["time"] < s["end"]), None)
        if index is None:
            continue
        section = result[index]
        if correction.kind == "section.rename":
            result[index] = {**section, "label": data["label"], "corrected": True}
        elif correction.kind == "section.split":
            later = {**section, "id": f"c{correction.id}", "start": data["time"], "similar_to": [], "corrected": True}
            result[index : index + 1] = [{**section, "end": data["time"], "corrected": True}, later]
        elif correction.kind == "section.merge" and index > 0:
            previous = result[index - 1]
            result[index - 1 : index + 1] = [{**previous, "end": section["end"], "corrected": True}]
    return result


def apply_to_beats(beats: list[dict], corrections: list[Correction]) -> tuple[list[dict], bool]:
    """Returns the beats and whether the user changed them."""
    relevant = [c for c in corrections if c.kind.startswith("beat.")]
    if not relevant:
        return beats, False
    current = [Beat(b["time"], b["index"], b["downbeat"], b["confidence"]) for b in beats]
    for correction in relevant:
        data = correction.payload
        if correction.kind == "beat.downbeat":
            current = rhythm.set_downbeat(current, data["time"], data["numerator"])
        elif correction.kind == "beat.scale":
            current = rhythm.scale_tempo(current, data["factor"])
        elif correction.kind == "beat.grid":
            current = rhythm.regular_grid(current, data["start"], data["end"], data["bpm"], data["numerator"])
    return [{"id": f"beat-{i}", **vars(beat)} for i, beat in enumerate(current)], True


def apply_to_track(track: dict[str, Any], corrections: list[Correction]) -> dict[str, Any]:
    result = dict(track)
    for correction in corrections:
        data = correction.payload
        if correction.kind != "track.update" or data["trackKey"] != track["key"]:
            continue
        if data.get("label"):
            result["label"] = data["label"]
        if data.get("roles") is not None:
            result["roles"] = [{"role": role, "score": None, "reasons": ["Asignado por ti"]} for role in data["roles"]]
        if data.get("resetFunctions"):
            result["functions"] = track["functions"]
            result["detectedFunctions"] = []
            result["family"] = functions.track_family(result, result["functions"])
        elif data.get("functions") is not None:
            result["functions"] = functions.user_functions(data["functions"])
            result["detectedFunctions"] = track["functions"]
            result["family"] = functions.track_family(result, result["functions"])
        if data.get("color"):
            result["color"] = None if data["color"] == "auto" else data["color"]
        if data.get("activeSource") in track["noteSources"]:
            result["activeSource"] = data["activeSource"]
        result["corrected"] = True
    return result
