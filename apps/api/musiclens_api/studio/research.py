"""Research sessions: a persistent line of inquiry about a work, possibly started before any recording exists.

A session coordinates; it does not own. Scripts, presentations, experiments and learning sessions stay where they are
and are referenced by id in `links`. External `context` is stored apart from evidence and never reaches an analyzer.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Hypothesis, Investigation, Preference, Project, ResearchSession, new_id, now
from ..services import identity

STATUSES = ("awaiting-recording", "active", "finished")
CONTEXT_KINDS = ("user", "mentor-knowledge", "interview", "article", "documentation", "other")
LINK_KINDS = ("learningSessions", "scripts", "presentations", "experiments", "findings")
EXPECTED_FIELDS = ("work_title", "artist", "composer", "album", "year", "version", "authorship")
MAX_CHECKPOINTS = 30
LIMITS = {"context": 30, "questions": 30, "perspectives": 10, "plan": 20, "conclusions": 30}


# What the mentor's client can really perceive. MusicLens cannot verify it, so it is declared, never assumed.
AUDIO_ACCESS_KEY = "mentorAudioAccess"
AUDIO_ACCESS = {
    "unknown": "Sin declarar. Trata todo como descriptores de MusicLens y no digas que has escuchado la grabación.",
    "descriptors": "Solo recibes mediciones, transcripciones, eventos e imágenes de MusicLens. Interpretas evidencia, "
                   "no sonido: di «según el análisis», nunca «he oído».",
    "direct-audio": "El cliente declara que recibe el audio por otro canal. Aun así lo que MusicLens mide sigue siendo "
                    "evidencia; tu escucha es una observación tuya, no una medición.",
}


def get_audio_access(session: Session) -> dict:
    stored = session.get(Preference, AUDIO_ACCESS_KEY)
    value = stored.value if stored and isinstance(stored.value, dict) else {}
    access = value.get("access", "unknown")
    return {"access": access, "note": value.get("note", ""), "meaning": AUDIO_ACCESS[access]}


def set_audio_access(session: Session, access: str, note: str = "") -> dict:
    if access not in AUDIO_ACCESS:
        raise ResearchError(f"Acceso desconocido. Opciones: {', '.join(AUDIO_ACCESS)}.")
    session.merge(Preference(key=AUDIO_ACCESS_KEY, value={"access": access, "note": note.strip()[:300]}))
    session.flush()
    return get_audio_access(session)


class ResearchError(Exception):
    """Readable reason why a session change is not accepted."""


def _text(value: object, name: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ResearchError(f"«{name}» necesita texto.")
    if len(value) > limit:
        raise ResearchError(f"«{name}» admite {limit} caracteres como máximo.")
    return value.strip()


def _get(session: Session, session_id: str) -> ResearchSession:
    item = session.get(ResearchSession, session_id)
    if item is None:
        raise ResearchError("No existe esa sesión de investigación.")
    return item


def context_item(raw: dict, author: str) -> dict:
    """External information with its provenance. It is never evidence about the recording."""
    kind = raw.get("kind", "other")
    if kind not in CONTEXT_KINDS:
        raise ResearchError(f"Tipo de contexto desconocido. Usa: {', '.join(CONTEXT_KINDS)}.")
    return {"id": new_id(), "category": "external-context", "kind": kind, "text": _text(raw.get("text"), "text", 2000),
            "source": str(raw.get("source", ""))[:200], "limitations": str(raw.get("limitations", ""))[:300],
            "addedBy": author, "createdAt": now()}


def _add(item: ResearchSession, field: str, entries: list, make) -> None:
    current = list(getattr(item, field))
    for entry in entries:
        current.append(make(entry))
    if len(current) > LIMITS[field]:
        raise ResearchError(f"«{field}» admite {LIMITS[field]} elementos como máximo.")
    setattr(item, field, current)


def view(item: ResearchSession) -> dict:
    return {"id": item.id, "projectId": item.project_id, "title": item.title, "status": item.status,
            "learningGoal": item.learning_goal, "expected": item.expected, "context": item.context,
            "questions": item.questions, "perspectives": item.perspectives, "plan": item.plan,
            "conclusions": item.conclusions, "observations": item.observations, "checkpoints": item.checkpoints, "links": item.links, "author": item.author,
            "createdAt": item.created_at, "updatedAt": item.updated_at}


def create(session: Session, title: str, goal: str, author: str, project_id: str | None = None,
           expected: dict | None = None, context: list | None = None, questions: list | None = None,
           perspectives: list | None = None) -> dict:
    if project_id and session.get(Project, project_id) is None:
        raise ResearchError("No existe ese proyecto.")
    unknown = set(expected or {}) - set(EXPECTED_FIELDS)
    if unknown:
        raise ResearchError(f"Campos de identidad desconocidos: {', '.join(sorted(unknown))}.")
    item = ResearchSession(title=_text(title, "title", 200), learning_goal=goal.strip()[:2000], author=author,
                           project_id=project_id, status="active" if project_id else "awaiting-recording",
                           expected={k: identity.clean_value(k, v) for k, v in (expected or {}).items()},
                           context=[], questions=[], perspectives=[], plan=[], conclusions=[], observations=[], checkpoints=[], links={})
    _add(item, "context", context or [], lambda raw: context_item(raw, author))
    _add(item, "questions", questions or [], lambda text: {"id": new_id(), "text": _text(text, "question", 300)})
    _add(item, "perspectives", perspectives or [], lambda text: _text(text, "perspective", 80))
    session.add(item)
    session.flush()
    return view(item)


def update(session: Session, session_id: str, changes: dict, author: str) -> dict:
    """Apply any of: title, learningGoal, addContext, removeContext, addQuestions, perspectives, plan,
    addConclusions, status. Context is appended, never rewritten, so its provenance stays honest."""
    item = _get(session, session_id)
    if "title" in changes:
        item.title = _text(changes["title"], "title", 200)
    if "learningGoal" in changes:
        item.learning_goal = str(changes["learningGoal"]).strip()[:2000]
    _add(item, "context", changes.get("addContext") or [], lambda raw: context_item(raw, author))
    if changes.get("removeContext"):
        item.context = [c for c in item.context if c["id"] not in changes["removeContext"]]
    _add(item, "questions", changes.get("addQuestions") or [],
         lambda text: {"id": new_id(), "text": _text(text, "question", 300)})
    if "perspectives" in changes:
        item.perspectives = []
        _add(item, "perspectives", changes["perspectives"], lambda text: _text(text, "perspective", 80))
    if "plan" in changes:
        item.plan = []
        _add(item, "plan", changes["plan"], lambda text: {"id": new_id(), "text": _text(text, "plan", 300),
                                                          "done": False})
    _add(item, "conclusions", changes.get("addConclusions") or [],
         lambda text: {"id": new_id(), "text": _text(text, "conclusion", 600), "by": author, "at": now()})
    if "status" in changes:
        if changes["status"] not in STATUSES or (changes["status"] == "active" and not item.project_id):
            raise ResearchError("Estado no válido: una sesión sin grabación solo puede esperarla o terminar.")
        item.status = changes["status"]
    item.updated_at = now()
    session.flush()
    return view(item)


def attach_project(session: Session, session_id: str, project_id: str, by: str) -> dict:
    """Bind a recording to the session. The mentor's expected identity becomes proposals, never confirmed data."""
    item = _get(session, session_id)
    project = session.get(Project, project_id)
    if project is None:
        raise ResearchError("No existe ese proyecto.")
    if item.project_id and item.project_id != project_id:
        raise ResearchError("La sesión ya tiene otra grabación asociada. Crea una sesión nueva para este proyecto.")
    item.project_id, item.status, item.updated_at = project_id, "active" if item.status != "finished" else "finished", now()
    skipped = []
    for field, value in item.expected.items():
        try:
            identity.propose(session, project, field, value, "session-expected", f"Previsto al preparar «{item.title}»")
        except identity.IdentityError:
            skipped.append(field)  # already confirmed by the user: theirs wins
    session.flush()
    return {**view(item), "identityFieldsKept": skipped, "attachedBy": by}


def add_observation(session: Session, session_id: str, text: str, by: str) -> dict:
    item = _get(session, session_id)
    item.observations = [*item.observations, {"id": new_id(), "text": _text(text, "observation", 1000), "by": by,
                                              "at": now()}]
    item.updated_at = now()
    session.flush()
    return view(item)


def add_checkpoint(session: Session, session_id: str, data: dict, by: str) -> dict:
    """Keep where the study stands: what was learned, techniques already covered, what is open and what comes next."""
    item = _get(session, session_id)
    if len(item.checkpoints) >= MAX_CHECKPOINTS:
        raise ResearchError(f"Hay {MAX_CHECKPOINTS} puntos de control: borra alguno antes de guardar otro.")
    checkpoint = {"id": new_id(), "summary": _text(data.get("summary"), "summary", 800), "by": by, "at": now(),
                  **{key: [_text(v, key, 300) for v in data.get(key, [])[:10]]
                     for key in ("learned", "openQuestions", "creativeIdeas")},
                  "studiedTechniques": [str(t)[:60] for t in data.get("studiedTechniques", [])[:20]],
                  "nextStep": str(data.get("nextStep", "")).strip()[:300]}
    item.checkpoints = [*item.checkpoints, checkpoint]
    item.updated_at = now()
    session.flush()
    return checkpoint


def delete_checkpoint(session: Session, session_id: str, checkpoint_id: str) -> None:
    item = _get(session, session_id)
    if checkpoint_id not in {c["id"] for c in item.checkpoints}:
        raise ResearchError("No existe ese punto de control.")
    item.checkpoints = [c for c in item.checkpoints if c["id"] != checkpoint_id]
    item.updated_at = now()


def studied_techniques(session: Session, session_id: str) -> list[str]:
    """Techniques the user has already worked through in this session, from its checkpoints."""
    return sorted({t for c in _get(session, session_id).checkpoints for t in c.get("studiedTechniques", [])})


def link(session: Session, session_id: str, kind: str, item_id: str) -> None:
    if kind not in LINK_KINDS:
        raise ResearchError(f"Tipo de vínculo desconocido. Usa: {', '.join(LINK_KINDS)}.")
    item = _get(session, session_id)
    ids = list(item.links.get(kind, []))
    if item_id not in ids:
        item.links = {**item.links, kind: [*ids, item_id]}
        item.updated_at = now()


def get(session: Session, session_id: str) -> dict:
    """The session with what it has produced so far, in compact form."""
    item = _get(session, session_id)
    hypotheses = session.scalars(select(Hypothesis).where(Hypothesis.session_id == session_id))
    investigations = session.scalars(select(Investigation).where(Investigation.session_id == session_id)
                                     .order_by(Investigation.created_at.desc()).limit(30))
    return {**view(item),
            "hypotheses": [{"id": h.id, "claim": h.claim, "status": h.status, "start": h.start, "end": h.end}
                           for h in hypotheses],
            "investigations": [{"id": i.id, "analyzer": i.analyzer, "origin": i.origin, "purpose": i.purpose,
                                "status": i.status, "createdAt": i.created_at} for i in investigations]}


def list_sessions(session: Session, project_id: str | None = None, status: str | None = None) -> list[dict]:
    query = select(ResearchSession).order_by(ResearchSession.updated_at.desc())
    if project_id:
        query = query.where(ResearchSession.project_id == project_id)
    if status:
        query = query.where(ResearchSession.status == status)
    return [{k: v for k, v in view(s).items() if k in ("id", "projectId", "title", "status", "learningGoal",
                                                       "expected", "updatedAt")} for s in session.scalars(query)]


def delete(session: Session, session_id: str) -> None:
    """Remove the session and what only makes sense inside it. Projects and their analyses are untouched."""
    item = _get(session, session_id)
    for hypothesis in session.scalars(select(Hypothesis).where(Hypothesis.session_id == session_id)):
        session.delete(hypothesis)
    session.delete(item)
