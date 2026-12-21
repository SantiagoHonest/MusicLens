"""Library: import, list, edit and delete projects, and start analyses."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from musiclens_engine import audio, midi_io
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_session
from ..models import Project, new_id, now
from ..schemas import AnalysisRequest, IdentityOut, IdentityPatch, JobOut, Profile, ProjectOut, ProjectPatch
from ..services import identity, library, storage
from ..services.queueing import has_active_job, queue_analysis
from ..studio import research

router = APIRouter(prefix="/projects", tags=["projects"])


def require_project(session: Session, project_id: str) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "No existe ese proyecto.")
    return project


@router.post("/import", status_code=201)
def import_project(
    file: UploadFile = File(),
    title: str = Form("", max_length=300),
    artist: str = Form("", max_length=300),
    profile: Profile = Form("standard"),
    recorded: bool = Form(False),
    analyse: bool = Form(True),
    import_source: str = Form("", max_length=20),
    capture_integrity: str = Form("", max_length=20),
    research_session_id: str = Form("", max_length=36),
    session: Session = Depends(get_session),
) -> ProjectOut:
    """Validate and store the original untouched, then queue its analysis."""
    name = Path(file.filename or "").name[:300]
    extension = Path(name).suffix.lower()
    is_midi = extension in audio.SUPPORTED_MIDI
    if not is_midi and extension not in audio.SUPPORTED_AUDIO:
        raise HTTPException(415, "Formato no admitido. Usa MP3, WAV, FLAC, M4A o MIDI.")
    project_id = new_id()
    folder = storage.project_folder(project_id)
    folder.mkdir(parents=True)
    target = folder / f"original{extension}"
    try:
        digest = _store_upload(file, target)
        duration = _validate(target, is_midi)
        project = Project(
            id=project_id,
            title=title.strip() or Path(name).stem or "Sin título",
            artist=artist.strip() or None,
            source_type="midi" if is_midi else "recording" if recorded else "audio",
            original_name=name,
            original_file=target.name,
            audio_sha256=digest,
            duration=duration,
        )
        session.add(project)
        session.flush()
        identity.record_import(session, project, import_source or None, {"status": capture_integrity})
        _attach_research_session(session, project, research_session_id)
        if analyse:
            queue_analysis(session, project, profile, [])
        session.flush()
        return library.project_view(session, project)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _attach_research_session(session: Session, project: Project, research_session_id: str) -> None:
    """The user picked a session that was waiting for this recording. An unknown or taken session aborts the import."""
    if not research_session_id:
        return
    try:
        research.attach_project(session, research_session_id, project.id, "user")
    except research.ResearchError as error:
        raise HTTPException(422, str(error)) from error


def _store_upload(file: UploadFile, target: Path) -> str:
    """Copy to disk in blocks, enforcing the size limit, and return the SHA-256."""
    limit = get_settings().max_upload_mb * 1_000_000
    storage.require_space((file.size or 0) // 1_000_000)
    digest, written = hashlib.sha256(), 0
    partial = target.with_suffix(".partial")
    with open(partial, "wb") as output:
        while block := file.file.read(1 << 20):
            written += len(block)
            if written > limit:
                raise HTTPException(413, f"El archivo supera el límite de {get_settings().max_upload_mb} MB.")
            digest.update(block)
            output.write(block)
    if written == 0:
        raise HTTPException(422, "El archivo está vacío.")
    partial.replace(target)
    target.chmod(0o444)  # the original is never modified
    return digest.hexdigest()


def _validate(path: Path, is_midi: bool) -> float | None:
    try:
        duration = midi_io.read_midi(path)["duration"] if is_midi else audio.probe(path)["duration"]
    except (audio.AudioError, ValueError) as error:
        raise HTTPException(422, str(error)) from error
    limit = get_settings().max_duration_minutes
    if duration and duration > limit * 60:
        raise HTTPException(422, f"La grabación dura más de {limit} minutos, el máximo configurado.")
    return duration


@router.get("")
def get_projects(
    q: str = "",
    artist: str = "",
    status: str = "",
    tag: str = "",
    order: str = "recent",
    session: Session = Depends(get_session),
) -> list[ProjectOut]:
    return library.list_projects(session, q[:100], artist, status, tag, order)


@router.get("/{project_id}")
def get_project(project_id: str, session: Session = Depends(get_session)) -> ProjectOut:
    return library.project_view(session, require_project(session, project_id))


@router.post("/{project_id}/open", status_code=204)
def mark_opened(project_id: str, session: Session = Depends(get_session)) -> None:
    require_project(session, project_id).opened_at = now()


@router.patch("/{project_id}")
def edit_project(project_id: str, changes: ProjectPatch, session: Session = Depends(get_session)) -> ProjectOut:
    project = require_project(session, project_id)
    for field, value in changes.model_dump(exclude_unset=True).items():
        if field == "title" and value is None:
            continue
        setattr(project, field, (value or []) if field == "tags" else value)
    session.flush()
    return library.project_view(session, project)


@router.get("/{project_id}/identity")
def get_identity(project_id: str, session: Session = Depends(get_session)) -> IdentityOut:
    return identity.view(session, require_project(session, project_id))


@router.patch("/{project_id}/identity")
def edit_identity(project_id: str, changes: IdentityPatch, session: Session = Depends(get_session)) -> IdentityOut:
    """Descriptive metadata only. Analyses are untouched: nothing here is part of any cache key."""
    project = require_project(session, project_id)
    sent = changes.model_dump(exclude_unset=True)
    renamed = {"workTitle": "work_title", "references": "external_refs"}
    try:
        return identity.update(session, project, {renamed.get(key, key): value for key, value in sent.items()})
    except identity.IdentityError as error:
        raise HTTPException(422, str(error)) from error


@router.post("/{project_id}/identity/proposals/{proposal_id}/{decision}")
def resolve_identity_proposal(project_id: str, proposal_id: str, decision: str,
                              session: Session = Depends(get_session)) -> IdentityOut:
    if decision not in ("accept", "reject"):
        raise HTTPException(404, "Decisión desconocida.")
    project = require_project(session, project_id)
    try:
        return identity.resolve_proposal(session, project, proposal_id, decision == "accept")
    except identity.IdentityError as error:
        raise HTTPException(404, str(error)) from error


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, session: Session = Depends(get_session)) -> None:
    project = require_project(session, project_id)
    if has_active_job(session, project_id):
        raise HTTPException(409, "La canción se está analizando. Cancela el análisis antes de eliminarla.")
    storage.delete_project_files(session, project)
    session.delete(project)


@router.post("/{project_id}/analysis", status_code=202)
def start_analysis(project_id: str, request: AnalysisRequest, session: Session = Depends(get_session)) -> JobOut:
    """Re-analyse. Annotations and corrections are kept because they live outside the run."""
    project = require_project(session, project_id)
    if has_active_job(session, project_id):
        raise HTTPException(409, "Ya hay un análisis en curso para esta canción.")
    return library.job_view(queue_analysis(session, project, request.profile, list(request.stages)))
