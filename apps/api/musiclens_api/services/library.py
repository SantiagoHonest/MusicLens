"""Read access to projects and analysis results, with user corrections already applied."""

from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
from musiclens_engine import functions, rhythm
from musiclens_engine.types import Beat
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AnalysisRun, Artifact, Job, NativeProject, Note, Project, ProjectIdentity, Track
from . import identity, layers, overlay, storage

ROLE_LABELS = {
    "base": "Base",
    "colchon": "Colchón",
    "pulso": "Pulso",
    "melodia": "Melodía",
    "destellos": "Destellos",
    "tension": "Tensión",
    "teclas": "Teclas",
    "ritmo": "Ritmo",
}


class NotFound(Exception):
    """Message is safe to show to the user."""


class Song:
    """One project with its active run. Loads each piece at most once per request."""

    def __init__(self, session: Session, project_id: str):
        self.session = session
        self.project = session.get(Project, project_id)
        if self.project is None:
            raise NotFound("No existe ningún proyecto con ese identificador.")
        self.corrections = overlay.active_corrections(session, project_id)
        self.layer_spec = session.info.get("layers", "")
        try:
            self.operations = layers.resolve(self, self.layer_spec)
        except ValueError as error:
            raise NotFound(str(error)) from error
        self._artifacts: dict[str, object] = {}
        self._tracks: list[dict] | None = None

    @property
    def run_id(self) -> str | None:
        return self.project.active_run_id

    @property
    def run(self) -> AnalysisRun | None:
        return self.session.get(AnalysisRun, self.run_id) if self.run_id else None

    def artifact(self, name: str, default=None):
        if name not in self._artifacts:
            row = self.session.get(Artifact, (self.run_id, name)) if self.run_id else None
            self._artifacts[name] = row.payload if row else default
        value = self._artifacts[name]
        return default if value is None else value

    # --- Musical data -----------------------------------------------------------------

    def effective(self, domain, rows, key=None):
        try:
            return layers.apply(rows, self.operations, self.project.duration or 0, domain, key)
        except ValueError as error:
            raise NotFound(str(error)) from error

    def beats(self) -> list[dict]:
        return self.effective("beats", overlay.apply_to_beats(self.artifact("beats", []), self.corrections)[0])

    def beat_map(self) -> dict:
        """Tempo, metre and pulse verdict, recomputed when the user corrected the beats."""
        detected = self.artifact("beatMap", {"meterRegions": [], "tempo": None, "pulse": None, "source": None})
        beats, corrected = overlay.apply_to_beats(self.artifact("beats", []), self.corrections)
        changed = any(o.domain == "beats" for o in self.operations)
        if changed:
            beats = self.beats()
        if not corrected and not changed:
            return detected
        if len(beats) < 2:
            return {"meterRegions": [], "tempo": None, "pulse": None, "source": "studio"}
        objects = [Beat(b["time"], b["index"], b["downbeat"], b["confidence"]) for b in beats]
        regions = rhythm.infer_meter_regions(objects)
        return {
            **detected,
            "meterRegions": [{**region, "source": "studio" if changed else "user"} for region in regions],
            "tempo": rhythm.tempo_summary(np.array([b.time for b in objects])),
            "pulse": {**(detected["pulse"] or {}), "clear": True, "reason": None},
            "source": "studio" if changed else "user",
        }

    def global_key(self):
        base = self.artifact("key", {}).get("global")
        if not any(o.domain == "key" for o in self.operations):
            return base
        result = self.effective("key", [dict(base, id="global")] if base else [])
        return {"label": result[0]["label"], "ambiguous": True, "candidates": []} if result else None

    def chords(self) -> list[dict]:
        return self.effective("chords", overlay.apply_to_chords(self.artifact("chords", []), self.corrections))

    def sections(self) -> list[dict]:
        return self.effective("sections", overlay.apply_to_sections(self.artifact("sections", []), self.corrections))

    def events(self) -> list[dict]:
        return self.artifact("events", [])

    def motifs(self) -> list[dict]:
        if any(o.domain == "notes" for o in self.operations):
            proposals = [o for o in self.operations if o.domain == "motifs" and o.op == "add"]
            return layers.apply([], proposals, self.project.duration or 0, "motifs")
        return self.effective("motifs", self.artifact("motifs", []))

    def tracks(self) -> list[dict]:
        if self._tracks is None:
            rows = (
                self.session.scalars(select(Track).where(Track.run_id == self.run_id).order_by(Track.position))
                if self.run_id
                else []
            )
            tracks = [track_view(row) for row in rows]
            self._tracks = [overlay.apply_to_track(track, self.corrections) for track in self._with_functions(tracks)]
            self._tracks = self.effective("tracks", self._tracks)
            for track in self._tracks:
                if any(o.domain == "notes" and o.trackKey == track["key"] for o in self.operations):
                    track["activeSource"] = track["activeSource"] or "studio"
        return self._tracks

    def _with_functions(self, tracks: list[dict]) -> list[dict]:
        """Estimated functions and colour family. User corrections replace them later, in the overlay."""
        estimated = functions.estimate_functions(
            tracks, self.motifs(), self.artifact("sections", []), self.project.duration or 0
        )
        configured = self._native_functions()
        for track in tracks:
            track["functions"] = functions.with_native(configured.get(track["key"]), estimated.get(track["key"], []))
            track["family"] = functions.track_family(track, track["functions"])
            track["color"] = None
        return tracks

    def _native_functions(self) -> dict[str, str | None]:
        """Functions SynthMate configured per layer (only for native projects), from the analysed timeline."""
        if self.project.source_type != "synthmate":
            return {}
        frozen = storage.cache_folder(self.project.audio_sha256) / "native.json"
        if not frozen.is_file():
            return {}
        timeline = json.loads(frozen.read_text())
        return {track["key"]: track.get("function") for track in timeline["tracks"]}

    def track(self, key: str) -> dict:
        found = next((track for track in self.tracks() if track["key"] == key), None)
        if found is None:
            raise NotFound(f"No existe la pista «{key[:80]}».")
        return found

    def notes(self, track: dict, start: float = 0.0, end: float | None = None, source: str | None = None) -> list[dict]:
        """Notes that sound in the range. `source` selects one of the stored transcriptions."""
        chosen = source or track["activeSource"]
        rows = self.session.scalars(
            select(Note).where(Note.track_id == track["id"], Note.source == chosen).order_by(Note.start, Note.pitch)
        )
        notes = [note_view(row) for row in rows]
        # Alternatives are shown as detected; corrections belong to the active transcription.
        if source is None or source == track["activeSource"]:
            notes = overlay.apply_to_notes(notes, track["key"], self.corrections)
            notes = self.effective("notes", notes, track["key"])
        limit = float("inf") if end is None else end
        return [note for note in notes if note["end"] > start and note["start"] < limit]

    def features(self) -> dict[str, np.ndarray] | None:
        signal = self.artifact("signal")
        if not signal:
            return None
        path = storage.cache_folder(self.project.audio_sha256) / signal["featuresPath"]
        return load_features(str(path), path.stat().st_mtime) if path.exists() else None

    def onsets(self) -> np.ndarray:
        return np.array(self.artifact("signal", {}).get("onsets", []))

    def bar_at(self, time: float) -> int | None:
        """Bar number (from 1) at a time, or None when there are no reliable bars."""
        downbeats = [beat["time"] for beat in self.beats() if beat["downbeat"]]
        if not self.beat_map()["meterRegions"] or not downbeats or time < downbeats[0] - 0.05:
            return None
        return int(np.searchsorted(downbeats, time + 0.05))


@lru_cache(maxsize=4)
def load_features(path: str, _modified: float) -> dict[str, np.ndarray]:
    with np.load(path) as stored:
        return {name: stored[name] for name in stored.files}


# --- Views ------------------------------------------------------------------------------


def track_view(track: Track) -> dict:
    return {
        "id": track.id,
        "key": track.key,
        "position": track.position,
        "kind": track.kind,
        "label": track.label,
        "source": track.source,
        "instrument": track.instrument,
        "hasAudio": track.audio_path is not None,
        "isDrum": track.is_drum,
        "warnings": track.warnings,
        "roles": track.roles,
        "activity": track.activity,
        "noteSources": track.note_sources,
        "activeSource": track.active_source,
        "corrected": False,
    }


def note_view(note: Note) -> dict:
    return {
        "id": str(note.id),
        "start": round(note.start, 4),
        "end": round(note.end, 4),
        "pitch": note.pitch,
        "velocity": note.velocity,
        "confidence": note.confidence,
        "source": note.source,
    }


def job_view(job: Job) -> dict:
    return {
        "id": job.id,
        "kind": job.kind,
        "projectId": job.project_id,
        "runId": job.run_id,
        "status": job.status,
        "stage": job.stage,
        "progress": job.progress,
        "message": job.message,
        "peakRssMb": job.peak_rss_mb,
        "model": job.payload.get("model"),
        "createdAt": job.created_at,
        "startedAt": job.started_at,
        "finishedAt": job.finished_at,
    }


def project_view(session: Session, project: Project) -> dict:
    latest = session.scalar(select(Job).where(Job.project_id == project.id).order_by(Job.created_at.desc()).limit(1))
    run = session.get(AnalysisRun, project.active_run_id) if project.active_run_id else None
    stored = session.get(Artifact, (run.id, "sections")) if run else None
    sections = (
        overlay.apply_to_sections(stored.payload, overlay.active_corrections(session, project.id)) if stored else []
    )
    work = session.get(ProjectIdentity, project.id)
    return {
        "form": [{"label": s["label"], "start": s["start"], "end": s["end"]} for s in sections],
        "id": project.id,
        "title": project.title,
        "displayTitle": identity.display_title(project, work),
        "workTitle": work.work_title if work else None,
        "pendingProposals": len(work.proposals) if work else 0,
        "artist": project.artist,
        "tags": project.tags,
        "sourceType": project.source_type,
        "originalName": project.original_name,
        "duration": project.duration,
        "createdAt": project.created_at,
        "openedAt": project.opened_at,
        "analysisStatus": project.analysis_status,
        "activeRunId": project.active_run_id,
        "profile": run.profile if run else None,
        "stages": run.stages if run else {},
        "latestJob": job_view(latest) if latest else None,
        "native": native_view(session, project),
    }


def native_view(session: Session, project: Project) -> dict | None:
    """For projects that come from an instrument: which revision exists and which one the analysis describes."""
    if project.source_type != "synthmate":
        return None
    item = session.scalar(select(NativeProject).where(NativeProject.project_id == project.id))
    if item is None:
        return None
    return {
        "source": item.source,
        "nativeId": item.native_id,
        "latestRevision": item.latest_revision,
        "analysedRevision": item.analysed_revision,
        "updatedAt": item.updated_at,
    }


def list_projects(
    session: Session, query: str = "", artist: str = "", status: str = "", tag: str = "", order: str = "recent"
) -> list[dict]:
    statement = select(Project)
    if query:
        pattern = f"%{query.lower()}%"
        by_work_title = select(ProjectIdentity.project_id).where(
            func.lower(func.coalesce(ProjectIdentity.work_title, "")).like(pattern)
        )
        statement = statement.where(
            func.lower(Project.title).like(pattern)
            | func.lower(func.coalesce(Project.artist, "")).like(pattern)
            | Project.id.in_(by_work_title)
        )
    if artist:
        statement = statement.where(Project.artist == artist)
    if status:
        statement = statement.where(Project.analysis_status == status)
    columns = {
        "recent": func.coalesce(Project.opened_at, Project.created_at).desc(),
        "title": func.lower(Project.title),
        "artist": func.lower(func.coalesce(Project.artist, "~")),
        "duration": Project.duration.desc(),
        "created": Project.created_at.desc(),
    }
    projects = session.scalars(statement.order_by(columns.get(order, columns["recent"])))
    return [project_view(session, p) for p in projects if not tag or tag in p.tags]
