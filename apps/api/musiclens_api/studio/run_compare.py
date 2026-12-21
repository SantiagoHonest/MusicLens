"""Compare two analysis runs of the same project: what a re-analysis changed, and what it left alone."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import AnalysisRun, Artifact

BOUNDARY_TOLERANCE = 1.0  # seconds
CHORD_MATCH_WINDOW = 0.5


def _artifact(session: Session, run_id: str, name: str, default):
    row = session.get(Artifact, (run_id, name))
    return row.payload if row else default


def _tempo(session: Session, run_id: str) -> dict:
    beat_map = _artifact(session, run_id, "beatMap", {})
    tempo = beat_map.get("tempo") or {}
    return {"bpm": round(tempo["median"], 1) if tempo.get("median") else None,
            "pulseClear": (beat_map.get("pulse") or {}).get("clear"), "meterRegions": len(beat_map.get("meterRegions", []))}


def _boundaries(session: Session, run_id: str) -> list[float]:
    return [round(s["start"], 2) for s in _artifact(session, run_id, "sections", [])]


def _chord_agreement(old: list[dict], new: list[dict]) -> float | None:
    """Share of the earlier chords that the new run also has, with the same label, near the same time."""
    if not old:
        return None
    hits = sum(any(abs(n["start"] - o["start"]) <= CHORD_MATCH_WINDOW and n["label"] == o["label"] for n in new)
               for o in old)
    return round(hits / len(old), 3)


def compare_runs(session: Session, earlier_id: str, later_id: str) -> dict:
    earlier, later = session.get(AnalysisRun, earlier_id), session.get(AnalysisRun, later_id)
    if earlier is None or later is None:
        return {"available": False, "reason": "Una de las dos pasadas ya no existe."}
    old_bounds, new_bounds = _boundaries(session, earlier_id), _boundaries(session, later_id)
    moved = [b for b in new_bounds if all(abs(b - o) > BOUNDARY_TOLERANCE for o in old_bounds)]
    old_chords, new_chords = (_artifact(session, i, "chords", []) for i in (earlier_id, later_id))
    old_key = (_artifact(session, earlier_id, "key", {}).get("global") or {}).get("label")
    new_key = (_artifact(session, later_id, "key", {}).get("global") or {}).get("label")
    result = {
        "available": True, "earlierRunId": earlier_id, "laterRunId": later_id,
        "profile": {"before": earlier.profile, "after": later.profile},
        "tempo": {"before": _tempo(session, earlier_id), "after": _tempo(session, later_id)},
        "key": {"before": old_key, "after": new_key},
        "sections": {"before": len(old_bounds), "after": len(new_bounds), "newBoundaries": moved},
        "chords": {"before": len(old_chords), "after": len(new_chords),
                   "earlierChordsKept": _chord_agreement(old_chords, new_chords)},
        "stages": {name: {"before": (earlier.stages.get(name) or {}).get("status"),
                          "after": (later.stages.get(name) or {}).get("status")} for name in later.stages},
    }
    result["unchanged"] = (result["tempo"]["before"] == result["tempo"]["after"] and old_key == new_key
                           and not moved and result["chords"]["earlierChordsKept"] in (None, 1.0)
                           and len(old_chords) == len(new_chords))
    return result
