"""What arrives from an instrument and where it goes: sessions, revisions, events and audio.

One MusicLens project per native project (never one per snapshot). Every full snapshot is kept as it came, and the
latest one becomes `native.json`, the timeline the analysis reads. Nothing here trusts a client-supplied path or name.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from pathlib import Path

import soundfile as sf
from musiclens_engine import audio, native
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (
    ConnectClient,
    ConnectCommand,
    ConnectSession,
    Job,
    NativeAsset,
    NativeEvent,
    NativeManifest,
    NativeProject,
    NativeRevision,
    Project,
    new_id,
    now,
)
from ..services import storage
from . import contract
from .auth import ConnectRefused, require_permission

SOURCE = "synthmate"
MAX_EVENTS_PER_SESSION = 200_000
MAX_EVENTS_PER_BATCH = 5_000
MAX_REVISIONS = 300
WAV_SUBTYPES = {"wav-pcm16": "PCM_16", "wav-pcm24": "PCM_24", "wav-float32": "FLOAT"}


# --- Sessions -----------------------------------------------------------------------------


def open_session(db: Session, client: ConnectClient, body: dict) -> dict:
    """Resume a session of the same client and project when asked, otherwise open a new one."""
    resumed = None
    if body.get("resumeSessionId"):
        resumed = db.get(ConnectSession, body["resumeSessionId"][:36])
        if resumed and (resumed.client_row != client.id or resumed.native_id != body["projectId"]):
            resumed = None
    if resumed and not resumed.finalized_at:
        resumed.state = "connecting"
        resumed.mode, resumed.profile = body["mode"], body["profile"]
        return {"sessionId": resumed.id, "resumed": True, "lastEventSequence": resumed.last_event_sequence}
    item = db.scalar(select(NativeProject).where(NativeProject.source == SOURCE,
                                                 NativeProject.native_id == body["projectId"]))
    created = ConnectSession(
        client_row=client.id,
        native_project_row=item.id if item else None,
        native_id=body["projectId"][:200],
        project_name=body["projectName"][:300],
        mode=body["mode"],
        profile=body["profile"],
    )
    db.add(created)
    db.flush()
    return {"sessionId": created.id, "resumed": False, "lastEventSequence": 0}


def session_for(db: Session, client: ConnectClient, session_id: str) -> ConnectSession:
    found = db.get(ConnectSession, session_id[:36])
    if found is None or found.client_row != client.id:
        raise ConnectRefused(404, "invalid-message", "Sesión desconocida para este cliente.")
    return found


def status_payload(item: ConnectSession) -> dict:
    payload = {
        "sessionId": item.id, "mode": item.mode, "profile": item.profile, "state": _wire_state(item.state),
        "startedAt": item.started_at, "eventsSent": item.events_received, "eventsDropped": item.events_dropped,
        "assetsSent": item.assets_received,
    }
    if item.last_error:
        payload["lastError"] = item.last_error[:500]
    return payload


def _wire_state(state: str) -> str:
    known = ("idle", "connecting", "connected", "capturing", "syncing", "paused", "finalized", "error")
    return state if state in known else "idle"


# --- Snapshots ----------------------------------------------------------------------------


def ingest_snapshot(db: Session, client: ConnectClient, item: ConnectSession, envelope: dict) -> dict:
    """Store a snapshot revision and, if it describes the whole project, make it the one to analyse."""
    require_permission(client, "read.structure")
    payload = envelope["payload"]
    snapshot, scope = payload["snapshot"], payload["scope"]
    if snapshot["projectId"] != item.native_id:
        return _ack(payload, snapshot, False, "El snapshot pertenece a otro proyecto que el de la sesión.")
    if payload.get("manifest"):
        store_manifest(db, payload["manifest"])
        item.manifest_version = payload["manifest"]["manifestVersion"][:80]
    project = _native_project(db, item, snapshot)
    revision = int(snapshot["projectRevision"])
    known = db.scalar(select(NativeRevision).where(NativeRevision.native_project_row == project.id,
                                                   NativeRevision.revision == revision))
    if known:
        return _ack(payload, snapshot, True, "Esta revisión ya estaba guardada.")
    db.add(NativeRevision(native_project_row=project.id, session_id=item.id, revision=revision,
                          snapshot_id=payload["snapshotId"], scope=scope, snapshot=snapshot))
    db.flush()
    _prune_revisions(db, project)
    item.transport = snapshot["transport"]
    if scope["kind"] != "project":
        return _ack(payload, snapshot, True, "Alcance parcial: queda en el historial; el análisis usa el proyecto entero.")
    if revision < project.latest_revision:
        return _ack(payload, snapshot, True, "Revisión anterior a la última: queda en el historial.")
    project.latest_revision, project.name, project.updated_at = revision, _title(snapshot, item), now()
    db.get(Project, project.project_id).title = project.name
    rebuild(db, project)
    return _ack(payload, snapshot, True)


def _ack(payload: dict, snapshot: dict, accepted: bool, reason: str | None = None) -> dict:
    ack = {"snapshotId": payload["snapshotId"], "revision": int(snapshot["projectRevision"]), "accepted": accepted}
    if reason:
        ack["reason"] = reason
    return ack


def _title(snapshot: dict, item: ConnectSession) -> str:
    return ((snapshot.get("metadata") or {}).get("name") or item.project_name or "Proyecto de SynthMate")[:300]


def _native_project(db: Session, item: ConnectSession, snapshot: dict) -> NativeProject:
    """The one MusicLens project for this native id, created on its first snapshot."""
    found = db.scalar(select(NativeProject).where(NativeProject.source == SOURCE,
                                                  NativeProject.native_id == snapshot["projectId"]))
    if found is None:
        project_id = new_id()
        storage.project_folder(project_id).mkdir(parents=True, exist_ok=True)
        db.add(Project(
            id=project_id,
            title=_title(snapshot, item),
            source_type=SOURCE,
            original_name=f"SynthMate · {_title(snapshot, item)}"[:300],
            original_file="native.json",
            audio_sha256=hashlib.sha256(f"{SOURCE}:{project_id}".encode()).hexdigest(),
        ))
        db.flush()  # no ORM relationship orders these inserts: the project must exist first
        found = NativeProject(source=SOURCE, native_id=snapshot["projectId"][:200], project_id=project_id,
                              name=_title(snapshot, item))
        db.add(found)
        db.flush()
    item.native_project_row = found.id
    return found


def _prune_revisions(db: Session, project: NativeProject) -> None:
    """Keep the history bounded; the analysed revision is never removed."""
    rows = list(db.scalars(select(NativeRevision).where(NativeRevision.native_project_row == project.id)
                           .order_by(NativeRevision.revision.desc()).offset(MAX_REVISIONS)))
    for row in rows:
        if row.revision != project.analysed_revision:
            db.delete(row)


def store_manifest(db: Session, manifest: dict) -> None:
    contract.check(manifest, "manifest.schema.json")
    version = manifest["manifestVersion"][:80]
    if db.get(NativeManifest, version) is None:
        db.add(NativeManifest(manifest_version=version, source=SOURCE, app_version=manifest["app"]["version"][:40],
                              manifest=manifest))


def latest_manifest(db: Session) -> dict | None:
    row = db.scalar(select(NativeManifest).order_by(NativeManifest.received_at.desc()).limit(1))
    return row.manifest if row else None


# --- Timeline and analysis ----------------------------------------------------------------


def rebuild(db: Session, project: NativeProject) -> None:
    """Write native.json from the latest full revision and its audio, then queue an analysis if none is waiting."""
    latest = db.scalar(select(NativeRevision).where(NativeRevision.native_project_row == project.id,
                                                    NativeRevision.revision == project.latest_revision))
    if latest is None:
        return
    folder = storage.project_folder(project.project_id)
    timeline = native.build_timeline(latest.snapshot, _asset_inputs(db, project, folder))
    audio.write_json_atomic(folder / "native.json", timeline)
    record = db.get(Project, project.project_id)
    record.duration = timeline["duration"]
    waiting = db.scalar(select(Job).where(Job.project_id == record.id, Job.kind == "analysis",
                                          Job.status == "queued").limit(1))
    if waiting is None:
        from ..services.queueing import queue_analysis

        queue_analysis(db, record, "standard", [])


def _asset_inputs(db: Session, project: NativeProject, folder: Path) -> list[dict]:
    """The newest ready asset per capture point and layer, with the local path MusicLens chose."""
    rows = db.scalars(select(NativeAsset).where(NativeAsset.native_project_row == project.id)
                      .order_by(NativeAsset.received_at.desc()))
    chosen: dict[tuple, dict] = {}
    for row in rows:
        key = (row.capture_point, row.layer_id)
        if key not in chosen:
            chosen[key] = {**row.descriptor, "path": str(folder / "assets" / row.file_name)}
    return list(chosen.values())


def native_input(project: Project) -> tuple[bytes, str]:
    """For the worker: a frozen copy of native.json and the content hash that names its cache."""
    data = (storage.project_folder(project.id) / "native.json").read_bytes()
    return data, hashlib.sha256(data).hexdigest()


# --- Events -------------------------------------------------------------------------------


def ingest_events(db: Session, client: ConnectClient, item: ConnectSession, envelopes: list[dict]) -> int:
    """Store event batches once each and return the highest contiguous event sequence received."""
    require_permission(client, "capture.events")
    for envelope in envelopes:
        batch = envelope["payload"]
        events = batch["events"][:MAX_EVENTS_PER_BATCH]
        item.events_dropped += int(batch["dropped"]) + max(0, len(batch["events"]) - MAX_EVENTS_PER_BATCH)
        first = int(batch["firstEventSequence"])
        known = set(db.scalars(select(NativeEvent.sequence).where(
            NativeEvent.session_id == item.id, NativeEvent.sequence.between(first, first + len(events)))))
        for offset, event in enumerate(events):
            sequence = first + offset
            if sequence in known:
                continue
            if item.events_received >= MAX_EVENTS_PER_SESSION:
                item.events_dropped += 1
                continue
            db.add(NativeEvent(session_id=item.id, sequence=sequence, event_id=str(event["id"])[:80],
                               kind=event["kind"][:20], audio_time_ms=float(event["audioTimeMs"]),
                               revision=envelope.get("revision"), payload=event))
            item.events_received += 1
    db.flush()
    item.last_event_sequence = contiguous_sequence(db, item)
    return item.last_event_sequence


def contiguous_sequence(db: Session, item: ConnectSession) -> int:
    """Highest n such that every event 1..n is stored: what can safely be acknowledged."""
    sequences = db.scalars(select(NativeEvent.sequence).where(
        NativeEvent.session_id == item.id, NativeEvent.sequence > item.last_event_sequence)
        .order_by(NativeEvent.sequence))
    reached = item.last_event_sequence
    for sequence in sequences:
        if sequence != reached + 1:
            break
        reached = sequence
    return reached


def recent_events(db: Session, session_id: str, kind: str | None, limit: int) -> list[dict]:
    query = select(NativeEvent).where(NativeEvent.session_id == session_id)
    if kind:
        query = query.where(NativeEvent.kind == kind)
    rows = db.scalars(query.order_by(NativeEvent.sequence.desc()).limit(limit))
    return [{"sequence": row.sequence, **row.payload} for row in reversed(list(rows))]


def event_counts(db: Session, session_id: str) -> dict[str, int]:
    rows = db.execute(select(NativeEvent.kind, func.count()).where(NativeEvent.session_id == session_id)
                      .group_by(NativeEvent.kind))
    return {kind: count for kind, count in rows}


# --- Audio assets -------------------------------------------------------------------------


def store_asset(db: Session, client: ConnectClient, item: ConnectSession, descriptor: dict, upload: Path) -> dict:
    """Validate a WAV against its descriptor and keep it under the project folder with a server-chosen name."""
    require_permission(client, "capture.audio")
    problems = contract.errors(descriptor, "common.schema.json", "assetDescriptor")
    if problems:
        raise ConnectRefused(422, "invalid-params", "; ".join(problems[:3]))
    asset_id = str(uuid.UUID(descriptor["assetId"]))
    if db.get(NativeAsset, asset_id):
        return {"assetId": asset_id, "stored": True, "duplicate": True}
    project = db.get(NativeProject, item.native_project_row) if item.native_project_row else None
    if project is None:
        raise ConnectRefused(409, "revision-mismatch", "Envía primero un snapshot del proyecto.")
    _check_wav(upload, descriptor)
    folder = storage.project_folder(project.project_id) / "assets"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4()}.wav"
    shutil.move(str(upload), folder / name)
    (folder / name).chmod(0o444)
    db.add(NativeAsset(asset_id=asset_id, native_project_row=project.id, session_id=item.id,
                       layer_id=(descriptor.get("layerId") or None), capture_point=descriptor["capturePoint"],
                       descriptor=descriptor, file_name=name, sha256=descriptor["sha256"], bytes=descriptor["bytes"]))
    item.assets_received += 1
    db.flush()
    rebuild(db, project)
    return {"assetId": asset_id, "stored": True, "duplicate": False}


def _check_wav(path: Path, descriptor: dict) -> None:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    if digest.hexdigest() != descriptor["sha256"].lower():
        raise ConnectRefused(422, "invalid-params", "El SHA-256 del audio no coincide con el descriptor.")
    if path.stat().st_size != int(descriptor["bytes"]):
        raise ConnectRefused(422, "invalid-params", "El tamaño del audio no coincide con el descriptor.")
    try:
        info = sf.info(str(path))
    except RuntimeError as error:
        raise ConnectRefused(422, "invalid-params", "El archivo no es un WAV legible.") from error
    expected = WAV_SUBTYPES.get(descriptor["format"])
    if info.format != "WAV" or (expected and info.subtype != expected):
        raise ConnectRefused(422, "invalid-params", f"Se esperaba WAV {descriptor['format']}.")
    if info.samplerate != int(descriptor["sampleRate"]) or info.channels != int(descriptor["channels"]):
        raise ConnectRefused(422, "invalid-params", "Frecuencia o canales distintos de los del descriptor.")


# --- Finalize -----------------------------------------------------------------------------


def finalize(db: Session, client: ConnectClient, item: ConnectSession, envelope: dict | None) -> dict:
    if envelope:
        ingest_snapshot(db, client, item, envelope)
    item.state, item.finalized_at = "finalized", now()
    project = db.get(NativeProject, item.native_project_row) if item.native_project_row else None
    return {"projectId": project.project_id} if project else {}


def revision_list(db: Session, native_row: str, limit: int = 50) -> list[dict]:
    rows = db.scalars(select(NativeRevision).where(NativeRevision.native_project_row == native_row)
                      .order_by(NativeRevision.revision.desc()).limit(limit))
    return [{"revision": r.revision, "receivedAt": r.received_at, "scope": r.scope, "sessionId": r.session_id}
            for r in rows]


def revision_snapshot(db: Session, native_row: str, revision: int) -> dict | None:
    row = db.scalar(select(NativeRevision).where(NativeRevision.native_project_row == native_row,
                                                 NativeRevision.revision == revision))
    return row.snapshot if row else None


def command_view(row: ConnectCommand) -> dict:
    return {"commandId": row.id, "command": row.command, "params": row.params, "status": row.status,
            "executed": row.status == "executed", "result": row.result, "reason": row.error,
            "requestedBy": row.requested_by, "requestedAt": row.requested_at, "updatedAt": row.updated_at}


def dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
