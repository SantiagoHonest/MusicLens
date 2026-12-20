"""Mentor against a local stand-in for Ollama's HTTP API: protocol, tools, limits and failures."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from musiclens_api.config import get_settings
from musiclens_api.services import mentor


class FakeOllama(BaseHTTPRequestHandler):
    tools_supported = True
    silent_with_tools = False
    requests = []

    def log_message(self, *_):
        pass

    def reply(self, payload):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.reply(json.dumps({"models": [{"name": "mini", "size": 1}]}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path == "/api/show":
            capabilities = ["completion", "tools"] if self.tools_supported else ["completion"]
            return self.reply(json.dumps({"capabilities": capabilities}).encode())
        FakeOllama.requests.append(body)
        if body.get("tools") and self.silent_with_tools:
            # What gemma4 did in Ollama 0.40: the budget runs out and nothing reaches the client.
            parts = [{"message": {"content": ""}, "done": True, "done_reason": "length"}]
        elif body.get("tools") and body["messages"][-1]["role"] == "user":
            call = {
                "function": {
                    "name": "get_song_overview",
                    "arguments": {"projectId": "00000000-0000-0000-0000-000000000000"},
                }
            }
            parts = [{"message": {"tool_calls": [call]}}]
        else:
            parts = [{"message": {"content": "Medición: "}}, {"message": {"content": "[0:17] entra la batería."}}]
        return self.reply(b"".join(json.dumps(p).encode() + b"\n" for p in parts))


@pytest.fixture
def ollama(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(get_settings(), "ollama_url", f"http://127.0.0.1:{server.server_port}")
    FakeOllama.requests, FakeOllama.tools_supported, FakeOllama.silent_with_tools = [], True, False
    yield FakeOllama
    server.shutdown()


def ask(api, song, text="¿Qué cambia?"):
    session = api.post("sessions", json={"projectId": song["id"]}).json()
    body = {"content": text, "model": "mini", "selection": {"start": 0, "end": 20}}
    response = api.post(f"sessions/{session['id']}/messages", json=body)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    return session, response, events


def test_without_ollama_the_mentor_says_so(api, song):
    assert api.get("mentor/status").json()["running"] is False
    _, response, _ = ask(api, song)
    assert response.status_code == 503


def test_answer_with_tools_is_streamed_and_stored(api, song, ollama):
    session, _, events = ask(api, song)
    assert [e["type"] for e in events] == ["tool", "token", "token", "done"]
    assert events[0]["ok"]  # the model sent another projectId; the server forces the open song
    tool_result = json.loads(ollama.requests[1]["messages"][-1]["content"])
    assert tool_result["projectId"] == song["id"]
    messages = api.get(f"sessions/{session['id']}/messages").json()
    assert messages[1]["content"] == "Medición: [0:17] entra la batería."
    assert messages[1]["details"]["tools"][0]["name"] == "get_song_overview"


def test_model_without_tools_gets_the_selection_as_context(api, song, ollama):
    ollama.tools_supported = False
    _, _, events = ask(api, song)
    assert [e["type"] for e in events] == ["token", "token", "done"]
    request = ollama.requests[0]
    assert "tools" not in request
    system = request["messages"][0]["content"]
    assert "Selección del usuario" in system
    assert "No dispones de herramientas" in system


def test_mentor_context_marks_the_title_as_data(api, song):
    from musiclens_api.database import session_scope
    from musiclens_api.services.library import Song

    with session_scope() as session:
        context = mentor.build_context(Song(session, song["id"]), None)
    assert "Título (dato)" in context


def test_silent_tool_round_is_answered_again_without_tools(api, song, ollama):
    ollama.silent_with_tools = True
    session, _, events = ask(api, song)
    assert [e["type"] for e in events] == ["token", "token", "done"]
    assert "tools" in ollama.requests[0] and "tools" not in ollama.requests[1]
    assert ollama.requests[0]["options"]["num_predict"] == mentor.MAX_ANSWER_TOKENS
    messages = api.get(f"sessions/{session['id']}/messages").json()
    assert messages[1]["details"]["interrupted"] is False
