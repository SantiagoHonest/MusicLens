"""Pedagogy routes: techniques, Composition Insights with user feedback, and saving an insight to the notebook.
Story and Relationships are analyzers: they are read through /projects/{id}/analyses/{story|relationships}."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..database import get_session
from ..services.library import NotFound, Song
from ..studio import analyzers, insights, listening_script, listening_store, store, techniques

router = APIRouter(tags=["pedagogy"])


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FeedbackRequest(Body):
    status: Literal["confirmed", "rejected", "unsure"] | None = None
    title: str | None = Field(None, max_length=200)
    note: str | None = Field(None, max_length=2000)


class ScriptRequest(Body):
    preset: Literal["enjoy", "layers", "development", "ear"] | None = None
    focus: str | None = Field(None, max_length=40)
    style: Literal["inmersiva", "acompanada", "entrenamiento"] | None = None
    density: Literal["esencial", "equilibrada", "detallada"] | None = None
    title: str | None = Field(None, max_length=200)


class ScriptUpdate(Body):
    title: str | None = Field(None, max_length=200)
    cues: list[dict] | None = Field(None, max_length=60)
    state: dict | None = None


class SaveInsightRequest(Body):
    application: str | None = Field(None, max_length=4000)
    reflection: str | None = Field(None, max_length=4000)


def _song(session: Session, project_id: str) -> Song:
    try:
        return Song(session, project_id)
    except NotFound as error:
        raise HTTPException(404, str(error)) from error


def _guard(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except NotFound as error:
        raise HTTPException(404, str(error)) from error
    except (analyzers.AnalyzerError, store.StoreError) as error:
        raise HTTPException(422, str(error)) from error


@router.get("/studio/techniques")
def get_techniques() -> dict:
    return techniques.catalog()


@router.get("/projects/{project_id}/insights")
def list_insights(project_id: str, technique: str | None = Query(None, max_length=60),
                  start: float | None = Query(None, ge=0), end: float | None = Query(None, ge=0),
                  includeRejected: bool = False, session: Session = Depends(get_session)) -> dict:
    return _guard(insights.read, _song(session, project_id), technique, start, end, includeRejected)


@router.patch("/projects/{project_id}/insights/{insight_id}")
def update_insight(project_id: str, insight_id: str, request: FeedbackRequest,
                   session: Session = Depends(get_session)) -> dict:
    song = _song(session, project_id)
    return _guard(insights.save_feedback, song, insight_id[:40], request.status, request.title, request.note)


@router.post("/projects/{project_id}/insights/{insight_id}/save", status_code=201)
def save_insight(project_id: str, insight_id: str, request: SaveInsightRequest,
                 session: Session = Depends(get_session)) -> dict:
    song = _song(session, project_id)
    item = _guard(insights.find_one, song, insight_id[:40])
    data = insights.to_finding_data(item, request.application, request.reflection)
    return _guard(store.save_finding, session, project_id, data, "user")


# --- Listening scripts (Listening Companion) --------------------------------------------------------


@router.get("/studio/listening-presets")
def listening_presets() -> dict:
    return {"presets": listening_script.PRESETS, "focuses": list(listening_script.FOCUSES),
            "styles": list(listening_script.STYLES), "densities": list(listening_script.DENSITIES)}


@router.get("/projects/{project_id}/listening-scripts")
def list_scripts(project_id: str, session: Session = Depends(get_session)) -> list[dict]:
    _song(session, project_id)
    return _guard(listening_store.list_scripts, session, project_id)


@router.post("/projects/{project_id}/listening-scripts", status_code=201)
def create_script(project_id: str, request: ScriptRequest, session: Session = Depends(get_session)) -> dict:
    _song(session, project_id)
    return _guard(listening_store.create, session, project_id, request.preset, request.focus, request.style,
                  request.density, request.title)


@router.get("/listening-scripts/{script_id}")
def get_script(script_id: str, session: Session = Depends(get_session)) -> dict:
    return _guard(listening_store.get, session, script_id)


@router.patch("/listening-scripts/{script_id}")
def update_script(script_id: str, request: ScriptUpdate, session: Session = Depends(get_session)) -> dict:
    if request.state is not None and len(str(request.state)) > 20000:
        raise HTTPException(413, "Estado del guion demasiado grande.")
    return _guard(listening_store.update, session, script_id, request.title, request.cues, request.state)


@router.post("/listening-scripts/{script_id}/regenerate")
def regenerate_script(script_id: str, session: Session = Depends(get_session)) -> dict:
    return _guard(listening_store.regenerate, session, script_id)


@router.delete("/listening-scripts/{script_id}", status_code=204)
def delete_script(script_id: str, session: Session = Depends(get_session)) -> None:
    _guard(listening_store.delete, session, script_id)
