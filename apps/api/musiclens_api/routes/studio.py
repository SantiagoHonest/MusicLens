"""Studio routes: catalog, analyzers, presentations, experiments, learning, findings and workspace state."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from ..database import get_session
from ..services.library import NotFound, Song
from ..services.ui_bus import bus
from ..studio import analyzers, catalog, learning, store
from ..studio.presentation import schema

router = APIRouter(tags=["studio"])


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalyzeRequest(Body):
    params: dict[str, Any] = {}


class FindingRequest(Body):
    kind: Literal["measurement", "detection", "inference", "interpretation", "correction"] = "interpretation"
    dimension: str | None = Field(None, max_length=40)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field("", max_length=6000)
    concept: str | None = Field(None, max_length=200)
    application: str | None = Field(None, max_length=4000)
    start: float | None = Field(None, ge=0)
    end: float | None = Field(None, ge=0)
    elements: list[str] = Field([], max_length=40)
    evidence: dict[str, Any] = {}
    confidence: Literal["alta", "media", "baja"] | None = None
    limitations: list[str] = Field([], max_length=20)
    visualization: str | None = Field(None, max_length=40)
    presentationId: str | None = Field(None, max_length=36)
    experimentId: str | None = Field(None, max_length=36)
    learningSessionId: str | None = Field(None, max_length=36)


class ExperimentRequest(Body):
    type: str = Field(max_length=40)
    params: dict[str, Any] = {}
    title: str | None = Field(None, max_length=200)
    saved: bool = True
    # Interface details kept with the snapshot (for example the history position or the A/B choice).
    state: dict[str, Any] = {}


class ExperimentPatch(Body):
    params: dict[str, Any] | None = None
    title: str | None = Field(None, max_length=200)
    saved: bool | None = None
    state: dict[str, Any] | None = None


class LearningStart(Body):
    pathId: str | None = Field(None, max_length=40)
    title: str | None = Field(None, max_length=200)
    objective: str = Field("", max_length=1500)


class LearningPatch(Body):
    current: int | None = Field(None, ge=0, le=200)
    completeStep: int | None = Field(None, ge=0, le=200)
    answer: str | None = Field(None, max_length=2000)
    finish: bool = False
    summary: str | None = Field(None, max_length=4000)


class PresentationSave(Body):
    presentation: dict[str, Any]
    saved: bool = True


def _song(session: Session, project_id: str) -> Song:
    try:
        return Song(session, project_id)
    except NotFound as error:
        raise HTTPException(404, str(error)) from error


def _guard(call, *args, **kwargs):
    """Map expected problems to readable HTTP errors."""
    try:
        return call(*args, **kwargs)
    except NotFound as error:
        raise HTTPException(404, str(error)) from error
    except (analyzers.AnalyzerError, store.StoreError, catalog.ParamError) as error:
        raise HTTPException(422, str(error)) from error


# --- Catalog and analyzers ------------------------------------------------------------------


@router.get("/studio/catalog")
def get_catalog() -> dict:
    return catalog.full_catalog()


@router.get("/studio/presentation-schema")
def get_presentation_schema() -> dict:
    return schema()


@router.get("/projects/{project_id}/analyses")
def list_analyses(project_id: str, session: Session = Depends(get_session)) -> list[dict]:
    song = _song(session, project_id)
    stages = song.run.stages if song.run else {}
    return [
        {**a.describe(), "status": stages.get(a.id, {}).get("status") if a.kind == "pipeline"
         else ("available" if song.run else "unavailable")}
        for a in analyzers.ANALYZERS.values()
    ]


@router.get("/projects/{project_id}/analyses/{analyzer_id}")
def get_analysis(
    project_id: str,
    analyzer_id: str,
    start: Annotated[float | None, Query(ge=0)] = None,
    end: Annotated[float | None, Query(ge=0)] = None,
    trackKey: Annotated[str | None, Query(max_length=80)] = None,
    motifId: Annotated[str | None, Query(max_length=120)] = None,
    time: Annotated[float | None, Query(ge=0)] = None,
    session: Session = Depends(get_session),
) -> dict:
    params = {"start": start, "end": end, "trackKey": trackKey, "motifId": motifId, "time": time}
    return _guard(analyzers.run_cached, _song(session, project_id), analyzer_id, params)


@router.post("/projects/{project_id}/analyses/{analyzer_id}")
def run_analysis(project_id: str, analyzer_id: str, request: AnalyzeRequest,
                 session: Session = Depends(get_session)) -> dict:
    return _guard(analyzers.run_cached, _song(session, project_id), analyzer_id, request.params)


# --- Presentations --------------------------------------------------------------------------


def _check(session: Session, payload: dict):
    try:
        return store.check_presentation(session, payload)
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()[:10]]
        raise HTTPException(422, "; ".join(problems)) from error
    except NotFound as error:
        raise HTTPException(404, str(error)) from error


@router.post("/presentations/validate")
def validate_presentation(payload: dict[str, Any], session: Session = Depends(get_session)) -> dict:
    try:
        presentation, errors, warnings = store.check_presentation(session, payload)
    except ValidationError as error:
        return {"valid": False, "errors": [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()[:10]],
                "warnings": []}
    return {"valid": not errors, "errors": errors, "warnings": warnings,
            "presentation": presentation.model_dump() if not errors else None}


@router.post("/presentations", status_code=201)
def save_presentation(request: PresentationSave, session: Session = Depends(get_session)) -> dict:
    presentation, errors, warnings = _check(session, request.presentation)
    if errors:
        raise HTTPException(422, "; ".join(errors))
    return {**store.store_presentation(session, presentation, "user", request.saved), "warnings": warnings}


@router.get("/projects/{project_id}/presentations")
def list_presentations(project_id: str, saved: bool = False, session: Session = Depends(get_session)) -> list[dict]:
    return store.list_presentations(session, project_id, saved)


@router.get("/presentations/{presentation_id}")
def get_presentation(presentation_id: str, session: Session = Depends(get_session)) -> dict:
    return _guard(store.get_presentation, session, presentation_id)


@router.post("/presentations/{presentation_id}/save")
def keep_presentation(presentation_id: str, session: Session = Depends(get_session)) -> dict:
    return _guard(store.save_existing_presentation, session, presentation_id)


@router.post("/presentations/{presentation_id}/presented", status_code=204)
def presentation_presented(presentation_id: str, session: Session = Depends(get_session)) -> None:
    store.mark_presented(session, presentation_id)


@router.delete("/presentations/{presentation_id}", status_code=204)
def delete_presentation(presentation_id: str, session: Session = Depends(get_session)) -> None:
    _guard(store.delete_presentation, session, presentation_id)


# --- Experiments ----------------------------------------------------------------------------


@router.get("/projects/{project_id}/experiments")
def list_experiments(project_id: str, session: Session = Depends(get_session)) -> list[dict]:
    return store.list_experiments(session, project_id)


@router.post("/projects/{project_id}/experiments", status_code=201)
def create_experiment(project_id: str, request: ExperimentRequest, session: Session = Depends(get_session)) -> dict:
    return _guard(store.save_experiment, session, project_id, request.type, request.params, request.title, "user",
                  request.saved, {"state": request.state})


@router.patch("/experiments/{experiment_id}")
def edit_experiment(experiment_id: str, request: ExperimentPatch, session: Session = Depends(get_session)) -> dict:
    extra = {"state": request.state} if request.state is not None else None
    return _guard(store.update_experiment, session, experiment_id, request.params, request.title, request.saved, extra)


@router.delete("/experiments/{experiment_id}", status_code=204)
def delete_experiment(experiment_id: str, session: Session = Depends(get_session)) -> None:
    _guard(store.delete_experiment, session, experiment_id)


# --- Learning -------------------------------------------------------------------------------


@router.get("/learning/paths")
def list_paths() -> list[dict]:
    return learning.list_paths()


@router.get("/projects/{project_id}/learning")
def list_learning(project_id: str, session: Session = Depends(get_session)) -> list[dict]:
    return store.list_sessions(session, project_id)


@router.post("/projects/{project_id}/learning", status_code=201)
def start_learning(project_id: str, request: LearningStart, session: Session = Depends(get_session)) -> dict:
    if request.pathId:
        return _guard(store.start_path, session, project_id, request.pathId)
    return _guard(store.create_session, session, project_id, request.title or "Sesión de estudio", request.objective,
                  "user")


@router.get("/learning/{session_id}")
def get_learning(session_id: str, session: Session = Depends(get_session)) -> dict:
    return _guard(store.get_session, session, session_id)


@router.patch("/learning/{session_id}")
def edit_learning(session_id: str, request: LearningPatch, session: Session = Depends(get_session)) -> dict:
    result = _guard(store.get_session, session, session_id)
    if request.completeStep is not None:
        result = _guard(store.complete_step, session, session_id, request.completeStep, request.answer)
    if request.current is not None:
        result = _guard(store.move_step, session, session_id, request.current)
    if request.finish:
        result = _guard(store.finish_session, session, session_id, request.summary)
    return result


# --- Findings (Learning Notebook) ------------------------------------------------------------


@router.get("/findings")
def list_findings(projectId: str | None = None, session: Session = Depends(get_session)) -> list[dict]:
    return store.list_findings(session, projectId)


@router.post("/projects/{project_id}/findings", status_code=201)
def save_finding(project_id: str, request: FindingRequest, session: Session = Depends(get_session)) -> dict:
    return _guard(store.save_finding, session, project_id, request.model_dump(), "user")


@router.delete("/findings/{finding_id}", status_code=204)
def delete_finding(finding_id: str, session: Session = Depends(get_session)) -> None:
    _guard(store.delete_finding, session, finding_id)


# --- Workspace state and command log ------------------------------------------------------------


@router.get("/projects/{project_id}/workspace")
def get_workspace(project_id: str, session: Session = Depends(get_session)) -> dict:
    return store.read_workspace(session, project_id)


@router.put("/projects/{project_id}/workspace")
def put_workspace(project_id: str, value: dict[str, Any], session: Session = Depends(get_session)) -> dict:
    if len(str(value)) > 60000:
        raise HTTPException(413, "Estado de workspace demasiado grande.")
    return _guard(store.write_workspace, session, project_id, value)


@router.get("/ui/commands", tags=["ui"])
def recent_commands(limit: int = Query(20, ge=1, le=200)) -> list[dict]:
    return bus.recent(limit)


@router.get("/ui/commands/{command_id}", tags=["ui"])
def command_status(command_id: str) -> dict:
    status = bus.status(command_id)
    if status is None:
        raise HTTPException(404, "Comando desconocido o ya olvidado.")
    return status
