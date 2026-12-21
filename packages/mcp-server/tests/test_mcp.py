"""Integration with the official SDK client over a real stdio subprocess and over HTTP."""

import asyncio
import json
import os
import sys
import threading

import httpx
import pytest
from mcp import StdioServerParameters
from mcp.client.client import Client
from mcp.client.stdio import stdio_client
from musiclens_api.config import get_settings
from musiclens_api.main import app
from musiclens_api.services.storage import access_token
from musiclens_api.tools import TOOLS
from musiclens_mcp.server import http_app

pytestmark = pytest.mark.anyio


def connect():
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "musiclens_mcp.server"],
        env={k: v for k, v in os.environ.items() if k.startswith("MUSICLENS_") or k in ("PATH", "HOME", "TMPDIR")},
    )
    return Client(stdio_client(parameters))


async def call(client, name, **arguments):
    result = await client.call_tool(name, arguments)
    return result.is_error, json.loads(result.content[0].text) if not result.is_error else result.content[0].text


async def test_every_tool_is_listed_with_a_schema(song):
    async with connect() as client:
        tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == set(TOOLS)
    names = {t.name for t in tools}
    # Every family of the specification is discoverable.
    for required in ("get_project_context", "analyze_dimension", "open_workspace", "play_region",
                     "create_experiment", "start_learning_path", "present_analysis", "validate_presentation",
                     "restore_presentation", "audition_frequency_band", "get_command_status"):
        assert required in names
    assert all(t.input_schema["type"] == "object" for t in tools)


async def test_reading_returns_evidence_units_and_pages(song):
    async with connect() as client:
        _, projects = await call(client, "list_projects")
        assert song["id"] in [p["id"] for p in projects["items"]]
        _, overview = await call(client, "get_song_overview", projectId=song["id"])
        assert [s["label"][0] for s in overview["sections"]] == ["A", "B", "A"]
        assert overview["units"]["time"] == "s"
        _, chords = await call(client, "get_chord_progression", projectId=song["id"], limit=5)
        assert (len(chords["items"]), chords["nextOffset"]) == (5, 5)
        _, evidence = await call(client, "get_evidence", projectId=song["id"], evidenceId=chords["evidenceIds"][0])
        assert evidence["evidence"]["label"] == chords["items"][0]["label"]
        ids = [s["id"] for s in overview["sections"]]
        _, difference = await call(client, "compare_sections", projectId=song["id"], sectionA=ids[0], sectionB=ids[1])
        assert difference["added"]
        for name in ("get_tracks", "detect_motifs", "get_arrangement_events", "get_spectral_changes"):
            failed, result = await call(client, name, projectId=song["id"])
            assert not failed
            assert "warnings" in result
        failed, rhythm = await call(client, "get_rhythm_analysis", projectId=song["id"], start=17.4, end=34.8)
        assert not failed
        assert rhythm["layers"]


async def test_limits_and_errors_are_readable(song):
    async with connect() as client:
        failed, message = await call(
            client, "get_notes", projectId=song["id"], trackKey="midi-file:0", start=0, end=500
        )
        assert failed
        assert "120" in message
        failed, _ = await call(client, "get_song_overview", projectId="../../etc/passwd")
        assert failed
        failed, _ = await call(client, "get_section", projectId=song["id"], sectionId="nope")
        assert failed


async def test_writing_needs_confirmation(song, api):
    async with connect() as client:
        _, preview = await call(client, "save_annotation", projectId=song["id"], start=2, body="Desde MCP")
        assert preview["saved"] is False
        assert api.get("annotations", params={"projectId": song["id"]}).json() == []
        _, saved = await call(client, "save_annotation", projectId=song["id"], start=2, body="Desde MCP", confirm=True)
    stored = api.get("annotations", params={"projectId": song["id"]}).json()
    assert [(a["id"], a["author"]) for a in stored] == [(saved["annotationId"], "mentor")]
    api.delete(f"annotations/{saved['annotationId']}")


async def test_interface_tools_report_a_closed_app(song, monkeypatch):
    monkeypatch.setenv("MUSICLENS_PORT", "9")
    async with connect() as client:
        failed, result = await call(client, "seek", projectId=song["id"], time=3)
    assert not failed
    assert result["available"] is False
    assert "make start" in result["reason"]


async def test_access_can_be_disabled(song, api):
    api.patch("preferences", json={"mcpEnabled": False})
    try:
        async with connect() as client:
            failed, message = await call(client, "list_projects")
            assert failed
            assert "desactivado" in message
    finally:
        api.patch("preferences", json={"mcpEnabled": True})


async def test_prompts_and_resources(song):
    async with connect() as client:
        prompts = {p.name for p in (await client.list_prompts()).prompts}
        # 4 general + 10 learning paths + 10 native paths + 8 SynthMate prompts + 4 research prompts
        assert "escucha_guiada" in prompts and "sm_experimento" in prompts and "ruta_10_estudio_breve" in prompts and "guiame_escuchando" in prompts and len(prompts) == 53 and "investigar_obra" in prompts
        prompt = await client.get_prompt("escucha_guiada", {"projectId": song["id"]})
        assert song["id"] in prompt.messages[0].content.text
        resources = (await client.list_resources()).resources
        uri = next(r.uri for r in resources if song["id"] in str(r.uri))
        content = await client.read_resource(uri)
        assert json.loads(content.contents[0].text)["projectId"] == song["id"]
        uris = {str(r.uri) for r in resources}
        for static in ("musiclens://guide/mentor", "musiclens://schema/presentation", "musiclens://catalog/dimensions",
                       "musiclens://taxonomy/functions", "musiclens://workspace/current",
                       "musiclens://guide/synthmate-mentor", "musiclens://connect/protocol",
                       "musiclens://guide/research-lab", "musiclens://capabilities/client-audio"):
            assert static in uris
        guide = await client.read_resource("musiclens://guide/mentor")
        assert "evidencias" in guide.contents[0].text


@pytest.fixture
def running_app(monkeypatch):
    """The real API on a free port, so commands cross the interface bus."""
    import uvicorn

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started and thread.is_alive():
        thread.join(0.05)
    assert server.started, "this environment does not allow binding a local port"
    port = server.servers[0].sockets[0].getsockname()[1]
    monkeypatch.setenv("MUSICLENS_PORT", str(port))
    yield f"http://127.0.0.1:{port}/api/v1"
    server.should_exit = True
    thread.join(10)


async def test_actions_reach_the_open_window_and_are_confirmed(song, running_app):
    received = []
    headers = {"x-musiclens-token": access_token()}
    async with httpx.AsyncClient(trust_env=False, timeout=20, headers=headers) as window:
        state = {"projectId": song["id"], "selection": {"start": 1, "end": 4, "trackKeys": ["midi-file:0"]}}
        await window.put(f"{running_app}/ui/test-window", json=state)

        async def listen():
            async with window.stream("GET", f"{running_app}/ui/test-window/commands") as stream:
                async for line in stream.aiter_lines():
                    if line.startswith("data: "):
                        command = json.loads(line[6:])
                        received.append(command)
                        await window.post(f"{running_app}/ui/commands/{command['id']}/ack", json={"ok": True})

        listener = asyncio.create_task(listen())
        await asyncio.sleep(0.5)
        async with connect() as client:
            _, selection = await call(client, "get_selection")
            assert selection["selection"]["end"] == 4
            _, looped = await call(client, "loop_region", projectId=song["id"], start=2, end=6)
            assert looped["delivered"] is True
            failed, _ = await call(client, "seek", projectId=song["id"], time=9999)
            assert failed
        listener.cancel()
    assert [(c["action"], c["arguments"]) for c in received] == [("transport.loop", {"start": 2.0, "end": 6.0})]
    assert received[0]["version"] == 2 and received[0]["expiresAt"] > 0


async def test_a_scene_is_persisted_and_reported_only_when_the_window_confirms(song, running_app):
    headers = {"x-musiclens-token": access_token()}
    scene = {"projectId": song["id"], "title": "Capas", "workspace": "layers", "region": {"start": 0, "end": 8},
             "loop": True, "sequence": [{"label": "Mezcla", "source": "original"}]}
    async with httpx.AsyncClient(trust_env=False, timeout=30, headers=headers) as window:
        await window.put(f"{running_app}/ui/scene-window", json={"projectId": song["id"]})
        answer = {"ok": True}

        async def listen():
            async with window.stream("GET", f"{running_app}/ui/scene-window/commands") as stream:
                async for line in stream.aiter_lines():
                    if line.startswith("data: ") and answer is not None:
                        command = json.loads(line[6:])
                        await window.post(f"{running_app}/ui/commands/{command['id']}/ack",
                                          json={**answer, "applied": {"workspace": "layers"}})

        listener = asyncio.create_task(listen())
        await asyncio.sleep(0.5)
        async with connect() as client:
            _, shown = await call(client, "present_analysis", presentation=scene)
            assert shown["presented"] is True and shown["persisted"] is True
            assert shown["applied"] == {"workspace": "layers"}
            _, status = await call(client, "get_command_status", commandId=shown["commandId"])
            assert status["status"] == "applied"
            # A window that does not answer: the scene is stored but not reported as presented.
            answer = None
            _, silent = await call(client, "present_analysis", presentation=scene)
            assert silent["persisted"] is True and silent["presented"] is False and silent["status"] == "expired"
            invalid, _ = await call(client, "present_analysis", presentation={**scene, "workspace": "javascript"})
            assert invalid
        listener.cancel()


async def test_interface_tools_without_a_window_say_so(song, running_app):
    async with connect() as client:
        _, result = await call(client, "open_workspace", projectId=song["id"], workspace="harmony")
    assert result["presented"] is False and result["available"] is False


async def test_http_transport_needs_the_token(song):
    transport = httpx.ASGITransport(app=http_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8766") as client:
        assert (await client.post("/mcp", json={})).status_code == 401
    assert get_settings().host == "127.0.0.1"


async def test_research_tools_work_over_the_real_protocol(song):
    async with connect() as client:
        failed, created = await call(client, "create_research_session", title="Says", learningGoal="Desarrollo",
                                     expected={"work_title": "Says"})
        assert not failed and created["session"]["status"] == "awaiting-recording"
        sid = created["session"]["id"]
        failed, hypothesis = await call(client, "create_musical_hypothesis", claim="Crece por capas",
                                        question="¿Cómo crece?", sessionId=sid)
        assert not failed and hypothesis["hypothesis"]["status"] == "proposed"
        # A readable error, not a stack trace, when the record cannot back the status up.
        failed, error = await call(client, "update_musical_hypothesis", hypothesisId=hypothesis["hypothesis"]["id"],
                                   status="supported")
        assert failed and "evidencia" in error
        failed, listed = await call(client, "list_research_sessions", status="awaiting-recording")
        assert sid in [s["id"] for s in listed["sessions"]]
        failed, result = await call(client, "request_musical_investigation", projectId=song["id"],
                                    analyzer="tempo-check", params={"bpm": 120}, purpose="Contrastar un tempo")
        assert not failed and result["investigation"]["origin"] == "context-assisted"
        failed, delete = await call(client, "get_research_session", sessionId=sid)
        assert not failed and delete["session"]["hypotheses"]
