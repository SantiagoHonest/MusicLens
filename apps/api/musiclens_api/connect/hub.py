"""Live links with instruments, commands with real confirmation, and the feed for the MusicLens interface.

Lives in the API process and is only touched from its event loop. A command is `executed` only when SynthMate
answers `done`; otherwise it ends `rejected`, `failed`, `cancelled`, `expired` or `disconnected`, and the reason
travels with it. Long commands (a permanent change the person must confirm) keep waiting after the caller returns:
their final status is stored and can be read later.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections import OrderedDict, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from starlette.concurrency import run_in_threadpool

from ..database import session_scope
from ..models import ConnectCommand, now
from . import contract

log = logging.getLogger(__name__)

SEEN_IDS = 2048
RECENT_NOTES = 512
WATCHER_QUEUE = 500
DEFAULT_WAIT = 8.0
FINAL = {"done": "executed", "rejected": "rejected", "failed": "failed", "cancelled": "cancelled", "timeout": "expired"}


@dataclass
class Link:
    session_id: str
    client_row: str
    client_id: str
    native_id: str
    permissions: list[str]
    send_text: Callable[[str], Awaitable[None]]
    close: Callable[[], Awaitable[None]] | None = None
    project_id: str | None = None
    name: str = ""
    sequence: int = 0
    last_in: int = 0
    revision: int | None = None
    transport: dict | None = None
    transport_at: float = 0.0
    connected_at: str = field(default_factory=now)
    last_message: float = field(default_factory=time.monotonic)
    peer_capabilities: dict | None = None
    manifest_commands: dict[str, dict] = field(default_factory=dict)
    seen: OrderedDict = field(default_factory=OrderedDict)
    notes: deque = field(default_factory=lambda: deque(maxlen=RECENT_NOTES))
    pending: dict[str, asyncio.Future] = field(default_factory=dict)

    def duplicate(self, message_id: str) -> bool:
        if message_id in self.seen:
            return True
        self.seen[message_id] = True
        if len(self.seen) > SEEN_IDS:
            self.seen.popitem(last=False)
        return False


def timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Hub:
    def __init__(self):
        self.links: dict[str, Link] = {}
        self.watchers: set[asyncio.Queue] = set()
        self._tasks: set[asyncio.Task] = set()

    # --- Links ------------------------------------------------------------------------------

    def attach(self, link: Link) -> None:
        previous = self.links.get(link.session_id)
        if previous:
            self._fail_pending(previous, "disconnected", "La conexión se reemplazó por una nueva.")
        self.links[link.session_id] = link
        self.publish("links", {"links": self.view()})

    def detach(self, link: Link) -> None:
        if self.links.get(link.session_id) is link:
            del self.links[link.session_id]
        self._fail_pending(link, "disconnected", "SynthMate se desconectó antes de confirmar.")
        self.publish("links", {"links": self.view()})

    def close_client(self, client_row: str) -> list[Link]:
        """Revocation: the caller closes these sockets."""
        return [link for link in self.links.values() if link.client_row == client_row]

    def _fail_pending(self, link: Link, status: str, reason: str) -> None:
        for future in link.pending.values():
            if not future.done():
                future.set_result({"status": status, "error": {"code": "internal", "message": reason}})
        link.pending.clear()

    def pick(self, session_id: str | None = None, project_id: str | None = None) -> Link | None:
        """A given session, or the most recently active link (optionally for a MusicLens project)."""
        if session_id:
            return self.links.get(session_id)
        candidates = [link for link in self.links.values() if not project_id or link.project_id == project_id]
        return max(candidates, key=lambda link: link.last_message, default=None)

    # --- Envelopes ---------------------------------------------------------------------------

    def envelope(self, link: Link, kind: str, payload: dict) -> dict:
        """An outgoing message, validated against the contract: MusicLens never sends what SynthMate cannot read."""
        message = {
            "protocolVersion": contract.PROTOCOL_VERSION,
            "messageId": str(uuid.uuid4()),
            "type": kind,
            "source": "musiclens",
            "clientId": link.client_id,
            "sessionId": link.session_id,
            "projectId": link.native_id,
            "sequence": link.sequence + 1,
            "timestamp": timestamp(),
            "payload": payload,
        }
        if link.revision is not None:
            message["revision"] = link.revision
        contract.check_envelope(message)
        link.sequence += 1  # only once valid: a skipped number would look like a lost message to SynthMate
        return message

    async def send(self, link: Link, kind: str, payload: dict) -> None:
        await link.send_text(contract_json(self.envelope(link, kind, payload)))

    # --- Interface feed ----------------------------------------------------------------------

    def watch(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(WATCHER_QUEUE)
        self.watchers.add(queue)
        return queue

    def unwatch(self, queue: asyncio.Queue) -> None:
        self.watchers.discard(queue)

    def publish(self, kind: str, data: dict) -> None:
        """Best effort: a slow window loses old live updates instead of slowing the instrument down."""
        message = {"type": kind, **data}
        for queue in self.watchers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)

    def view(self) -> list[dict]:
        return [self.link_view(link) for link in self.links.values()]

    def link_view(self, link: Link) -> dict:
        caps = link.peer_capabilities or {}
        return {
            "sessionId": link.session_id,
            "nativeId": link.native_id,
            "projectId": link.project_id,
            "name": link.name,
            "permissions": link.permissions,
            "revision": link.revision,
            "connectedAt": link.connected_at,
            "secondsSinceMessage": round(time.monotonic() - link.last_message, 1),
            "transport": self.transport_now(link),
            "commands": sorted(self.commands_for(link)),
            "unsupported": caps.get("unsupported", []),
            "recentNotes": len(link.notes),
        }

    def transport_now(self, link: Link) -> dict | None:
        """The last transport, moved forward by the time elapsed while playing (seconds of the original)."""
        if not link.transport:
            return None
        state = dict(link.transport)
        if state.get("state") == "playing":
            state["positionSeconds"] = round(state.get("positionSeconds", 0) + time.monotonic() - link.transport_at, 3)
            state["extrapolated"] = True
        return state

    def set_transport(self, link: Link, transport: dict, audio_ms: float | None = None) -> None:
        link.transport, link.transport_at = transport, time.monotonic()
        self.publish("transport", {"sessionId": link.session_id, "transport": transport, "audioTimeMs": audio_ms})

    # --- Commands ------------------------------------------------------------------------------

    def commands_for(self, link: Link) -> dict[str, dict]:
        """What this instrument says it can do: its manifest when known, else the contract's registry."""
        declared = link.manifest_commands or {
            cid: {"permission": spec.permission, "permanent": spec.permanent, "timeoutMs": spec.timeout_ms}
            for cid, spec in contract.COMMANDS.items()
        }
        unsupported = {item["id"] for item in (link.peer_capabilities or {}).get("unsupported", [])}
        return {cid: spec for cid, spec in declared.items() if cid not in unsupported}

    async def command(
        self,
        command: str,
        params: dict,
        requested_by: str,
        session_id: str | None = None,
        project_id: str | None = None,
        wait: float = DEFAULT_WAIT,
    ) -> dict:
        """Send one command and report what really happened (or that it is still pending)."""
        link = self.pick(session_id, project_id)
        record = {"commandId": str(uuid.uuid4()), "command": command, "params": params, "requestedBy": requested_by}
        if link is None:
            return {**record, "status": "disconnected", "executed": False,
                    "reason": "No hay ninguna sesión de SynthMate conectada en directo."}
        refusal = self._local_refusal(link, command)
        if refusal:
            await self._store(link.session_id, record, "rejected", error=refusal)
            return {**record, "sessionId": link.session_id, "status": "rejected", "executed": False, "reason": refusal}
        spec = self.commands_for(link)[command]
        payload = {"commandId": record["commandId"], "command": command, "params": params,
                   "projectId": link.native_id, "idempotencyKey": record["commandId"],
                   "timeoutMs": int(spec.get("timeoutMs") or 5000)}
        registry = contract.COMMANDS.get(command)
        if link.revision is not None and not (registry and registry.revision_free):
            payload["expectedRevision"] = link.revision
        future = asyncio.get_running_loop().create_future()
        link.pending[record["commandId"]] = future
        await self._store(link.session_id, record, "requested")
        await self.send(link, "command.request", payload)
        await self._store(link.session_id, record, "pending")
        self.publish("command", {**record, "status": "pending"})
        task = asyncio.create_task(self._settle(link, record, future, payload["timeoutMs"] / 1000 + 2))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        try:
            outcome = await asyncio.wait_for(asyncio.shield(task), min(wait, payload["timeoutMs"] / 1000 + 2))
        except TimeoutError:
            return {**record, "sessionId": link.session_id, "status": "pending", "executed": False,
                    "reason": "SynthMate aún no ha respondido (puede estar esperando la confirmación de la persona). "
                              "Consulta el estado más tarde."}
        return {**record, "sessionId": link.session_id, **outcome}

    def _local_refusal(self, link: Link, command: str) -> str | None:
        available = self.commands_for(link)
        if command not in available:
            unsupported = {i["id"]: i["reason"] for i in (link.peer_capabilities or {}).get("unsupported", [])}
            return unsupported.get(command) or f"SynthMate no ofrece el comando {command}."
        permission = available[command].get("permission")
        if permission and permission not in link.permissions:
            return f"SynthMate no concedió el permiso {permission} a MusicLens."
        return None

    async def _settle(self, link: Link, record: dict, future: asyncio.Future, timeout: float) -> dict:
        try:
            answer = await asyncio.wait_for(future, timeout)
        except TimeoutError:
            answer = {"status": "timeout", "error": {"code": "timeout", "message": "Sin respuesta a tiempo."}}
            if link.session_id in self.links:
                await self.send(link, "command.cancel", {"commandId": record["commandId"]})
        finally:
            link.pending.pop(record["commandId"], None)
        status = FINAL.get(answer["status"], answer["status"])
        error = (answer.get("error") or {}).get("message")
        await self._store(link.session_id, record, status, result=answer.get("result"), error=error)
        if answer.get("revision") is not None:
            link.revision = int(answer["revision"])
        outcome = {"status": status, "executed": status == "executed", "result": answer.get("result")}
        if error:
            outcome["reason"] = error
        self.publish("command", {**record, **outcome})
        return outcome

    def resolve(self, link: Link, payload: dict) -> None:
        """A `command.result`: intermediate statuses only refresh the view; final ones settle the command."""
        future = link.pending.get(payload["commandId"])
        if payload["status"] in ("accepted", "running"):
            self.publish("command", {"commandId": payload["commandId"], "status": "pending", "detail": payload["status"]})
            return
        if future and not future.done():
            future.set_result(payload)

    async def cancel(self, command_id: str) -> bool:
        for link in self.links.values():
            if command_id in link.pending:
                await self.send(link, "command.cancel", {"commandId": command_id})
                return True
        return False

    async def _store(self, session_id: str, record: dict, status: str, result=None, error: str | None = None) -> None:
        def write() -> None:
            with session_scope() as db:
                row = db.get(ConnectCommand, record["commandId"])
                if row is None:
                    row = ConnectCommand(id=record["commandId"], session_id=session_id, command=record["command"],
                                         params=record["params"], status=status,
                                         requested_by=record["requestedBy"][:20])
                    db.add(row)
                row.status, row.updated_at = status, now()
                if result is not None:
                    row.result = result if isinstance(result, dict) else {"value": result}
                if error:
                    row.error = error[:1000]

        await run_in_threadpool(write)


def contract_json(message: dict) -> str:
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


hub = Hub()
