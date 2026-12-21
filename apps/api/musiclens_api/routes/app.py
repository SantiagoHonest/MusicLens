"""Which code is running and how to refresh it with the latest changes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..services import app_update

router = APIRouter(prefix="/app", tags=["system"])


class AppStateOut(BaseModel):
    bootId: str
    managed: bool
    branch: str
    commit: str
    dirty: bool
    needsBuild: bool
    needsRestart: bool
    updateAvailable: bool


@router.get("", response_model=AppStateOut)
def app_state() -> AppStateOut:
    needs_build, needs_restart = app_update.needs_build(), app_update.needs_restart()
    return AppStateOut(
        bootId=app_update.BOOT_ID,
        managed=app_update.is_managed(),
        needsBuild=needs_build,
        needsRestart=needs_restart,
        updateAvailable=needs_build or needs_restart,
        **app_update.repository_state(),
    )


@router.post("/update", status_code=202)
def update_app() -> dict:
    """Ask the launcher to rebuild the interface if needed and restart the services."""
    if not app_update.is_managed():
        raise HTTPException(409, "Solo se puede actualizar desde el icono de MusicLens. Reinicia con «make start».")
    app_update.request_update()
    return {"accepted": True}
