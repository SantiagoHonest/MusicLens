"""Annotations, exercises, exports, preferences and capabilities."""

from __future__ import annotations

import platform
import tempfile
from pathlib import Path

import psutil
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from musiclens_engine import audio
from musiclens_engine.adapters.registry import ADAPTERS, create_adapters
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from ..config import get_settings
from ..database import get_session
from ..models import Annotation, Exercise, Job, Preference, now
from ..schemas import (
    AnnotationOut,
    AnnotationPatch,
    AnnotationRequest,
    CapabilitiesOut,
    DownloadRequest,
    ExerciseOut,
    ExercisePatch,
    ExerciseRequest,
    ExportRequest,
    JobOut,
    PreferencesPatch,
)
from ..services import exercises, exports, library, storage
from ..services.library import Song

router = APIRouter()
DEFAULT_PREFERENCES = {
    "mentorEnabled": True,
    "mentorModel": None,
    "mcpEnabled": True,
    "defaultProfile": "standard",
    # May the mentor make SynthMate play (transport.play, auditions, experiment previews)? Off until the person says so.
    "connectMentorPlayback": False,
}


# --- Annotations ------------------------------------------------------------------------


def annotation_view(item: Annotation) -> dict:
    return {
        "id": item.id,
        "projectId": item.project_id,
        "start": item.start,
        "end": item.end,
        "trackKey": item.track_key,
        "body": item.body,
        "author": item.author,
        "createdAt": item.created_at,
    }


def require(session: Session, model, item_id: str):
    item = session.get(model, item_id)
    if item is None:
        raise HTTPException(404, "El elemento ya no existe.")
    return item


@router.get("/annotations", tags=["annotations"])
def list_annotations(projectId: str, session: Session = Depends(get_session)) -> list[AnnotationOut]:
    rows = session.scalars(select(Annotation).where(Annotation.project_id == projectId).order_by(Annotation.start))
    return [annotation_view(row) for row in rows]


@router.post("/annotations", status_code=201, tags=["annotations"])
def create_annotation(request: AnnotationRequest, session: Session = Depends(get_session)) -> AnnotationOut:
    song = Song(session, request.projectId)
    if request.trackKey:
        song.track(request.trackKey)
    item = Annotation(
        project_id=request.projectId,
        start=request.start,
        end=request.end,
        track_key=request.trackKey,
        body=request.body,
    )
    session.add(item)
    session.flush()
    return annotation_view(item)


@router.patch("/annotations/{annotation_id}", tags=["annotations"])
def edit_annotation(
    annotation_id: str, request: AnnotationPatch, session: Session = Depends(get_session)
) -> AnnotationOut:
    item = require(session, Annotation, annotation_id)
    item.body, item.updated_at = request.body, now()
    return annotation_view(item)


@router.delete("/annotations/{annotation_id}", status_code=204, tags=["annotations"])
def delete_annotation(annotation_id: str, session: Session = Depends(get_session)) -> None:
    session.delete(require(session, Annotation, annotation_id))


# --- Exercises --------------------------------------------------------------------------


def exercise_view(item: Exercise) -> dict:
    return {
        "id": item.id,
        "projectId": item.project_id,
        "title": item.title,
        "objective": item.objective,
        "spec": item.spec,
        "done": item.done,
        "createdAt": item.created_at,
    }


@router.get("/exercises", tags=["exercises"])
def list_exercises(projectId: str | None = None, session: Session = Depends(get_session)) -> list[ExerciseOut]:
    query = select(Exercise).order_by(Exercise.created_at.desc())
    if projectId:
        query = query.where(Exercise.project_id == projectId)
    return [exercise_view(row) for row in session.scalars(query)]


@router.post("/exercises", status_code=201, tags=["exercises"])
def create_exercise(request: ExerciseRequest, session: Session = Depends(get_session)) -> ExerciseOut:
    song = Song(session, request.projectId)
    spec = exercises.create_spec(song, request.technique, request.start, request.end)
    item = Exercise(project_id=request.projectId, title=spec["title"], objective=spec["objective"], spec=spec)
    session.add(item)
    session.flush()
    return exercise_view(item)


@router.patch("/exercises/{exercise_id}", tags=["exercises"])
def edit_exercise(exercise_id: str, request: ExercisePatch, session: Session = Depends(get_session)) -> ExerciseOut:
    item = require(session, Exercise, exercise_id)
    item.done = request.done
    return exercise_view(item)


@router.delete("/exercises/{exercise_id}", status_code=204, tags=["exercises"])
def delete_exercise(exercise_id: str, session: Session = Depends(get_session)) -> None:
    session.delete(require(session, Exercise, exercise_id))


@router.get("/exercises/{exercise_id}/notes", tags=["exercises"])
def get_exercise_notes(exercise_id: str, session: Session = Depends(get_session)) -> list[dict]:
    """Notes for listening in the browser."""
    spec = require(session, Exercise, exercise_id).spec
    return [
        {"label": label, "role": layer["role"], "notes": [vars(note) for note in notes]}
        for layer, (label, _, _, notes) in zip(spec["layers"], exercises.spec_to_tracks(spec), strict=True)
    ]


@router.get("/exercises/{exercise_id}/midi", tags=["exercises"])
def get_exercise_midi(exercise_id: str, session: Session = Depends(get_session)) -> FileResponse:
    item = require(session, Exercise, exercise_id)
    return _temporary_file(
        f"{exports.file_stem(item.title)}.mid",
        lambda path: exercises.write_exercise_midi(item.spec, path),
        "audio/midi",
    )


# --- Exports ----------------------------------------------------------------------------


def _temporary_file(name: str, write, media_type: str) -> FileResponse:
    folder = tempfile.TemporaryDirectory(prefix="musiclens-export-")
    path = Path(folder.name) / name
    try:
        write(path)
    except ValueError as error:
        folder.cleanup()
        raise HTTPException(422, str(error)) from error
    return FileResponse(path, filename=name, media_type=media_type, background=BackgroundTask(folder.cleanup))


@router.post("/exports", tags=["exports"])
def export_project(request: ExportRequest, session: Session = Depends(get_session)):
    song = Song(session, request.projectId)
    name = exports.file_stem(song.project.title)
    if request.format == "midi":
        return _temporary_file(
            f"{name}.mid", lambda path: exports.export_midi(song, path, request.trackKeys), "audio/midi"
        )
    if request.format == "zip":
        return _temporary_file(
            f"{name}.zip", lambda path: exports.export_zip(song, path, request.includeAudio), "application/zip"
        )
    if request.format == "json":
        return JSONResponse(exports.export_json(song))
    return PlainTextResponse(exports.export_markdown(song), media_type="text/markdown; charset=utf-8")


# --- Preferences, capabilities, models --------------------------------------------------


def read_preferences(session: Session) -> dict:
    stored = {row.key: row.value for row in session.scalars(select(Preference))}
    return {**DEFAULT_PREFERENCES, **stored}


@router.get("/preferences", tags=["system"])
def get_preferences(session: Session = Depends(get_session)) -> dict:
    return read_preferences(session)


@router.patch("/preferences", tags=["system"])
def edit_preferences(request: PreferencesPatch, session: Session = Depends(get_session)) -> dict:
    for key, value in request.model_dump(exclude_unset=True).items():
        session.merge(Preference(key=key, value=value))
    session.flush()
    return read_preferences(session)


@router.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "app": "MusicLens"}


@router.get("/capabilities", tags=["system"])
def capabilities() -> CapabilitiesOut:
    settings = get_settings()
    adapters = create_adapters(settings.runners_dir, settings.models_dir)
    return {
        "platform": platform.platform(),
        "appleSilicon": platform.machine() == "arm64",
        "memoryGb": round(psutil.virtual_memory().total / 1e9, 1),
        "freeDiskMb": storage.free_megabytes(),
        "ffmpeg": Path(audio.ffmpeg_path()).exists(),
        "workerRunning": worker_running(),
        "models": [adapter.probe() for adapter in adapters.values()],
        "dataDir": str(settings.data_dir).replace(str(Path.home()), "~"),
        "limits": {"uploadMb": settings.max_upload_mb, "durationMinutes": settings.max_duration_minutes},
    }


def worker_running() -> bool:
    """The worker holds an exclusive lock while it is alive."""
    import fcntl

    try:
        with open(get_settings().data_dir / "worker.lock") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            return False
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True


@router.post("/models/{model_id}/download", status_code=202, tags=["system"])
def download_model(model_id: str, _request: DownloadRequest, session: Session = Depends(get_session)) -> JobOut:
    """The only operation that uses the internet. It requires explicit consent."""
    if model_id not in ADAPTERS:
        raise HTTPException(404, "Modelo desconocido.")
    pending = session.scalars(select(Job).where(Job.kind == "download", Job.status.in_(("queued", "running"))))
    for job in pending:
        if job.payload["model"] == model_id:
            return library.job_view(job)
    size = ADAPTERS[model_id].info.weights.size_bytes // 1_000_000 if ADAPTERS[model_id].info.weights else 0
    storage.require_space(size)
    job = Job(kind="download", payload={"model": model_id})
    session.add(job)
    session.flush()
    return library.job_view(job)
