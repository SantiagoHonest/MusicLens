"""User decisions are only reachable through the authenticated local interface."""

import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_session
from ..models import Presentation, StudioRecord
from ..services import layers
from ..services.library import Song

router = APIRouter(prefix="/projects/{pid}/studio", tags=["studio"])


@router.get("")
def inbox(pid: str, session: Session = Depends(get_session)):
    song = Song(session, pid)
    requests = []
    for row in layers.records(session, pid, "audio"):
        d = row.payload
        if d["expires"] > time.time() and d["status"] == "pending" and d["run"] == song.run_id:
            requests.append(dict(id=row.key, **{k: d[k] for k in ("clientId", "trackKey", "start", "end")}))
    query = (
        select(
            Presentation.id,
            Presentation.title,
            Presentation.saved,
            Presentation.created_at,
            StudioRecord.payload,
            func.json_type(Presentation.payload, "$.region"),
            func.json_array_length(Presentation.payload, "$.sequence"),
        )
        .join(StudioRecord, StudioRecord.key == Presentation.id)
        .where(
            StudioRecord.project_id == pid,
            Presentation.project_id == pid,
            StudioRecord.kind == "inbox",
            StudioRecord.payload["status"].as_string() != "discarded",
        )
        .order_by(Presentation.created_at.desc())
        .limit(100)
    )
    scenes = [
        dict(
            id=key,
            title=title,
            saved=saved,
            createdAt=created,
            canListen=region == "object" and not sequence,
            stale=state["run"] != song.run_id,
            status=state["status"],
        )
        for key, title, saved, created, state, region, sequence in session.execute(query)
    ]
    return dict(audio=requests, scenes=scenes, layers=layers.summaries(song)["layers"])


class Decision(layers.Strict):
    status: Literal["approved", "denied", "delivered", "opened", "playing", "completed", "discarded", "error"]


@router.post("/state/{key}")
def decide(pid: str, key: str, body: Decision, session: Session = Depends(get_session)):
    audio = body.status in ("approved", "denied")
    row = session.get(StudioRecord, (pid, "audio" if audio else "inbox", key, 1))
    if not row or (audio and row.payload["status"] != "pending"):
        raise HTTPException(409, "Solicitud no disponible")
    if body.status != "delivered" or row.payload["status"] == "prepared":
        row.payload = dict(row.payload, status=body.status)
    return row.payload["status"]


class Accept(layers.Strict):
    indices: list[int] = Field(min_length=1, max_length=1000)


@router.get("/layers/{key}/{rev}")
def diff(pid: str, key: str, rev: int, session: Session = Depends(get_session)):
    try:
        song = Song(session, pid)
        data = layers.revision(song, key, rev)
        if layers.stale(song, data):
            raise ValueError("Requiere revisión")
        ops = [layers.Operation.model_validate(o) for o in data["operations"]]
        return dict(operations=data["operations"], changes=layers.compare(song, ops))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/layers/{key}/{rev}")
def accept(pid: str, key: str, rev: int, body: Accept, session: Session = Depends(get_session)):
    song = Song(session, pid)
    try:
        data = layers.revision(song, key)
        if layers.stale(song, data) or data["revision"] != rev:
            raise ValueError("La propuesta ha cambiado")
        indices = set(body.indices)
        if min(indices) < 0 or max(indices) >= len(data["operations"]):
            raise ValueError("Operación desconocida")
        draft = layers.Draft(
            title=data["title"],
            author="Usuario",
            parentLayerId=key,
            description=data["description"],
            limitations=data["limitations"],
            auditoryAccess=data["auditoryAccess"],
            methodology=f"Selección de la revisión {rev}",
            operations=[o for i, o in enumerate(data["operations"]) if i in indices],
        )
        return layers.save(song, draft, confirmed=True)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
