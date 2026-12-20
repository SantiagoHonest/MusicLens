"""Files on disk. Every path is built from validated ids, never from user text."""

from __future__ import annotations

import os
import shutil
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Project


class StorageError(Exception):
    """Message is safe to show to the user."""


def project_folder(project_id: str) -> Path:
    return get_settings().projects_dir / str(uuid.UUID(project_id))


def cache_folder(audio_sha256: str) -> Path:
    """Results are cached per audio content, so re-importing the same file reuses them."""
    return get_settings().cache_dir / audio_sha256[:32]


def original_path(project: Project) -> Path:
    return project_folder(project.id) / project.original_file


def audio_path(project: Project, relative: str) -> Path:
    """Resolve a stored audio path and refuse anything outside the cache folder."""
    folder = cache_folder(project.audio_sha256).resolve()
    path = (folder / relative).resolve()
    if not path.is_relative_to(folder) or not path.is_file():
        raise StorageError("El audio de esta pista no está disponible. Vuelve a analizar la canción.")
    return path


def free_megabytes() -> int:
    return shutil.disk_usage(get_settings().data_dir).free // 1_000_000


def require_space(needed_megabytes: int) -> None:
    free = free_megabytes()
    if free < needed_megabytes + get_settings().min_free_disk_mb:
        raise StorageError(f"Espacio insuficiente: hacen falta unos {needed_megabytes} MB y quedan {free} MB libres.")


def delete_project_files(session: Session, project: Project) -> None:
    """Remove the project folder, and the cache when no other project uses the same audio."""
    shutil.rmtree(project_folder(project.id), ignore_errors=True)
    shared = session.scalar(
        select(Project.id).where(Project.audio_sha256 == project.audio_sha256, Project.id != project.id)
    )
    if not shared:
        shutil.rmtree(cache_folder(project.audio_sha256), ignore_errors=True)


def access_token() -> str:
    """Random token for mutating requests, readable only by the current user."""
    path = get_settings().data_dir / "token"
    if not path.exists():
        get_settings().create_folders()
        temporary = path.with_suffix(f".{os.getpid()}")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w") as handle:
            handle.write(uuid.uuid4().hex + uuid.uuid4().hex)
        try:
            os.link(temporary, path)  # fails if another process created it first
        except FileExistsError:
            pass
        temporary.unlink()
    return path.read_text().strip()
