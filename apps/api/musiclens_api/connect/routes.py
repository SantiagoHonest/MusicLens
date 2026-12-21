"""HTTP side of MusicLens Connect.

`gateway`: /api/connect/v1, spoken by SynthMate (Bearer token from pairing; contract-validated bodies).
`manage`: /api/v1/connect, used by the MusicLens interface (local token): pairing codes, clients, the live feed and
commands the person sends from the Live Studio.
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from ..config import get_settings
from ..database import get_session, session_scope
from ..models import ConnectClient, ConnectCommand, ConnectSession, NativeProject, now
from ..services import storage
from . import contract, ingest, origins
from .auth import ConnectRefused, bearer, client_for_token, desk, pair
from .hub import hub
from .socket import serve

gateway = APIRouter(prefix=contract.API_BASE, tags=["connect"])
manage = APIRouter(prefix="/api/v1/connect", tags=["connect"])
STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
MAX_JSON_BYTES = 4_000_000


async def read_json(request: Request, limit: int = MAX_JSON_BYTES) -> object:
    """Read a JSON body, refusing it as soon as it passes the limit (Content-Length can lie or be absent)."""
    size, chunks = 0, []
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise ConnectRefused(413, "limit-exceeded", f"El cuerpo supera {limit // 1_000_000} MB.")
        chunks.append(chunk)
    try:
        return json.loads(b"".join(chunks) or b"{}")
    except json.JSONDecodeError as error:
        raise ConnectRefused(400, "invalid-message", "El cuerpo no es JSON válido.") from error


def checked(value: object, schema: str, definition: str | None = None) -> dict:
    problems = contract.errors(value, schema, definition)
    if problems:
        raise ConnectRefused(422, "invalid-message", "; ".join(problems[:3]))
    return value  # type: ignore[return-value]


def current_client(request: Request, db: Session = Depends(get_session)) -> ConnectClient:
    return client_for_token(db, bearer(request), request.headers.get("origin"))


def open_url(project_id: str | None) -> dict:
    if not project_id:
        return {}
    settings = get_settings()
    return {"openUrl": f"http://127.0.0.1:{settings.port}/song/{project_id}"}


# --- Gateway (SynthMate) ----------------------------------------------------------------------


@gateway.get("/health")
def health() -> dict:
    return {"ok": True, "protocolVersions": [contract.PROTOCOL_VERSION], "app": "MusicLens"}


@gateway.get("/capabilities")
def capabilities() -> dict:
    return contract.our_capabilities()


@gateway.post("/pair")
async def pair_client(request: Request) -> dict:
    body = checked(await read_json(request, 64_000), "rest.schema.json", "pairRequest")

    def run() -> dict:
        with session_scope() as db:
            return pair(db, body, request.headers.get("origin"))

    result = await run_in_threadpool(run)
    hub.publish("paired", {"app": body["app"]["name"], "permissions": result["grantedPermissions"]})
    return result


@gateway.post("/sessions")
async def create_session(request: Request) -> dict:
    body = checked(await read_json(request, 64_000), "rest.schema.json", "sessionRequest")

    def run() -> dict:
        with session_scope() as db:
            client = client_for_token(db, bearer(request), request.headers.get("origin"))
            response = ingest.open_session(db, client, body)
            item = db.get(ConnectSession, response["sessionId"])
            project = db.get(NativeProject, item.native_project_row) if item.native_project_row else None
            return {**response, **open_url(project.project_id if project else None)}

    return await run_in_threadpool(run)


@gateway.post("/sessions/{session_id}/snapshot")
async def post_snapshot(session_id: str, request: Request) -> dict:
    limit = get_settings().connect_max_snapshot_mb * 1_000_000
    envelope = checked(await read_json(request, limit), "envelope.schema.json")
    if envelope["type"] != "snapshot":
        raise ConnectRefused(422, "invalid-message", "Se esperaba un sobre de tipo snapshot.")

    def run() -> dict:
        with session_scope() as db:
            client = client_for_token(db, bearer(request), request.headers.get("origin"))
            return ingest.ingest_snapshot(db, client, ingest.session_for(db, client, session_id), envelope)

    ack = await run_in_threadpool(run)
    _note_revision(session_id, envelope, ack)
    return ack


def _note_revision(session_id: str, envelope: dict, ack: dict) -> None:
    link = hub.links.get(session_id)
    if link and ack["accepted"] and envelope["payload"]["scope"]["kind"] == "project":
        link.revision = ack["revision"]
    hub.publish("snapshot", {"sessionId": session_id, "ack": ack})


@gateway.post("/sessions/{session_id}/events")
async def post_events(session_id: str, request: Request) -> dict:
    body = await read_json(request)
    if not isinstance(body, list) or len(body) > 200:
        raise ConnectRefused(422, "invalid-message", "Se esperaba una lista de hasta 200 sobres events.batch.")
    for envelope in body:
        checked(envelope, "envelope.schema.json")
        if envelope["type"] != "events.batch":
            raise ConnectRefused(422, "invalid-message", "Solo se aceptan sobres events.batch.")

    def run() -> int:
        with session_scope() as db:
            client = client_for_token(db, bearer(request), request.headers.get("origin"))
            return ingest.ingest_events(db, client, ingest.session_for(db, client, session_id), body)

    return {"lastEventSequence": await run_in_threadpool(run)}


@gateway.post("/sessions/{session_id}/assets")
async def post_asset(session_id: str, request: Request) -> dict:
    limit = get_settings().connect_max_asset_mb * 1_000_000
    if int(request.headers.get("content-length") or 0) > limit + 100_000:
        raise ConnectRefused(413, "limit-exceeded", f"El audio supera {get_settings().connect_max_asset_mb} MB.")
    form = await request.form(max_files=2, max_fields=2)  # SynthMate sends the descriptor as a named blob
    descriptor_part, file_part = form.get("descriptor"), form.get("file")
    if not isinstance(file_part, UploadFile) or descriptor_part is None:
        raise ConnectRefused(422, "invalid-message", "Faltan las partes «descriptor» y «file».")
    raw = await descriptor_part.read() if isinstance(descriptor_part, UploadFile) else descriptor_part.encode()
    try:
        descriptor = json.loads(raw[:200_000])
    except json.JSONDecodeError as error:
        raise ConnectRefused(422, "invalid-message", "El descriptor no es JSON.") from error
    upload = await _spool(file_part, limit)
    try:
        def run() -> dict:
            with session_scope() as db:
                client = client_for_token(db, bearer(request), request.headers.get("origin"))
                return ingest.store_asset(db, client, ingest.session_for(db, client, session_id), descriptor, upload)

        result = await run_in_threadpool(run)
    finally:
        upload.unlink(missing_ok=True)
    hub.publish("asset", {"sessionId": session_id, "asset": descriptor, "stored": True})
    return result


async def _spool(part: UploadFile, limit: int) -> Path:
    """Copy the upload to a private temporary file under the data folder, never a client-chosen path."""
    folder = get_settings().data_dir / "incoming"
    folder.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=folder, prefix="asset-", suffix=".wav", delete=False)
    written = 0
    with handle:
        while block := await part.read(1 << 20):
            written += len(block)
            if written > limit:
                Path(handle.name).unlink(missing_ok=True)
                raise ConnectRefused(413, "limit-exceeded", "El audio supera el límite.")
            handle.write(block)
    return Path(handle.name)


@gateway.post("/sessions/{session_id}/finalize")
async def finalize(session_id: str, request: Request) -> dict:
    body = await read_json(request, get_settings().connect_max_snapshot_mb * 1_000_000)
    envelope = checked(body, "envelope.schema.json") if body else None
    if envelope and envelope["type"] != "snapshot":
        raise ConnectRefused(422, "invalid-message", "finalize admite solo el snapshot final.")

    def run() -> dict:
        with session_scope() as db:
            client = client_for_token(db, bearer(request), request.headers.get("origin"))
            return ingest.finalize(db, client, ingest.session_for(db, client, session_id), envelope)

    result = await run_in_threadpool(run)
    hub.publish("session", {"sessionId": session_id, "status": {"state": "finalized"}})
    return open_url(result.get("projectId"))


@gateway.get("/sessions/{session_id}/status")
def session_status(session_id: str, request: Request, db: Session = Depends(get_session)) -> dict:
    client = current_client(request, db)
    return ingest.status_payload(ingest.session_for(db, client, session_id))


@gateway.websocket("/ws")
async def socket(ws: WebSocket) -> None:
    await serve(ws)


# --- Management (MusicLens interface) -----------------------------------------------------------


class PairingCodeRequest(BaseModel):
    permissions: list[str] = Field(default_factory=lambda: list(contract.DEFAULT_PERMISSIONS), max_length=6)


class CommandRequest(BaseModel):
    command: str = Field(max_length=40)
    params: dict = Field(default_factory=dict)
    sessionId: str | None = Field(None, max_length=36)
    projectId: str | None = Field(None, max_length=36)


@manage.get("")
def overview(db: Session = Depends(get_session)) -> dict:
    clients = db.scalars(select(ConnectClient).order_by(ConnectClient.created_at.desc()).limit(50))
    return {
        "protocolVersion": contract.PROTOCOL_VERSION,
        "contract": contract.contract_hash()[:12],
        "gateway": f"http://127.0.0.1:{get_settings().port}{contract.API_BASE}",
        "pairing": desk.view(),
        "links": hub.view(),
        "clients": [_client_view(c) for c in clients],
        "trustedOrigins": origins.trusted(),
        "refusedOrigins": origins.refused(),
    }


class OriginRequest(BaseModel):
    origin: str = Field(max_length=200)


@manage.post("/origins")
def trust_origin(request: OriginRequest) -> dict:
    """The person approves a non-local origin (SynthMate published on the web) so it may pair."""
    try:
        return {"trustedOrigins": origins.trust(request.origin)}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@manage.delete("/origins")
def distrust_origin(origin: str) -> dict:
    """Removing an origin stops its clients at once: the gateway refuses that Origin from now on."""
    return {"trustedOrigins": origins.distrust(origin[:200])}


def _client_view(client: ConnectClient) -> dict:
    return {
        "id": client.id, "app": client.app_name, "version": client.app_version, "origin": client.origin,
        "permissions": client.permissions, "createdAt": client.created_at, "expiresAt": client.expires_at,
        "lastSeenAt": client.last_seen_at, "revoked": bool(client.revoked_at),
    }


@manage.post("/pairing-code")
def create_pairing_code(request: PairingCodeRequest) -> dict:
    unknown = set(request.permissions) - set(contract.PERMISSIONS)
    if unknown:
        raise HTTPException(422, f"Permisos desconocidos: {', '.join(sorted(unknown))}")
    desk.issue(request.permissions)
    return desk.view() or {}


@manage.delete("/pairing-code", status_code=204)
def cancel_pairing_code() -> None:
    desk.cancel()


@manage.post("/clients/{client_id}/revoke")
async def revoke_client(client_id: str) -> dict:
    def run() -> None:
        with session_scope() as db:
            client = db.get(ConnectClient, client_id[:36])
            if client is None:
                raise HTTPException(404, "Cliente desconocido.")
            client.revoked_at = client.revoked_at or now()

    await run_in_threadpool(run)
    for link in hub.close_client(client_id):
        hub.detach(link)
        if link.close:
            await link.close()
    return {"revoked": True}


@manage.get("/live")
async def live_feed(request: Request) -> StreamingResponse:
    """Server-sent events for the Live Studio: links, transport, notes, commands. Best effort, never blocking."""
    queue = hub.watch()

    async def events():
        try:
            yield f"data: {json.dumps({'type': 'links', 'links': hub.view()})}\n\n"
            while not await request.is_disconnected():
                try:
                    message = await asyncio.wait_for(queue.get(), 10)
                    yield f"data: {json.dumps(message, ensure_ascii=False)}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            hub.unwatch(queue)

    return StreamingResponse(events(), media_type="text/event-stream", headers=STREAM_HEADERS)


@manage.post("/commands")
async def send_command(request: CommandRequest) -> dict:
    """A command the person sends from the Live Studio (`requestedBy: user`)."""
    return await hub.command(request.command, request.params, "user", request.sessionId, request.projectId)


@manage.post("/commands/{command_id}/cancel")
async def cancel_command(command_id: str) -> dict:
    return {"cancelRequested": await hub.cancel(command_id[:36])}


@manage.get("/commands")
def list_commands(limit: int = 50, db: Session = Depends(get_session)) -> list[dict]:
    rows = db.scalars(select(ConnectCommand).order_by(ConnectCommand.requested_at.desc()).limit(min(limit, 200)))
    return [ingest.command_view(row) for row in rows]


class ExperimentPreviewRequest(BaseModel):
    type: str = Field(max_length=40)
    params: dict = Field(default_factory=dict)
    goal: str = Field("", max_length=300)
    sessionId: str | None = Field(None, max_length=36)


@manage.post("/experiments/preview")
async def preview_experiment(request: ExperimentPreviewRequest) -> dict:
    """The person asks SynthMate to build and play a variant on a copy (requestedBy: user)."""
    # Late import: musiclens_api.tools registers the Connect tools when it loads, so importing it at the top cycles.
    from ..tools import ToolContext, ToolError
    from .tools import ExperimentInput, experiment_spec

    def build() -> dict:
        with session_scope() as db:
            context = ToolContext(db, _no_window, _no_window)
            return experiment_spec(context, ExperimentInput(**request.model_dump()))

    try:
        spec = await run_in_threadpool(build)
    except ToolError as error:
        raise HTTPException(422, str(error)) from error
    outcome = await hub.command("experiment.preview", {"experiment": spec}, "user", request.sessionId)
    return {**outcome, "experiment": spec}


def _no_window(*_args) -> dict:
    raise HTTPException(409, "Esta acción no usa la ventana.")


@manage.post("/experiments/{experiment_id}/cancel")
async def cancel_experiment(experiment_id: str, session_id: str | None = None) -> dict:
    return await hub.command("experiment.cancel", {"experimentId": experiment_id[:80]}, "user", session_id)


@manage.get("/projects/{project_id}")
def native_project(project_id: str, db: Session = Depends(get_session)) -> dict:
    """The native side of a MusicLens project: timeline, revisions and the manifest."""
    item = db.scalar(select(NativeProject).where(NativeProject.project_id == project_id[:36]))
    if item is None:
        raise HTTPException(404, "Este proyecto no viene de un instrumento.")
    path = storage.project_folder(item.project_id) / "native.json"
    return {
        "nativeId": item.native_id,
        "latestRevision": item.latest_revision,
        "analysedRevision": item.analysed_revision,
        "timeline": json.loads(path.read_text()) if path.is_file() else None,
        "revisions": ingest.revision_list(db, item.id),
        "manifest": ingest.latest_manifest(db),
        "live": next((hub.link_view(link) for link in hub.links.values() if link.project_id == project_id), None),
    }


@manage.get("/projects/{project_id}/revisions/{revision}")
def native_revision(project_id: str, revision: int, db: Session = Depends(get_session)) -> dict:
    item = db.scalar(select(NativeProject).where(NativeProject.project_id == project_id[:36]))
    snapshot = ingest.revision_snapshot(db, item.id, revision) if item else None
    if snapshot is None:
        raise HTTPException(404, "Revisión no encontrada.")
    return snapshot
