"""Commands from the mentor and MCP to the open interface, with delivery confirmation.

Each command carries an id, the target project, a type, a validated payload, a protocol version and an expiry.
Its status moves pending → applied | failed | expired | cancelled, and a short log keeps the outcome for
`get_command_status`. A command is reported as done only when the window confirms it: if no window is open, the
result says so (and callers may still persist what they were asked to save).
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field

PROTOCOL_VERSION = 2
SESSION_TTL = 45
ACK_TIMEOUT = 4.0
SCENE_TIMEOUT = 10.0
LOG_SIZE = 200
SLOW_COMMANDS = {"scene.apply", "scene.restore", "learning.present", "experiment.apply", "listening.start",
                 "listening.cue", "listening.resume"}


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
        self._log: OrderedDict[str, dict] = OrderedDict()

    # --- Windows ------------------------------------------------------------------------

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

    # --- Commands -----------------------------------------------------------------------

    def _record(self, command_id: str, **values) -> dict:
        entry = self._log.setdefault(command_id, {"id": command_id})
        entry.update(values)
        self._log.move_to_end(command_id)
        while len(self._log) > LOG_SIZE:
            self._log.popitem(last=False)
        return entry

    def status(self, command_id: str) -> dict | None:
        return self._log.get(command_id)

    def recent(self, limit: int = 20) -> list[dict]:
        return list(self._log.values())[-limit:]

    async def send(self, project_id: str, action: str, arguments: dict, timeout: float | None = None) -> dict:
        session = self._active(project_id)
        if session is None:
            return {
                "delivered": False,
                "presented": False,
                "available": False,
                "reason": "Esa canción no está abierta en MusicLens. Pide al usuario que la abra.",
            }
        wait = timeout or (SCENE_TIMEOUT if action in SLOW_COMMANDS else ACK_TIMEOUT)
        command_id = str(uuid.uuid4())
        future = asyncio.get_running_loop().create_future()
        self._pending[command_id] = future
        command = {
            "id": command_id,
            "version": PROTOCOL_VERSION,
            "projectId": project_id,
            "action": action,
            "arguments": arguments,
            # Wall-clock expiry: a window that reconnects late drops the command instead of applying it.
            "expiresAt": time.time() + wait,
        }
        self._record(command_id, action=action, projectId=project_id, status="pending", issuedAt=time.time())
        await session.queue.put(command)
        try:
            outcome = await asyncio.wait_for(future, wait)
        except TimeoutError:
            self._record(command_id, status="expired")
            return {"delivered": False, "presented": False, "available": True, "commandId": command_id,
                    "status": "expired", "reason": "La ventana no confirmó la acción a tiempo."}
        finally:
            self._pending.pop(command_id, None)
        ok = bool(outcome.get("ok"))
        status = outcome.get("status") or ("applied" if ok else "failed")
        self._record(command_id, status=status, reason=outcome.get("reason"), applied=outcome.get("applied"))
        return {
            "delivered": ok,
            "presented": ok,
            "available": True,
            "commandId": command_id,
            "status": status,
            "action": action,
            "reason": outcome.get("reason"),
            "applied": outcome.get("applied"),
        }

    def acknowledge(self, command_id: str, outcome: dict) -> bool:
        future = self._pending.get(command_id)
        if future is None or future.done():
            return False
        future.set_result(outcome)
        return True

    async def cancel(self, project_id: str | None, target: str | None = None) -> dict:
        """Ask the window to cancel a running sequence (or everything the mentor started)."""
        return await self.send(project_id, "cancel", {"target": target}) if project_id else {
            "delivered": False, "reason": "Falta el proyecto."}


bus = UiBus()
