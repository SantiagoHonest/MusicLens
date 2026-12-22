"""MusicLens Connect against SynthMate's own contract and examples: pairing, sessions, revisions, events, audio,
the live socket and commands that only count as executed when SynthMate confirms them."""

import copy
import hashlib
import io
import json
import threading
import uuid
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from musiclens_api.connect import contract
from musiclens_api.connect.auth import desk
from musiclens_api.database import session_scope
from musiclens_api.models import Job, NativeAsset, NativeProject, Project
from musiclens_api.services import storage
from musiclens_api.studio import techniques

EXAMPLES = Path(__file__).parent / "fixtures" / "connect"
SYNTHMATE = Path(__file__).parents[3].parent / "SynthMate" / "integration" / "musiclens-connect" / "schemas"
BASE = "/api/connect/v1"
ORIGIN = "http://localhost:9000"
ALL = list(contract.PERMISSIONS)


def example(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.example.json").read_text())


def envelope(kind: str, payload: dict, session_id: str, sequence: int, revision: int = 7) -> dict:
    return {"protocolVersion": "1.0.0", "messageId": str(uuid.uuid4()), "type": kind, "source": "synthmate",
            "clientId": "client-test", "sessionId": session_id, "projectId": "proj-demo", "sequence": sequence,
            "revision": revision, "timestamp": "2026-12-21T10:00:00.000Z", "payload": payload}


def local_token(anonymous) -> dict:
    return {"x-musiclens-token": anonymous.get("/api/v1/token").json()["token"]}


def paired(anonymous, permissions=ALL) -> str:
    anonymous.post("/api/v1/connect/pairing-code", json={"permissions": permissions}, headers=local_token(anonymous))
    body = {"code": desk.current.code, "clientId": "client-test", "app": {"name": "SynthMate", "version": "test"},
            "origin": ORIGIN, "requestedPermissions": ALL}
    response = anonymous.post(f"{BASE}/pair", json=body, headers={"origin": ORIGIN})
    assert response.status_code == 200, response.text
    assert not contract.errors(response.json(), "rest.schema.json", "pairResponse")
    return response.json()["token"]


def auth(token: str) -> dict:
    return {"authorization": f"Bearer {token}", "origin": ORIGIN}


def open_session(anonymous, token: str) -> str:
    body = {"mode": "live", "profile": "standard", "projectId": "proj-demo", "projectName": "Demo"}
    response = anonymous.post(f"{BASE}/sessions", json=body, headers=auth(token))
    assert not contract.errors(response.json(), "rest.schema.json", "sessionResponse")
    return response.json()["sessionId"]


def snapshot_envelope(session_id: str, revision: int = 7, sequence: int = 5) -> dict:
    message = example("envelope.snapshot")
    message.update(sessionId=session_id, messageId=str(uuid.uuid4()), sequence=sequence, revision=revision)
    message["payload"]["snapshotId"] = str(uuid.uuid4())
    message["payload"]["snapshot"]["projectRevision"] = revision
    message["payload"]["snapshot"]["projectId"] = "proj-demo"  # the example's snapshot is of another project
    return message


# --- Contract -------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_synthmate_examples_follow_the_contract(path):
    schema = {"snapshot": "snapshot.schema.json", "manifest": "manifest.schema.json"}.get(path.stem.split(".")[0])
    assert contract.errors(json.loads(path.read_text()), schema or "envelope.schema.json") == []


def test_contract_has_not_drifted_from_synthmate():
    if not SYNTHMATE.is_dir():
        pytest.skip("SynthMate no está junto a MusicLens")
    digest = hashlib.sha256()
    for path in sorted(SYNTHMATE.glob("*.schema.json")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    assert digest.hexdigest() == contract.contract_hash(), "Ejecuta scripts/sync_connect_contract.py"


def test_broken_messages_are_refused():
    broken = example("envelope.events.batch")
    broken["payload"] = {"events": []}
    assert contract.errors(broken, "envelope.schema.json")
    assert contract.negotiate(["2.0.0"]) is None
    assert contract.negotiate(["1.4.0", "0.9.0"]) == "1.0.0"


def test_health_and_capabilities(anonymous):
    assert not contract.errors(anonymous.get(f"{BASE}/health").json(), "rest.schema.json", "health")
    assert not contract.errors(anonymous.get(f"{BASE}/capabilities").json(), "common.schema.json", "capabilities")


# --- Security -----------------------------------------------------------------------------------


def test_preflight_allows_loopback_and_private_network(anonymous):
    headers = {"origin": ORIGIN, "access-control-request-method": "POST",
               "access-control-request-private-network": "true"}
    response = anonymous.options(f"{BASE}/pair", headers=headers)
    assert response.status_code == 204
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.headers["access-control-allow-private-network"] == "true"


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://localhost.evil.example"])
def test_foreign_origins_cannot_reach_the_gateway(anonymous, origin):
    assert anonymous.get(f"{BASE}/health", headers={"origin": origin}).status_code == 403


def test_pairing_needs_the_code_once(anonymous):
    body = {"code": "AAAAAA", "clientId": "c", "app": {"name": "x", "version": "1"}, "origin": ORIGIN,
            "requestedPermissions": ["read.structure"]}
    desk.cancel()
    assert anonymous.post(f"{BASE}/pair", json=body, headers={"origin": ORIGIN}).status_code == 401
    anonymous.post("/api/v1/connect/pairing-code", json={"permissions": ["read.structure"]},
                   headers=local_token(anonymous))
    code = desk.current.code
    assert anonymous.post(f"{BASE}/pair", json={**body, "code": code},
                          headers={"origin": "http://localhost:9001"}).status_code == 403
    granted = anonymous.post(f"{BASE}/pair", json={**body, "code": code.lower()}, headers={"origin": ORIGIN})
    assert granted.json()["grantedPermissions"] == ["read.structure"]
    assert anonymous.post(f"{BASE}/pair", json={**body, "code": code}, headers={"origin": ORIGIN}).status_code == 401


def test_wrong_attempts_void_the_code(anonymous):
    anonymous.post("/api/v1/connect/pairing-code", json={}, headers=local_token(anonymous))
    body = {"code": "ZZZZZZ", "clientId": "c", "app": {"name": "x", "version": "1"}, "origin": ORIGIN,
            "requestedPermissions": []}
    for _ in range(5):
        anonymous.post(f"{BASE}/pair", json=body, headers={"origin": ORIGIN})
    assert desk.current is None


def test_pairing_code_is_created_only_by_the_local_interface(anonymous):
    assert anonymous.post("/api/v1/connect/pairing-code", json={}).status_code == 403


def test_token_is_bound_to_its_origin_and_revocable(anonymous):
    token = paired(anonymous)
    body = {"mode": "snapshot", "profile": "symbolic", "projectId": "p", "projectName": "p"}
    assert anonymous.post(f"{BASE}/sessions", json=body, headers={**auth(token), "origin": "http://localhost:9999"}
                          ).status_code == 403
    clients = anonymous.get("/api/v1/connect").json()["clients"]
    anonymous.post(f"/api/v1/connect/clients/{clients[0]['id']}/revoke", headers=local_token(anonymous))
    assert anonymous.post(f"{BASE}/sessions", json=body, headers=auth(token)).status_code == 401


# --- Snapshots, analysis, events and audio -----------------------------------------------------------


def test_snapshots_make_one_project_with_revisions(anonymous, run_queued_job):
    token = paired(anonymous)
    session_id = open_session(anonymous, token)
    first = anonymous.post(f"{BASE}/sessions/{session_id}/snapshot", json=snapshot_envelope(session_id),
                           headers=auth(token)).json()
    assert first["accepted"] and "reason" not in first
    again = anonymous.post(f"{BASE}/sessions/{session_id}/snapshot", json=snapshot_envelope(session_id),
                           headers=auth(token)).json()
    assert "ya estaba" in again["reason"]
    anonymous.post(f"{BASE}/sessions/{session_id}/snapshot", json=snapshot_envelope(session_id, 8, 6),
                   headers=auth(token))
    with session_scope() as db:
        natives = db.query(NativeProject).filter_by(native_id="proj-demo").all()
        assert len(natives) == 1 and natives[0].latest_revision == 8
        project_id = natives[0].project_id
        job = db.query(Job).filter_by(project_id=project_id, status="queued").one()
        assert db.get(Project, project_id).source_type == "synthmate"
    run_queued_job(job.id)
    project = anonymous.get(f"/api/v1/projects/{project_id}").json()
    assert project["analysisStatus"] in ("succeeded", "partial")
    assert project["native"]["analysedRevision"] == 8
    tracks = anonymous.get(f"/api/v1/projects/{project_id}/tracks").json()
    assert any(track["key"].startswith("sm:") for track in tracks)
    native = anonymous.get(f"/api/v1/connect/projects/{project_id}").json()
    assert [r["revision"] for r in native["revisions"]] == [8, 7]


def test_events_are_stored_once_and_gaps_are_not_acknowledged(anonymous):
    token = paired(anonymous)
    session_id = open_session(anonymous, token)
    batch = example("envelope.events.batch")["payload"]
    count = len(batch["events"])
    first = envelope("events.batch", {**batch, "firstEventSequence": 1, "lastEventSequence": count}, session_id, 1)
    later = envelope("events.batch", {**batch, "firstEventSequence": count + 5,
                                      "lastEventSequence": 2 * count + 4}, session_id, 2)
    url = f"{BASE}/sessions/{session_id}/events"
    assert anonymous.post(url, json=[first, first], headers=auth(token)).json() == {"lastEventSequence": count}
    assert anonymous.post(url, json=[later], headers=auth(token)).json() == {"lastEventSequence": count}
    status = anonymous.get(f"{BASE}/sessions/{session_id}/status", headers=auth(token)).json()
    assert not contract.errors(envelope("session.status", status, session_id, 1), "envelope.schema.json")
    assert status["eventsSent"] == 2 * count


def wav_bytes(seconds: float = 0.5, rate: int = 44100) -> bytes:
    buffer = io.BytesIO()
    signal = 0.1 * np.sin(np.linspace(0, 440 * 2 * np.pi * seconds, int(rate * seconds)))
    sf.write(buffer, np.column_stack([signal, signal]), rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def test_audio_is_checked_against_its_descriptor(anonymous):
    token = paired(anonymous)
    session_id = open_session(anonymous, token)
    anonymous.post(f"{BASE}/sessions/{session_id}/snapshot", json=snapshot_envelope(session_id, 20, 1),
                   headers=auth(token))
    data = wav_bytes()
    descriptor = {**example("envelope.asset.available")["payload"]["asset"], "assetId": str(uuid.uuid4()),
                  "sessionId": session_id, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                  "durationSeconds": 0.5, "sampleRate": 44100, "channels": 2, "format": "wav-pcm16"}
    url = f"{BASE}/sessions/{session_id}/assets"

    def send(described: dict) -> int:
        files = {"descriptor": ("descriptor.json", json.dumps(described), "application/json"),
                 "file": ("../../etc/evil.wav", data, "audio/wav")}
        return anonymous.post(url, files=files, headers=auth(token)).status_code

    assert send({**descriptor, "sha256": "0" * 64}) == 422
    assert send(descriptor) == 200
    with session_scope() as db:
        asset = db.get(NativeAsset, descriptor["assetId"])
        project = db.get(NativeProject, asset.native_project_row)
    stored = storage.project_folder(project.project_id) / "assets" / asset.file_name
    assert stored.is_file() and "evil" not in asset.file_name  # MusicLens chooses names, never the client
    assert send(descriptor) == 200  # the same asset again is recognised, not stored twice


# --- Live socket and commands ----------------------------------------------------------------------


def test_live_socket_handshake_snapshot_and_confirmed_command(anonymous):
    token = paired(anonymous)
    session_id = open_session(anonymous, token)
    protocols = [contract.SOCKET_SUBPROTOCOL, f"bearer.{token}"]
    with anonymous.websocket_connect(f"ws://127.0.0.1:8765{BASE}/ws", subprotocols=protocols, headers={"origin": ORIGIN}) as ws:
        hello = example("envelope.hello")
        hello.update(sessionId=session_id, sequence=1, messageId=str(uuid.uuid4()))
        ws.send_json(hello)
        ack = ws.receive_json()
        assert not contract.errors(ack, "envelope.schema.json")
        assert ack["type"] == "hello.ack" and ack["payload"]["accepted"]
        ws.send_json(snapshot_envelope(session_id, 30, 2))
        snapshot_ack = ws.receive_json()
        assert snapshot_ack["type"] == "snapshot.ack" and snapshot_ack["payload"]["accepted"]

        outcome = {}
        request = threading.Thread(target=lambda: outcome.update(anonymous.post(
            "/api/v1/connect/commands", json={"command": "layer.mute", "params": {"layerId": "pulso", "on": True},
                                              "sessionId": session_id},
            headers=local_token(anonymous)).json()))
        request.start()
        command = ws.receive_json()
        assert not contract.errors(command, "envelope.schema.json")
        assert command["type"] == "command.request" and command["payload"]["expectedRevision"] == 30
        result = envelope("command.result", {"commandId": command["payload"]["commandId"], "status": "done",
                                             "result": {"layerId": "pulso", "on": True}, "revision": 31},
                          session_id, 3)
        ws.send_json(result)
        request.join(10)
        assert outcome["status"] == "executed" and outcome["executed"] is True


def test_commands_are_never_reported_without_confirmation(anonymous):
    token = paired(anonymous, ["read.structure", "capture.events", "control.playback"])
    session_id = open_session(anonymous, token)
    headers = local_token(anonymous)
    none = anonymous.post("/api/v1/connect/commands", json={"command": "transport.play", "sessionId": "nope"},
                          headers=headers).json()
    assert none["status"] == "disconnected" and not none["executed"]
    protocols = [contract.SOCKET_SUBPROTOCOL, f"bearer.{token}"]
    with anonymous.websocket_connect(f"ws://127.0.0.1:8765{BASE}/ws", subprotocols=protocols, headers={"origin": ORIGIN}) as ws:
        hello = copy.deepcopy(example("envelope.hello"))
        hello.update(sessionId=session_id, sequence=1, messageId=str(uuid.uuid4()))
        ws.send_json(hello)
        ws.receive_json()
        denied = anonymous.post("/api/v1/connect/commands", json={
            "command": "experiment.commit", "params": {"experimentId": "x", "as": "apply"}, "sessionId": session_id},
            headers=headers).json()
        assert denied["status"] == "rejected" and "apply.changes" in denied["reason"]
        unsupported = anonymous.post("/api/v1/connect/commands", json={
            "command": "transport.loop", "params": {"enabled": True}, "sessionId": session_id}, headers=headers).json()
        assert unsupported["status"] == "rejected"


def test_socket_refuses_without_token(anonymous):
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with anonymous.websocket_connect(f"ws://127.0.0.1:8765{BASE}/ws", subprotocols=[contract.SOCKET_SUBPROTOCOL]) as ws:
            ws.receive_json()


# --- Native analyzers --------------------------------------------------------------------------------


def native_song(anonymous, run_queued_job) -> str:
    token = paired(anonymous)
    session_id = open_session(anonymous, token)
    for revision, sequence in ((40, 1), (41, 2)):
        message = snapshot_envelope(session_id, revision, sequence)
        if revision == 41:
            message["payload"]["snapshot"]["layers"].append({**message["payload"]["snapshot"]["layers"][0],
                                                             "id": "extra", "name": "Extra"})
        anonymous.post(f"{BASE}/sessions/{session_id}/snapshot", json=message, headers=auth(token))
    with session_scope() as db:
        project_id = db.query(NativeProject).filter_by(native_id="proj-demo").one().project_id
        queued = db.query(Job).filter_by(project_id=project_id, status="queued").all()
    for job in queued:
        run_queued_job(job.id)
    return project_id


def test_native_analyzers_explain_the_instrument(anonymous, run_queued_job, song):
    project_id = native_song(anonymous, run_queued_job)
    api = f"/api/v1/projects/{project_id}/analyses"
    headers = local_token(anonymous)

    def analyse(name: str, params: dict | None = None) -> dict:
        response = anonymous.post(f"{api}/{name}", json={"params": params or {}}, headers=headers)
        assert response.status_code == 200, response.text
        return response.json()

    ecology = analyse("layer-ecology")["data"]
    bass = next(layer for layer in ecology["layers"] if layer["layerId"] == "base")
    assert bass["configuredFunction"] == {"value": "bass", "provenance": "native-configured"}
    assert analyse("loop-evolution")["data"]["loops"]
    assert analyse("scene-architecture")["data"]["scenes"][0]["name"] == "Intro"
    anatomy = analyse("synth-anatomy", {"layerId": "sm:colchon"})["data"]
    assert anatomy["instrument"]["engine"] == "subtractive" and anatomy["groups"]
    history = analyse("composition-history")["data"]
    assert any("extra" in step["layersAdded"] for step in history["steps"])
    bridge = analyse("reference-bridge", {"referenceId": song["id"]})["data"]
    assert bridge["families"] and bridge["referenceTitle"] == "Forma ABA"
    tracks = anonymous.get(f"/api/v1/projects/{project_id}/tracks").json()
    base = next(track for track in tracks if track["key"] == "sm:base")
    assert base["functions"][0]["basis"] == "native"


def test_native_analyzers_refuse_audio_projects(anonymous, song):
    response = anonymous.post(f"/api/v1/projects/{song['id']}/analyses/layer-ecology", json={"params": {}},
                              headers=local_token(anonymous))
    assert response.status_code == 422 and "SynthMate" in response.text


# --- Tools, learning and mentor permission ----------------------------------------------------------------


def tool(anonymous, name: str, arguments: dict) -> dict:
    response = anonymous.post(f"/api/v1/tools/{name}", json={"arguments": arguments}, headers=local_token(anonymous))
    assert response.status_code == 200, response.text
    return response.json()


def test_native_tools_read_what_synthmate_sent(anonymous, run_queued_job):
    project_id = native_song(anonymous, run_queued_job)
    assert any(p["projectId"] == project_id for p in tool(anonymous, "list_native_projects", {})["projects"])
    info = tool(anonymous, "get_native_project", {"projectId": project_id})
    assert info["stale"] is False and info["counts"]["layers"] >= 9
    layers = tool(anonymous, "get_native_snapshot", {"projectId": project_id, "section": "layers"})["data"]
    assert {layer["id"] for layer in layers} >= {"base", "extra"}
    steps = tool(anonymous, "compare_native_revisions", {"projectId": project_id, "revisionA": 40, "revisionB": 41})
    assert steps["steps"][0]["layersAdded"] == ["extra"]
    path = tool(anonymous, "start_learning_path", {"projectId": project_id, "pathId": "sm-anatomy"})
    assert path["session"]["title"].startswith("Ruta N1")
    assert path["presented"] is False  # no window open: never reported as shown


def test_mentor_playback_in_synthmate_needs_permission(anonymous):
    token = paired(anonymous)
    session_id = open_session(anonymous, token)
    protocols = [contract.SOCKET_SUBPROTOCOL, f"bearer.{token}"]
    with anonymous.websocket_connect(f"ws://127.0.0.1:8765{BASE}/ws", subprotocols=protocols,
                                     headers={"origin": ORIGIN}) as ws:
        hello = example("envelope.hello")
        hello.update(sessionId=session_id, sequence=1, messageId=str(uuid.uuid4()))
        ws.send_json(hello)
        ws.receive_json()
        refused = tool(anonymous, "synthmate_transport", {"action": "play", "sessionId": session_id})
        assert refused["status"] == "rejected" and "ajustes" in refused["reason"]
        anonymous.patch("/api/v1/preferences", json={"connectMentorPlayback": True}, headers=local_token(anonymous))
        outcome = {}
        thread = threading.Thread(target=lambda: outcome.update(
            tool(anonymous, "synthmate_transport", {"action": "play", "sessionId": session_id})))
        thread.start()
        request = ws.receive_json()
        assert request["payload"]["command"] == "transport.play" and "expectedRevision" not in request["payload"]
        ws.send_json(envelope("command.result", {"commandId": request["payload"]["commandId"], "status": "rejected",
                                                 "error": {"code": "busy", "message": "Recording"}}, session_id, 2))
        thread.join(10)
        assert outcome["status"] == "rejected" and outcome["executed"] is False and outcome["reason"] == "Recording"
        anonymous.patch("/api/v1/preferences", json={"connectMentorPlayback": False}, headers=local_token(anonymous))


# --- Trusted origins (SynthMate published on the web) -------------------------------------------


def test_web_origin_is_refused_until_the_person_allows_it(anonymous):
    web = "https://synthmate.example.com"
    refused = anonymous.get(f"{BASE}/health", headers={"origin": web})
    assert refused.status_code == 403 and "Ajustes" in refused.json()["detail"]
    overview = anonymous.get("/api/v1/connect").json()
    assert overview["refusedOrigins"][0]["origin"] == web

    assert anonymous.post("/api/v1/connect/origins", json={"origin": web}).status_code == 403  # needs the local token
    allowed = anonymous.post("/api/v1/connect/origins", json={"origin": web + "/"}, headers=local_token(anonymous))
    assert web in allowed.json()["trustedOrigins"]
    preflight = anonymous.options(f"{BASE}/pair", headers={"origin": web, "access-control-request-method": "POST",
                                                           "access-control-request-private-network": "true"})
    assert preflight.headers["access-control-allow-origin"] == web
    assert preflight.headers["access-control-allow-private-network"] == "true"
    still_refused = anonymous.get("/api/v1/connect").json()["refusedOrigins"]
    assert web not in [item["origin"] for item in still_refused]

    anonymous.delete("/api/v1/connect/origins", params={"origin": web}, headers=local_token(anonymous))
    assert anonymous.get(f"{BASE}/health", headers={"origin": web}).status_code == 403


@pytest.mark.parametrize("origin", ["http://synthmate.example.com", "https://synthmate.example.com/app", "https://*.example.com",
                                    "javascript:alert(1)", "https://localhost"])
def test_only_bare_https_origins_can_be_trusted(anonymous, origin):
    response = anonymous.post("/api/v1/connect/origins", json={"origin": origin}, headers=local_token(anonymous))
    assert response.status_code == 422


def test_pedagogy_on_a_short_synthmate_project_invents_nothing(anonymous, run_queued_job):
    """The native fixture is 4 s with one scene: no technique has material, and every tool says so honestly."""
    project_id = native_song(anonymous, run_queued_job)
    found = tool(anonymous, "get_compositional_insights", {"projectId": project_id, "limit": 40})
    data = found.get("data") or found
    assert data["items"] == [] and len(data["notFound"]) + len(data["skipped"]) == len(techniques.TECHNIQUES)
    script = tool(anonymous, "create_listening_script", {"projectId": project_id, "preset": "layers"})["script"]
    assert script["cues"] == 0 and "No hay ejemplos fiables" in script["limitations"][0]
    started = tool(anonymous, "start_listening_session", {"scriptId": script["id"]})
    assert started["persisted"] is True and started["delivered"] is False  # no window open
    response = anonymous.post("/api/v1/tools/transfer_technique_to_synthmate", headers=local_token(anonymous),
                              json={"arguments": {"projectId": project_id, "insightId": "ins-invented"}})
    assert response.status_code == 422


def test_native_composition_keeps_layers_as_elements(anonymous, run_queued_job, song):
    """Case A (synthetic native project): layer names and identities are facts, one layer per element.

    Identical native layers are kept apart by the engine rule tested in test_semantic (unison by natives).
    """
    project_id = native_song(anonymous, run_queued_job)
    response = anonymous.post(f"/api/v1/projects/{project_id}/analyses/composition", json={"params": {}},
                              headers=local_token(anonymous))
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    natives = [e for e in data["elements"] if e["representations"][0]["origin"] == "native"]
    assert natives, "native layers become elements"
    for element in natives:
        assert element["certainty"] == "native" and element["nameSource"] == "native"
        assert len([r for r in element["representations"] if r["origin"] == "native"]) == 1
    tracks = {t["key"]: t["label"] for t in anonymous.get(f"/api/v1/projects/{project_id}/tracks").json()}
    assert all(e["name"] == tracks[e["anchor"]] for e in natives)
    assert len({e["anchor"] for e in natives}) == len(natives)
