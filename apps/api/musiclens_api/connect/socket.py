"""The live WebSocket with SynthMate: handshake, checked messages, acknowledgements and resyncs.

Every message is validated against the contract before it is used; repeats are dropped by messageId, and a gap in
the sender's sequence or in the event sequence asks SynthMate to resend. Audio is never sent here (it goes by REST).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from ..database import session_scope
from ..models import ConnectClient, ConnectSession, NativeProject
from . import contract, ingest
from .auth import ConnectRefused, client_for_token, token_from_subprotocols
from .hub import Link, hub

log = logging.getLogger(__name__)

HELLO_TIMEOUT = 10
IDLE_TIMEOUT = 40  # SynthMate pings every 10 s
MAX_MESSAGE_BYTES = 24_000_000
RESYNC_INTERVAL = 10


class Refused(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code, self.message, self.retryable = code, message, retryable


async def serve(ws: WebSocket) -> None:
    protocols = ws.scope.get("subprotocols") or []
    token = token_from_subprotocols(protocols)
    if contract.SOCKET_SUBPROTOCOL not in protocols or not token:
        await ws.close(code=1008, reason="Falta el subprotocolo musiclens-connect.v1 o el token.")
        return
    try:
        client = await run_in_threadpool(_client, token, ws.headers.get("origin"))
    except ConnectRefused as error:
        await ws.close(code=1008, reason=error.detail["message"][:120])
        return
    await ws.accept(subprotocol=contract.SOCKET_SUBPROTOCOL)
    link = None
    try:
        link = await _handshake(ws, client)
        if link:
            await _loop(ws, link)
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        if link:
            hub.detach(link)
            await run_in_threadpool(_set_state, link.session_id, "idle")


def _client(token: str, origin: str | None) -> dict:
    with session_scope() as db:
        client = client_for_token(db, token, origin)
        return {"row": client.id, "clientId": client.client_id, "permissions": list(client.permissions or [])}


async def _receive(ws: WebSocket, timeout: float) -> dict:
    text = await asyncio.wait_for(ws.receive_text(), timeout)
    if len(text) > MAX_MESSAGE_BYTES:
        raise Refused("limit-exceeded", "Mensaje demasiado grande.")
    try:
        message = json.loads(text)
    except json.JSONDecodeError as error:
        raise Refused("invalid-message", "El mensaje no es JSON.") from error
    try:
        return contract.check_envelope(message)
    except contract.ContractError as error:
        raise Refused("invalid-message", "; ".join(error.errors[:3])) from error


async def _handshake(ws: WebSocket, client: dict) -> Link | None:
    hello = await _receive(ws, HELLO_TIMEOUT)
    if hello["type"] != "hello":
        await ws.close(code=1002, reason="El primer mensaje debe ser hello.")
        return None
    session_info = await run_in_threadpool(_session_info, client["row"], hello.get("sessionId") or "")
    link = Link(session_id=hello.get("sessionId") or "", client_row=client["row"], client_id=hello["clientId"],
                native_id=hello.get("projectId") or "", permissions=client["permissions"], send_text=ws.send_text,
                close=lambda: ws.close(code=1008, reason="Conexión revocada en MusicLens."))
    link.last_in = hello["sequence"]
    version = contract.negotiate(hello["payload"]["protocolVersions"])
    reason = None
    if session_info is None:
        reason = "Sesión desconocida: abre una con POST /sessions."
    elif version is None:
        reason = f"MusicLens habla {contract.PROTOCOL_VERSION}; no hay una versión mayor común."
    ack = {
        "protocolVersion": version or contract.PROTOCOL_VERSION,
        "accepted": reason is None,
        "capabilities": contract.our_capabilities(),
        "grantedPermissions": client["permissions"],
    }
    if reason:
        await hub.send(link, "hello.ack", {**ack, "reason": reason})
        await ws.close(code=1008, reason=reason[:120])
        return None
    link.native_id = session_info["nativeId"]
    link.project_id, link.name = session_info["projectId"], session_info["name"]
    link.peer_capabilities = hello["payload"]["capabilities"]
    link.revision = hello.get("revision")
    if session_info["manifest"]:
        link.manifest_commands = {c["id"]: c for c in session_info["manifest"].get("commands", [])}
    await hub.send(link, "hello.ack", {**ack, "sessionId": link.session_id,
                                       "lastReceivedSequence": session_info["lastEventSequence"]})
    hub.attach(link)
    await run_in_threadpool(_set_state, link.session_id, "connected")
    return link


def _session_info(client_row: str, session_id: str) -> dict | None:
    with session_scope() as db:
        item = db.get(ConnectSession, session_id[:36])
        if item is None or item.client_row != client_row:
            return None
        project = db.get(NativeProject, item.native_project_row) if item.native_project_row else None
        manifest = ingest.latest_manifest(db)
        return {"nativeId": item.native_id, "projectId": project.project_id if project else None,
                "name": item.project_name, "lastEventSequence": item.last_event_sequence, "manifest": manifest}


def _set_state(session_id: str, state: str) -> None:
    with session_scope() as db:
        item = db.get(ConnectSession, session_id)
        if item and item.state != "finalized":
            item.state = state


async def _loop(ws: WebSocket, link: Link) -> None:
    last_resync = 0.0
    while True:
        try:
            message = await _receive(ws, IDLE_TIMEOUT)
        except Refused as error:
            await _error(link, error)
            continue
        link.last_message = time.monotonic()
        if link.duplicate(message["messageId"]):
            continue
        if message["sequence"] > link.last_in + 1 and time.monotonic() - last_resync > RESYNC_INTERVAL:
            last_resync = time.monotonic()
            await hub.send(link, "resync.request", {"what": "snapshot",
                                                    "reason": f"falta un mensaje tras la secuencia {link.last_in}"})
        link.last_in = max(link.last_in, message["sequence"])
        try:
            await _dispatch(link, message)
        except Refused as error:
            await _error(link, error, message["messageId"])
        except ConnectRefused as error:
            await _error(link, Refused(error.detail["code"], error.detail["message"]), message["messageId"])


async def _error(link: Link, error: Refused, in_reply_to: str | None = None) -> None:
    payload = {"code": error.code, "message": error.message[:500], "retryable": error.retryable}
    if in_reply_to:
        payload["inReplyTo"] = in_reply_to
    await hub.send(link, "error", payload)


async def _dispatch(link: Link, message: dict) -> None:
    kind, payload = message["type"], message["payload"]
    if kind == "ping":
        await hub.send(link, "pong", payload)
    elif kind == "capabilities":
        link.peer_capabilities = payload
        hub.publish("links", {"links": hub.view()})
    elif kind == "snapshot":
        await _snapshot(link, message)
    elif kind == "events.batch":
        await _events(link, message)
    elif kind == "transport.sync":
        hub.set_transport(link, payload["transport"], payload.get("audioTimeMs"))
    elif kind == "command.result":
        hub.resolve(link, payload)
    elif kind == "session.status":
        await run_in_threadpool(_store_status, link.session_id, payload)
        hub.publish("session", {"sessionId": link.session_id, "status": payload})
    elif kind == "asset.available":
        hub.publish("asset", {"sessionId": link.session_id, "asset": payload["asset"]})
    elif kind == "state.patch":
        # Declared unsupported in our capabilities: the next full snapshot rebuilds the project.
        await hub.send(link, "resync.request", {"what": "snapshot", "reason": "MusicLens rehace el proyecto desde "
                                                                              "snapshots completos"})
    elif kind == "error":
        log.info("SynthMate reported %s: %s", payload["code"], payload["message"][:200])
        hub.publish("error", {"sessionId": link.session_id, "error": payload})
    elif kind != "pong":
        raise Refused("invalid-message", f"MusicLens no espera mensajes {kind} de SynthMate.")


async def _snapshot(link: Link, message: dict) -> None:
    def store() -> tuple[dict, str | None]:
        with session_scope() as db:
            client, item = _rows(db, link)
            ack = ingest.ingest_snapshot(db, client, item, message)
            project = db.get(NativeProject, item.native_project_row) if item.native_project_row else None
            return ack, project.project_id if project else None

    ack, project_id = await run_in_threadpool(store)
    snapshot = message["payload"]["snapshot"]
    if ack["accepted"] and message["payload"]["scope"]["kind"] == "project":
        link.revision, link.project_id = int(snapshot["projectRevision"]), project_id
        link.name = (snapshot.get("metadata") or {}).get("name") or link.name
        manifest = message["payload"].get("manifest")
        if manifest:
            link.manifest_commands = {c["id"]: c for c in manifest.get("commands", [])}
        hub.set_transport(link, snapshot["transport"])
    await hub.send(link, "snapshot.ack", ack)
    hub.publish("snapshot", {"sessionId": link.session_id, "projectId": project_id, "ack": ack})


async def _events(link: Link, message: dict) -> None:
    def store() -> int:
        with session_scope() as db:
            client, item = _rows(db, link)
            return ingest.ingest_events(db, client, item, [message])

    held = await run_in_threadpool(store)
    await hub.send(link, "events.ack", {"upToEventSequence": held})
    batch = message["payload"]
    if batch["lastEventSequence"] > held:
        # SynthMate reads fromEventSequence as the first missing event.
        await hub.send(link, "resync.request", {"what": "events", "fromEventSequence": held + 1,
                                                "reason": f"falta el evento {held + 1}"})
    notes = [event for event in batch["events"] if event["kind"] == "note"]
    link.notes.extend(notes)
    others = [event for event in batch["events"] if event["kind"] != "note"][:100]
    hub.publish("events", {"sessionId": link.session_id, "notes": notes[-200:], "events": others})


def _rows(db, link: Link):
    return db.get(ConnectClient, link.client_row), db.get(ConnectSession, link.session_id)


def _store_status(session_id: str, payload: dict) -> None:
    with session_scope() as db:
        item = db.get(ConnectSession, session_id)
        if item and item.state != "finalized":
            item.state = payload["state"]
            item.last_error = payload.get("lastError")
