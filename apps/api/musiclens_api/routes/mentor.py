"""Mentor sessions, interface bus and tool calls."""

from __future__ import annotations

import asyncio
import json
from functools import partial

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..database import get_session, session_scope
from ..models import MentorMessage, MentorSession
from ..schemas import MessageRequest, SessionRequest, ToolRequest, UiAck, UiState
from ..services import mentor
from ..services.library import Song
from ..services.ui_bus import bus
from ..tools import ToolContext, ToolError, call_tool
from .jobs import STREAM_HEADERS
from .workbench import read_preferences, require

router = APIRouter()


# --- Tools ------------------------------------------------------------------------------


async def execute_tool(name: str, arguments: dict, force: dict | None = None) -> dict:
    """Run a tool in a thread; interface commands hop back to this event loop."""
    loop = asyncio.get_running_loop()

    def send_ui(project_id: str, action: str, values: dict) -> dict:
        return asyncio.run_coroutine_threadsafe(bus.send(project_id, action, values), loop).result()

    async def read_state(project_id: str | None) -> dict:
        return bus.state(project_id)

    def get_state(project_id: str | None) -> dict:
        return asyncio.run_coroutine_threadsafe(read_state(project_id), loop).result()

    def run_async(coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result()

    def run() -> dict:
        with session_scope() as session:
            context = ToolContext(session, send_ui, get_state, bus.status, run_async)
            return call_tool(context, name, {**arguments, **(force or {})})

    return await run_in_threadpool(run)


@router.post("/tools/{name}", tags=["tools"])
async def run_tool(name: str, request: ToolRequest) -> dict:
    try:
        return await execute_tool(name, request.arguments)
    except ToolError as error:
        raise HTTPException(422, str(error)) from error


# --- Interface bus ----------------------------------------------------------------------


@router.put("/ui/{session_id}", status_code=204, tags=["ui"])
async def update_ui_state(session_id: str, state: UiState) -> None:
    bus.update(session_id[:64], state.model_dump())


@router.get("/ui/{session_id}/commands", tags=["ui"])
async def stream_ui_commands(session_id: str, request: Request) -> StreamingResponse:
    session = bus.connect(session_id[:64])

    async def events():
        try:
            yield ": connected\n\n"
            while not await request.is_disconnected():
                try:
                    command = await asyncio.wait_for(session.queue.get(), 10)
                    yield f"data: {json.dumps(command)}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            session.connected = False

    return StreamingResponse(events(), media_type="text/event-stream", headers=STREAM_HEADERS)


@router.post("/ui/commands/{command_id}/ack", status_code=204, tags=["ui"])
async def acknowledge_command(command_id: str, outcome: UiAck) -> None:
    if not bus.acknowledge(command_id, outcome.model_dump()):
        raise HTTPException(410, "La acción ya había caducado.")


# --- Mentor -----------------------------------------------------------------------------


@router.get("/mentor/status", tags=["mentor"])
async def mentor_status() -> dict:
    if not await run_in_threadpool(_mentor_enabled):
        return {"enabled": False, "running": False, "models": [], "url": None}
    return {"enabled": True, **await mentor.status()}


def _mentor_enabled() -> bool:
    with session_scope() as session:
        return bool(read_preferences(session)["mentorEnabled"])


def session_view(item: MentorSession) -> dict:
    return {"id": item.id, "projectId": item.project_id, "title": item.title, "createdAt": item.created_at}


@router.get("/sessions", tags=["mentor"])
def list_sessions(projectId: str, session: Session = Depends(get_session)) -> list[dict]:
    query = select(MentorSession).where(MentorSession.project_id == projectId).order_by(MentorSession.created_at.desc())
    return [session_view(item) for item in session.scalars(query)]


@router.post("/sessions", status_code=201, tags=["mentor"])
def create_session(request: SessionRequest, session: Session = Depends(get_session)) -> dict:
    Song(session, request.projectId)
    item = MentorSession(project_id=request.projectId, title=request.title)
    session.add(item)
    session.flush()
    return session_view(item)


@router.delete("/sessions/{session_id}", status_code=204, tags=["mentor"])
def delete_session(session_id: str, session: Session = Depends(get_session)) -> None:
    session.delete(require(session, MentorSession, session_id))


def message_view(item: MentorMessage) -> dict:
    return {
        "id": item.id,
        "role": item.role,
        "content": item.content,
        "details": item.details,
        "createdAt": item.created_at,
    }


@router.get("/sessions/{session_id}/messages", tags=["mentor"])
def list_messages(session_id: str, session: Session = Depends(get_session)) -> list[dict]:
    require(session, MentorSession, session_id)
    query = select(MentorMessage).where(MentorMessage.session_id == session_id).order_by(MentorMessage.id)
    return [message_view(item) for item in session.scalars(query)]


@router.post("/sessions/{session_id}/messages", tags=["mentor"])
async def send_message(session_id: str, request: MessageRequest) -> StreamingResponse:
    """Stream the answer as SSE. Closing the connection stops the model and keeps the partial text."""
    if not await run_in_threadpool(_mentor_enabled):
        raise HTTPException(403, "El mentor local está desactivado en los ajustes.")
    available = await mentor.status()
    model = next((m for m in available["models"] if m["name"] == request.model), None)
    if not available["running"]:
        raise HTTPException(503, "Ollama no está en marcha. El análisis sigue disponible sin mentor.")
    if model is None:
        raise HTTPException(422, "Ese modelo no está instalado en Ollama.")
    if await run_in_threadpool(_analysis_is_running):
        raise HTTPException(409, "Hay un análisis en curso. El mentor espera para no agotar la memoria.")
    project_id, context, history = await run_in_threadpool(partial(_prepare, session_id, request))

    async def events():
        answer, used, finished = "", [], False
        try:
            tools = partial(execute_tool, force={"projectId": project_id})
            async for part in mentor.chat(request.model, context, history, tools, model["tools"]):
                if part["type"] == "token":
                    answer += part["text"]
                elif part["type"] == "tool":
                    used.append({k: part[k] for k in ("name", "arguments", "ok")})
                elif part["type"] == "done":
                    finished = True
                yield f"data: {json.dumps(part, ensure_ascii=False)}\n\n"
        except mentor.MentorUnavailable as error:
            yield f"data: {json.dumps({'type': 'error', 'message': str(error)}, ensure_ascii=False)}\n\n"
        finally:
            if answer:
                details = {"model": request.model, "tools": used, "interrupted": not finished}
                _store_answer(session_id, answer, details)

    return StreamingResponse(events(), media_type="text/event-stream", headers=STREAM_HEADERS)


def _analysis_is_running() -> bool:
    from ..models import Job

    with session_scope() as session:
        return session.scalar(select(Job.id).where(Job.kind == "analysis", Job.status == "running")) is not None


def _prepare(session_id: str, request: MessageRequest) -> tuple[str, str, list[dict]]:
    with session_scope() as session:
        item = require(session, MentorSession, session_id)
        session.add(MentorMessage(session_id=session_id, role="user", content=request.content))
        session.flush()
        stored = session.scalars(
            select(MentorMessage).where(MentorMessage.session_id == session_id).order_by(MentorMessage.id)
        )
        history = [{"role": m.role, "content": m.content} for m in stored]
        selection = request.selection.model_dump() if request.selection else None
        return item.project_id, mentor.build_context(Song(session, item.project_id), selection), history


def _store_answer(session_id: str, content: str, details: dict) -> None:
    with session_scope() as session:
        if session.get(MentorSession, session_id):
            session.add(MentorMessage(session_id=session_id, role="assistant", content=content, details=details))
