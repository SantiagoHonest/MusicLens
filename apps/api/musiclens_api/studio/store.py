"""Persistence of the studio: findings (Learning Notebook), presentations, experiments, learning sessions and the
workspace of each project. Shared by the REST routes, the MCP tools and the learning engine.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Experiment, Finding, LearningSession, Preference, Presentation, now
from ..services.library import NotFound, Song
from . import catalog, learning
from .presentation import AnalysisPresentation, validate

FINDING_KINDS = ("measurement", "detection", "inference", "interpretation", "correction")


class StoreError(Exception):
    """Readable reason why an item cannot be saved."""


def _get(session: Session, model, item_id: str, project_id: str | None = None):
    item = session.get(model, item_id)
    if item is None or (project_id and item.project_id != project_id):
        raise NotFound("No existe ese elemento.")
    return item


# --- Findings -----------------------------------------------------------------------------


def finding_view(item: Finding) -> dict:
    return {
        "id": item.id, "projectId": item.project_id, "kind": item.kind, "dimension": item.dimension,
        "title": item.title, "body": item.body, "concept": item.concept, "application": item.application,
        "start": item.start, "end": item.end, "elements": item.elements, "evidence": item.evidence,
        "confidence": item.confidence, "limitations": item.limitations, "visualization": item.visualization,
        "presentationId": item.presentation_id, "experimentId": item.experiment_id,
        "learningSessionId": item.learning_session_id, "author": item.author, "createdAt": item.created_at,
    }


def save_finding(session: Session, project_id: str, data: dict, author: str) -> dict:
    song = Song(session, project_id)
    # The analysis and correction state it was written against: reopened later, the UI can say it is historical.
    context = {"runId": song.project.active_run_id, "corrections": len(song.corrections)}
    data = {**data, "evidence": {**(data.get("evidence") or {}), "context": context}}
    if data.get("kind", "interpretation") not in FINDING_KINDS:
        raise StoreError("Tipo de hallazgo no válido.")
    if data.get("visualization") and data["visualization"] not in catalog.VISUALIZATIONS:
        raise StoreError("Visualización desconocida.")
    item = Finding(
        project_id=project_id, kind=data.get("kind", "interpretation"), dimension=data.get("dimension"),
        title=data["title"], body=data.get("body", ""), concept=data.get("concept"),
        application=data.get("application"), start=data.get("start"), end=data.get("end"),
        elements=data.get("elements", []), evidence=data.get("evidence", {}), confidence=data.get("confidence"),
        limitations=data.get("limitations", []), visualization=data.get("visualization"),
        presentation_id=data.get("presentationId"), experiment_id=data.get("experimentId"),
        learning_session_id=data.get("learningSessionId"), author=author,
    )
    session.add(item)
    session.flush()
    return finding_view(item)


def list_findings(session: Session, project_id: str | None = None) -> list[dict]:
    query = select(Finding).order_by(Finding.created_at.desc())
    if project_id:
        query = query.where(Finding.project_id == project_id)
    return [finding_view(f) for f in session.scalars(query)]


def delete_finding(session: Session, finding_id: str) -> None:
    session.delete(_get(session, Finding, finding_id))


# --- Presentations ------------------------------------------------------------------------


def presentation_view(item: Presentation) -> dict:
    return {"id": item.id, "projectId": item.project_id, "title": item.title, "author": item.author,
            "saved": item.saved, "presentedAt": item.presented_at, "createdAt": item.created_at,
            "presentation": item.payload}


def check_presentation(session: Session, payload: dict) -> tuple[AnalysisPresentation, list[str], list[str]]:
    presentation = AnalysisPresentation.model_validate(payload)
    song = Song(session, presentation.projectId)
    errors, warnings = validate(song, presentation)
    return presentation, errors, warnings


def store_presentation(session: Session, presentation: AnalysisPresentation, author: str, saved: bool) -> dict:
    item = Presentation(project_id=presentation.projectId, title=presentation.title, payload={}, author=author,
                        saved=saved)
    session.add(item)
    session.flush()
    presentation.id = item.id
    item.payload = presentation.model_dump()
    session.flush()
    return presentation_view(item)


def mark_presented(session: Session, presentation_id: str) -> None:
    item = session.get(Presentation, presentation_id)
    if item:
        item.presented_at = now()


def list_presentations(session: Session, project_id: str, saved_only: bool = False) -> list[dict]:
    query = select(Presentation).where(Presentation.project_id == project_id)
    if saved_only:
        query = query.where(Presentation.saved.is_(True))
    return [presentation_view(p) for p in session.scalars(query.order_by(Presentation.created_at.desc()).limit(100))]


def get_presentation(session: Session, presentation_id: str) -> dict:
    return presentation_view(_get(session, Presentation, presentation_id))


def save_existing_presentation(session: Session, presentation_id: str, title: str | None = None) -> dict:
    item = _get(session, Presentation, presentation_id)
    item.saved = True
    if title:
        item.title = title[:200]
    return presentation_view(item)


def delete_presentation(session: Session, presentation_id: str) -> None:
    session.delete(_get(session, Presentation, presentation_id))


# --- Experiments ----------------------------------------------------------------------------


def experiment_view(item: Experiment) -> dict:
    return {"id": item.id, "projectId": item.project_id, "type": item.type, "title": item.title,
            "config": item.config, "saved": item.saved, "author": item.author, "createdAt": item.created_at,
            "updatedAt": item.updated_at}


def clean_experiment(session: Session, project_id: str, kind: str, params: dict) -> dict:
    spec = catalog.EXPERIMENT_TYPES.get(kind)
    if spec is None:
        raise StoreError(f"Tipo de experimento desconocido: {kind[:40]}.")
    from .presentation import song_context

    try:
        return catalog.validate_params(spec["params"], params, song_context(Song(session, project_id)))
    except catalog.ParamError as error:
        raise StoreError(str(error)) from error


def save_experiment(session: Session, project_id: str, kind: str, params: dict, title: str | None, author: str,
                    saved: bool = True, extra: dict | None = None) -> dict:
    clean = clean_experiment(session, project_id, kind, params)
    item = Experiment(project_id=project_id, type=kind, title=(title or catalog.EXPERIMENT_TYPES[kind]["label"])[:200],
                      config={"params": clean, **(extra or {})}, saved=saved, author=author)
    session.add(item)
    session.flush()
    return experiment_view(item)


def update_experiment(session: Session, experiment_id: str, params: dict | None, title: str | None,
                      saved: bool | None, extra: dict | None = None) -> dict:
    item = _get(session, Experiment, experiment_id)
    config = dict(item.config)
    if params is not None:
        config["params"] = clean_experiment(session, item.project_id, item.type, params)
    if extra:
        config.update({k: v for k, v in extra.items() if k != "params"})
    item.config = config
    if title:
        item.title = title[:200]
    if saved is not None:
        item.saved = saved
    item.updated_at = now()
    return experiment_view(item)


def list_experiments(session: Session, project_id: str) -> list[dict]:
    query = select(Experiment).where(Experiment.project_id == project_id).order_by(Experiment.updated_at.desc())
    return [experiment_view(e) for e in session.scalars(query)]


def get_experiment(session: Session, experiment_id: str) -> dict:
    return experiment_view(_get(session, Experiment, experiment_id))


def delete_experiment(session: Session, experiment_id: str) -> None:
    session.delete(_get(session, Experiment, experiment_id))


# --- Learning sessions ----------------------------------------------------------------------


def learning_view(item: LearningSession) -> dict:
    return {"id": item.id, "projectId": item.project_id, "pathId": item.path_id, "title": item.title,
            "objective": item.objective, "steps": item.steps, "current": item.current, "status": item.status,
            "summary": item.summary, "author": item.author, "createdAt": item.created_at,
            "updatedAt": item.updated_at}


def start_path(session: Session, project_id: str, path_id: str, author: str = "user") -> dict:
    built = learning.build_path(Song(session, project_id), path_id)
    item = LearningSession(project_id=project_id, path_id=path_id, title=built["title"],
                           objective=built["objective"], steps=built["steps"], author=author)
    session.add(item)
    session.flush()
    return learning_view(item)


def create_session(session: Session, project_id: str, title: str, objective: str, author: str) -> dict:
    Song(session, project_id)
    item = LearningSession(project_id=project_id, title=title[:200], objective=objective, steps=[], author=author)
    session.add(item)
    session.flush()
    return learning_view(item)


def add_step(session: Session, session_id: str, presentation: AnalysisPresentation, phase: str, prompt: str,
             completion: str = "viewed") -> dict:
    item = _get(session, LearningSession, session_id)
    if item.status != "active":
        raise StoreError("La sesión ya está terminada.")
    if phase not in learning.PHASES:
        raise StoreError(f"Fase desconocida. Usa: {', '.join(learning.PHASES)}.")
    steps = list(item.steps)
    steps.append({"index": len(steps), "phase": phase, "title": learning.PHASES[phase], "prompt": prompt[:600],
                  "completion": completion, "done": False, "answer": None, "pathId": item.path_id,
                  "presentation": presentation.model_dump()})
    item.steps = steps
    item.updated_at = now()
    return learning_view(item)


def move_step(session: Session, session_id: str, target: int | None = None, delta: int = 0) -> dict:
    item = _get(session, LearningSession, session_id)
    if not item.steps:
        raise StoreError("La sesión no tiene pasos.")
    index = item.current + delta if target is None else target
    item.current = max(0, min(len(item.steps) - 1, index))
    item.updated_at = now()
    return learning_view(item)


def complete_step(session: Session, session_id: str, index: int, answer: str | None) -> dict:
    item = _get(session, LearningSession, session_id)
    steps = list(item.steps)
    if not 0 <= index < len(steps):
        raise StoreError("Ese paso no existe.")
    steps[index] = {**steps[index], "done": True, "answer": (answer or None) and answer[:2000]}
    item.steps = steps
    item.updated_at = now()
    return learning_view(item)


def finish_session(session: Session, session_id: str, summary: str | None) -> dict:
    item = _get(session, LearningSession, session_id)
    item.status = "finished"
    item.summary = summary[:4000] if summary else None
    item.updated_at = now()
    return learning_view(item)


def list_sessions(session: Session, project_id: str) -> list[dict]:
    query = select(LearningSession).where(LearningSession.project_id == project_id)
    return [learning_view(s) for s in session.scalars(query.order_by(LearningSession.updated_at.desc()))]


def get_session(session: Session, session_id: str) -> dict:
    return learning_view(_get(session, LearningSession, session_id))


# --- Workspace per project -------------------------------------------------------------------


def workspace_key(project_id: str) -> str:
    return f"workspace:{project_id}"


def read_workspace(session: Session, project_id: str) -> dict:
    row = session.get(Preference, workspace_key(project_id))
    return row.value if row and isinstance(row.value, dict) else {}


def write_workspace(session: Session, project_id: str, value: dict) -> dict:
    Song(session, project_id)
    session.merge(Preference(key=workspace_key(project_id), value=value))
    return value
