"""Research laboratory routes for the interface: sessions, hypotheses and the investigation log.

The mentor works through MCP tools; this is what the user sees and edits. Everything here is deletable by the user.
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..database import get_session
from ..schemas import Out
from ..studio import hypotheses, investigations, research

router = APIRouter(prefix="/research", tags=["research"])


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SessionCreate(Body):
    title: str = Field(min_length=1, max_length=200)
    learningGoal: str = Field("", max_length=2000)
    projectId: str | None = Field(None, pattern=r"^[0-9a-f-]{36}$")
    expected: dict[str, Any] | None = None
    questions: list[str] = Field([], max_length=10)
    perspectives: list[str] = Field([], max_length=10)


class SessionPatch(Body):
    title: str | None = Field(None, max_length=200)
    learningGoal: str | None = Field(None, max_length=2000)
    addQuestions: list[str] = Field([], max_length=10)
    addConclusions: list[str] = Field([], max_length=5)
    status: Literal["active", "finished"] | None = None


class AttachRequest(Body):
    projectId: str = Field(pattern=r"^[0-9a-f-]{36}$")


class ObservationRequest(Body):
    text: str = Field(min_length=1, max_length=1000)


class ReviewRequest(Body):
    reason: str = Field("", max_length=300)


class SessionOut(Out):
    id: str
    projectId: str | None
    title: str
    status: Literal["awaiting-recording", "active", "finished"]
    learningGoal: str
    expected: dict[str, Any]
    context: list[dict[str, Any]]
    questions: list[dict[str, Any]]
    perspectives: list[str]
    plan: list[dict[str, Any]]
    conclusions: list[dict[str, Any]]
    observations: list[dict[str, Any]]
    checkpoints: list[dict[str, Any]] = []
    hypotheses: list[dict[str, Any]] = []
    investigations: list[dict[str, Any]] = []
    updatedAt: str


class HypothesisOut(Out):
    id: str
    sessionId: str | None
    projectId: str | None
    question: str
    claim: str
    start: float | None
    end: float | None
    supporting: list[dict[str, Any]]
    contradicting: list[dict[str, Any]]
    pending: list[dict[str, Any]]
    alternatives: list[str]
    limitations: list[str]
    observations: list[dict[str, Any]]
    status: str
    statusLabel: str
    history: list[dict[str, Any]]


class InvestigationOut(Out):
    id: str
    projectId: str
    sessionId: str | None
    hypothesisId: str | None
    analyzer: str
    origin: str
    originLabel: str
    purpose: str
    status: str
    summary: dict[str, Any]
    createdAt: str


def _guard(call):
    try:
        return call()
    except (research.ResearchError, hypotheses.HypothesisError, investigations.InvestigationError) as error:
        raise HTTPException(422, str(error)) from error


@router.get("/sessions")
def list_sessions(projectId: str | None = None, status: str | None = None,
                  session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return research.list_sessions(session, projectId, status)


@router.post("/sessions", status_code=201)
def create_session(body: SessionCreate, session: Session = Depends(get_session)) -> SessionOut:
    created = _guard(lambda: research.create(session, body.title, body.learningGoal, "user", body.projectId,
                                             body.expected, None, body.questions, body.perspectives))
    return research.get(session, created["id"])


@router.get("/sessions/{session_id}")
def get_session_detail(session_id: str, session: Session = Depends(get_session)) -> SessionOut:
    return _guard(lambda: research.get(session, session_id))


@router.patch("/sessions/{session_id}")
def edit_session(session_id: str, body: SessionPatch, session: Session = Depends(get_session)) -> SessionOut:
    _guard(lambda: research.update(session, session_id, body.model_dump(exclude_none=True), "user"))
    return research.get(session, session_id)


@router.post("/sessions/{session_id}/attach")
def attach_session(session_id: str, body: AttachRequest, session: Session = Depends(get_session)) -> SessionOut:
    _guard(lambda: research.attach_project(session, session_id, body.projectId, "user"))
    return research.get(session, session_id)


@router.post("/sessions/{session_id}/observations")
def observe_session(session_id: str, body: ObservationRequest, session: Session = Depends(get_session)) -> SessionOut:
    _guard(lambda: research.add_observation(session, session_id, body.text, "user"))
    return research.get(session, session_id)


@router.delete("/sessions/{session_id}/checkpoints/{checkpoint_id}", status_code=204)
def delete_checkpoint(session_id: str, checkpoint_id: str, session: Session = Depends(get_session)) -> None:
    _guard(lambda: research.delete_checkpoint(session, session_id, checkpoint_id))


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str, session: Session = Depends(get_session)) -> None:
    _guard(lambda: research.delete(session, session_id))


@router.get("/hypotheses")
def list_hypotheses(projectId: str | None = None, sessionId: str | None = None,
                    session: Session = Depends(get_session)) -> list[HypothesisOut]:
    return hypotheses.list_for(session, projectId, sessionId)


@router.post("/hypotheses/{hypothesis_id}/observations")
def observe_hypothesis(hypothesis_id: str, body: ObservationRequest,
                       session: Session = Depends(get_session)) -> HypothesisOut:
    return _guard(lambda: hypotheses.add_observation(session, hypothesis_id, body.text, "user"))


@router.post("/hypotheses/{hypothesis_id}/review")
def review_hypothesis(hypothesis_id: str, body: ReviewRequest, session: Session = Depends(get_session)) -> HypothesisOut:
    """The user closes the loop: it needs at least one observation of theirs."""
    return _guard(lambda: hypotheses.update(session, hypothesis_id,
                                            {"status": "user-reviewed", "reason": body.reason}, "user"))


@router.delete("/hypotheses/{hypothesis_id}", status_code=204)
def delete_hypothesis(hypothesis_id: str, session: Session = Depends(get_session)) -> None:
    _guard(lambda: hypotheses.delete(session, hypothesis_id))


@router.get("/investigations")
def list_investigations(projectId: str, sessionId: str | None = None, hypothesisId: str | None = None,
                        session: Session = Depends(get_session)) -> list[InvestigationOut]:
    return investigations.list_for(session, projectId, sessionId, hypothesisId, 60)
