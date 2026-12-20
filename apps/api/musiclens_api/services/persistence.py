"""Pipeline sink: stores progress and partial results as each stage finishes."""

from __future__ import annotations

import time
from dataclasses import asdict, is_dataclass

from musiclens_engine.types import TrackResult
from sqlalchemy import delete, select

from ..database import session_scope
from ..models import AnalysisRun, Artifact, Job, Note, Project, Track

STAGE_WEIGHT = {
    "decode": 0.04,
    "features": 0.06,
    "beats": 0.1,
    "separation": 0.25,
    "transcription": 0.4,
    "harmony": 0.05,
    "structure": 0.04,
    "motifs": 0.03,
    "summary": 0.03,
}
PROGRESS_INTERVAL = 0.4


def plain(value):
    """Convert dataclasses and numpy scalars into JSON types."""
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [plain(item) for item in value]
    return value.item() if hasattr(value, "item") else value


def with_ids(prefix: str, items: list) -> list[dict]:
    return [{"id": f"{prefix}{index}", **plain(item)} for index, item in enumerate(items)]


class DatabaseSink:
    def __init__(self, job_id: str, run_id: str, project_id: str):
        self.job_id, self.run_id, self.project_id = job_id, run_id, project_id
        self._stages: dict[str, dict] = {}
        self._last_write = 0.0

    # --- Progress ---------------------------------------------------------------------

    def stage(self, name: str, status: str, progress: float = 0.0, message: str | None = None) -> None:
        previous = self._stages.get(name, {})
        started = previous.get("startedAt") or time.time()
        self._stages[name] = {
            "status": status,
            "progress": round(progress, 3),
            "message": message,
            "startedAt": started,
            "seconds": round(time.time() - started, 1),
        }
        throttled = status == "running" and previous and time.time() - self._last_write < PROGRESS_INTERVAL
        if throttled:
            return
        self._last_write = time.time()
        with session_scope() as session:
            run, job = session.get(AnalysisRun, self.run_id), session.get(Job, self.job_id)
            run.stages = dict(self._stages)
            job.stage, job.progress = name, self._total_progress()

    def _total_progress(self) -> float:
        done = sum(
            weight * (self._stages[name]["progress"] if self._stages[name]["status"] == "running" else 1)
            for name, weight in STAGE_WEIGHT.items()
            if name in self._stages
        )
        return round(min(done, 1.0), 3)

    @property
    def is_degraded(self) -> bool:
        return any(stage["status"] == "degraded" for stage in self._stages.values())

    # --- Results ----------------------------------------------------------------------

    def result(self, name: str, payload: dict) -> None:
        with session_scope() as session:
            getattr(self, f"_store_{name}")(session, payload)

    def _put(self, session, name: str, payload) -> None:
        session.merge(Artifact(run_id=self.run_id, name=name, payload=plain(payload)))

    def _store_decode(self, session, payload: dict) -> None:
        self._put(session, "audio", payload["info"])
        project = session.get(Project, self.project_id)
        project.duration = payload["info"]["duration"]
        # From here the interface can already play the original and show partial results.
        project.active_run_id = self.run_id
        self._save_tracks(session, payload["tracks"])

    def _store_features(self, session, payload: dict) -> None:
        self._put(session, "signal", payload)

    def _store_beats(self, session, payload: dict) -> None:
        beats = payload.pop("beats")
        self._put(session, "beats", with_ids("beat-", beats))
        self._put(session, "beatMap", payload)

    def _store_separation(self, session, payload: dict) -> None:
        self._save_tracks(session, payload["tracks"], payload["activity"])
        self._put(session, "separation", {"reconstructionResidualDb": payload["reconstructionResidualDb"]})

    def _store_transcription(self, session, payload: dict) -> None:
        self._save_tracks(session, payload["tracks"])

    def _store_harmony(self, session, payload: dict) -> None:
        chords = with_ids("chord-", payload["chords"])
        for chord, numeral in zip(chords, payload["numerals"], strict=True):
            chord["numeral"] = numeral
        self._put(session, "chords", chords)
        self._put(session, "key", {"global": payload["key"], "local": payload["localKeys"]})

    def _store_structure(self, session, payload: dict) -> None:
        self._put(session, "sections", with_ids("section-", payload["sections"]))
        self._put(session, "events", with_ids("event-", payload["events"]))
        for track in session.scalars(select(Track).where(Track.run_id == self.run_id)):
            track.activity = plain(payload["activity"].get(track.key, {}))

    def _store_motifs(self, session, payload: dict) -> None:
        self._put(session, "motifs", payload["motifs"])
        for track in session.scalars(select(Track).where(Track.run_id == self.run_id)):
            track.roles = payload["roles"].get(track.key, [])

    def _store_summary(self, session, payload: dict) -> None:
        self._put(session, "summary", payload["summary"])
        session.get(AnalysisRun, self.run_id).manifest = {"models": plain(payload["manifest"])}

    def _save_tracks(self, session, tracks: list[TrackResult], activity: dict | None = None) -> None:
        existing = {t.key: t for t in session.scalars(select(Track).where(Track.run_id == self.run_id))}
        for result in tracks:
            track = existing.get(result.key)
            if track is None:
                track = Track(run_id=self.run_id, key=result.key, position=len(existing))
                session.add(track)
                existing[result.key] = track
            track.kind, track.label, track.source = result.kind, result.label, result.source
            track.instrument, track.audio_path, track.is_drum = result.instrument, result.audio_path, result.is_drum
            track.warnings = result.warnings
            if activity:
                track.activity = plain(activity.get(result.key, {}))
            transcriptions = result.alternatives or ({result.source: result.notes} if result.notes else {})
            track.note_sources = {source: len(notes) for source, notes in transcriptions.items()}
            track.active_source = next(iter(transcriptions), None)
            session.flush()
            session.execute(delete(Note).where(Note.track_id == track.id))
            session.add_all(
                Note(
                    track_id=track.id,
                    source=source,
                    start=float(n.start),
                    end=float(n.end),
                    pitch=int(n.pitch),
                    velocity=n.velocity,
                    confidence=n.confidence,
                )
                for source, notes in transcriptions.items()
                for n in notes
            )
