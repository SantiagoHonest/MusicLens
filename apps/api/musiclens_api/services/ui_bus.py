"""Messages from the mentor and MCP to the open interface, with delivery confirmation."""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field

SESSION_TTL = 45
ACK_TIMEOUT = 4.0


@dataclass
class UiSession:
    id: str
    state: dict = field(default_factory=dict)
    last_seen: float = field(default_factory=time.monotonic)
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    connected: bool = False


class UiBus:
    """Lives in the API process and is only touched from its event loop."""

    def __init__(self):
        self._sessions: dict[str, UiSession] = {}
        self._pending: dict[str, asyncio.Future] = {}

    def update(self, session_id: str, state: dict) -> None:
        session = self._sessions.setdefault(session_id, UiSession(session_id))
        session.state, session.last_seen = state, time.monotonic()

    def connect(self, session_id: str) -> UiSession:
        session = self._sessions.setdefault(session_id, UiSession(session_id))
        session.connected, session.last_seen = True, time.monotonic()
        return session

    def disconnect(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def _active(self, project_id: str | None) -> UiSession | None:
        """Most recently used live window, optionally showing a given project."""
        self._sessions = {k: s for k, s in self._sessions.items() if time.monotonic() - s.last_seen < SESSION_TTL}
        matching = [
            s
            for s in self._sessions.values()
            if s.connected and (project_id is None or s.state.get("projectId") == project_id)
        ]
        return max(matching, key=lambda s: s.last_seen, default=None)

    def state(self, project_id: str | None = None) -> dict:
        session = self._active(project_id)
        if session is None:
            return {"available": False, "reason": "No hay ninguna ventana de MusicLens abierta."}
        return {"available": True, "units": {"time": "s"}, "sessionId": session.id, **session.state}

    async def send(self, project_id: str, action: str, arguments: dict) -> dict:
        session = self._active(project_id)
        if session is None:
            return {
                "delivered": False,
                "available": False,
                "reason": "Esa canción no está abierta en MusicLens. Pide al usuario que la abra.",
            }
        command_id = str(uuid.uuid4())
        future = asyncio.get_running_loop().create_future()
        self._pending[command_id] = future
        await session.queue.put({"id": command_id, "action": action, "arguments": arguments})
        try:
            outcome = await asyncio.wait_for(future, ACK_TIMEOUT)
        except TimeoutError:
            return {"delivered": False, "available": True, "reason": "La ventana no confirmó la acción a tiempo."}
        finally:
            self._pending.pop(command_id, None)
        return {
            "delivered": bool(outcome.get("ok")),
            "available": True,
            "action": action,
            "reason": outcome.get("reason"),
        }

    def acknowledge(self, command_id: str, outcome: dict) -> bool:
        future = self._pending.get(command_id)
        if future is None or future.done():
            return False
        future.set_result(outcome)
        return True


bus = UiBus()
