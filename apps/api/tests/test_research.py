"""Research laboratory: sessions without audio, logged investigations, hypotheses and the wrong-context scenario."""

import json
import re

import pytest
from musiclens_api.database import session_scope
from musiclens_api.tools import ToolContext, ToolError, call_tool


def tool(name: str, arguments: dict) -> dict:
    def no_window(*_args):
        return {"available": False, "delivered": False, "presented": False}

    with session_scope() as session:
        return call_tool(ToolContext(session, no_window, lambda _id: {"available": False}), name, arguments)


@pytest.fixture(scope="module")
def audio_project(api, fixture_folder, run_queued_job):
    """A real audio project (the ABA mix, about 110 bpm) analysed with the fallbacks: no weights needed."""
    with open(fixture_folder / "mix.wav", "rb") as handle:
        created = api.post("projects/import", files={"file": ("mix.wav", handle)}, data={"profile": "light"}).json()
    run_queued_job(created["latestJob"]["id"])
    return api.get(f"projects/{created['id']}").json()


# --- Sessions -------------------------------------------------------------------------------------------------------


def test_a_session_can_be_prepared_before_the_recording_exists(api):
    created = tool("create_research_session", {
        "title": "Says: desarrollo a partir de una idea repetitiva", "learningGoal": "Entender el desarrollo horizontal",
        "expected": {"work_title": "Says", "artist": "Nils Frahm", "year": 2013},
        "context": [{"text": "Frahm describe la pieza como un crescendo de un patrón.", "kind": "interview",
                     "source": "Entrevista", "limitations": "Habla de la versión de estudio"}],
        "questions": ["¿Cómo cambia el patrón sin cambiar de notas?"], "perspectives": ["desarrollo horizontal"]})
    session = created["session"]
    assert session["status"] == "awaiting-recording" and session["projectId"] is None
    assert session["context"][0]["category"] == "external-context"  # never evidence of the audio
    assert any("espera la grabación" in w for w in created["warnings"])
    waiting = tool("list_research_sessions", {"status": "awaiting-recording"})["sessions"]
    assert session["id"] in [s["id"] for s in waiting]
    tool("update_research_context", {"sessionId": session["id"], "status": "finished"})
    with pytest.raises(ToolError, match="sin grabación"):
        tool("update_research_context", {"sessionId": session["id"], "status": "active"})


def test_attaching_a_project_turns_expectations_into_proposals_and_keeps_user_data(api, audio_project, fixture_folder):
    pid = audio_project["id"]
    api.patch(f"projects/{pid}/identity", json={"artist": "Artista del usuario"})
    first = tool("create_research_session", {"title": "A", "expected": {"work_title": "Says", "artist": "Otro"}})
    second = tool("create_research_session", {"title": "B", "learningGoal": "Otra mirada"})
    attached = tool("attach_project_to_session", {"sessionId": first["session"]["id"], "projectId": pid})["session"]
    assert attached["status"] == "active" and attached["identityFieldsKept"] == ["artist"]
    identity = api.get(f"projects/{pid}/identity").json()
    assert identity["workTitle"] is None and identity["artist"] == "Artista del usuario"  # nothing applied silently
    assert [p["field"] for p in identity["proposals"]] == ["work_title"]
    # The other pending session is untouched, and a bound session refuses a second recording.
    assert tool("get_research_session", {"sessionId": second["session"]["id"]})["session"]["status"] == (
        "awaiting-recording")
    with open(fixture_folder / "mix.wav", "rb") as handle:
        other = api.post("projects/import", files={"file": ("otra.wav", handle)}, data={"analyse": "false"}).json()
    with pytest.raises(ToolError, match="otra grabación"):
        tool("attach_project_to_session", {"sessionId": first["session"]["id"], "projectId": other["id"]})
    api.delete(f"projects/{other['id']}")


def test_the_same_song_can_have_several_sessions(api, audio_project):
    pid = audio_project["id"]
    ids = [tool("create_research_session", {"title": title, "projectId": pid})["session"]["id"]
           for title in ("Desarrollo horizontal", "Timbre")]
    listed = tool("list_research_sessions", {"projectId": pid})["sessions"]
    assert set(ids) <= {s["id"] for s in listed}
    assert api.get(f"projects/{pid}").json()["id"] == pid  # one project, one analysis


# --- Investigations and the independent base ------------------------------------------------------------------------


def test_investigations_are_classified_by_what_they_use(audio_project):
    pid = audio_project["id"]
    base = tool("request_musical_investigation", {"projectId": pid, "analyzer": "layers", "purpose": "Lectura base"})
    assert base["investigation"]["origin"] == "independent"
    region = tool("request_musical_investigation", {"projectId": pid, "analyzer": "layers", "start": 5, "end": 15,
                                                    "purpose": "Mirar la sección A"})
    assert region["investigation"]["origin"] == "specific"
    assisted = tool("request_musical_investigation", {"projectId": pid, "analyzer": "tempo-check",
                                                      "params": {"bpm": 110}, "purpose": "Contrastar el tempo conocido"})
    assert assisted["investigation"]["origin"] == "context-assisted"
    assert any("Asistida por contexto" in w for w in assisted["warnings"])
    assert "independent" in assisted["result"]["data"]  # the independent reading travels with the candidate


def test_context_must_belong_to_the_session_that_cites_it(audio_project):
    pid = audio_project["id"]
    session = tool("create_research_session", {"title": "Contexto", "projectId": pid,
                                               "context": [{"text": "Dicen que va a 110 bpm"}]})["session"]
    ref = session["context"][0]["id"]
    ok = tool("request_musical_investigation", {"projectId": pid, "analyzer": "rhythm", "sessionId": session["id"],
                                                "contextRefs": [ref], "purpose": "Orientada por lo que se dice"})
    assert ok["investigation"]["origin"] == "context-assisted"
    with pytest.raises(ToolError, match="Contexto desconocido"):
        tool("request_musical_investigation", {"projectId": pid, "analyzer": "rhythm", "sessionId": session["id"],
                                               "contextRefs": ["x" * 36], "purpose": "No existe"})
    with pytest.raises(ToolError, match="indica también la sesión"):
        tool("request_musical_investigation", {"projectId": pid, "analyzer": "rhythm", "contextRefs": [ref],
                                               "purpose": "Sin sesión"})


def test_an_incomplete_analysis_is_logged_as_failed_with_a_reason(api, fixture_folder):
    with open(fixture_folder / "mix.wav", "rb") as handle:
        bare = api.post("projects/import", files={"file": ("bare.wav", handle)}, data={"analyse": "false"}).json()
    answer = tool("request_musical_investigation", {"projectId": bare["id"], "analyzer": "layers",
                                                    "purpose": "Antes de analizar"})
    assert answer["investigation"]["status"] == "failed" and "todavía no tiene análisis" in answer["warnings"][0]
    api.delete(f"projects/{bare['id']}")


def test_a_refined_investigation_is_compared_with_the_one_it_supersedes(audio_project):
    pid = audio_project["id"]
    first = tool("request_musical_investigation", {"projectId": pid, "analyzer": "register", "purpose": "Todo"})
    second = tool("request_musical_investigation", {"projectId": pid, "analyzer": "register", "start": 2, "end": 12,
                                                    "purpose": "Solo el arranque",
                                                    "supersedes": first["investigation"]["id"]})
    again = tool("get_investigation_result", {"investigationId": second["investigation"]["id"]})
    assert again["comparison"]["previousId"] == first["investigation"]["id"]
    assert again["comparison"]["paramsChanged"] is True and again["stale"] is False


# --- Scenario C: wrong context never changes the independent analysis ------------------------------------------------


def test_wrong_context_leaves_the_independent_analysis_intact_and_can_be_contradicted(audio_project):
    pid = audio_project["id"]
    independent = {name: json.dumps(tool("analyze_dimension", {"projectId": pid, "dimension": name})["data"],
                                    sort_keys=True) for name in ("harmony", "rhythm", "layers")}
    overview = tool("get_song_overview", {"projectId": pid})
    session = tool("create_research_session", {
        "title": "Contexto equivocado", "projectId": pid,
        "context": [{"text": "La pieza está en F# mayor a 83 bpm", "kind": "article", "source": "Reseña dudosa"}]})
    ref = session["session"]["context"][0]["id"]
    tempo = tool("request_musical_investigation", {
        "projectId": pid, "analyzer": "tempo-check", "params": {"bpm": 83}, "sessionId": session["session"]["id"],
        "contextRefs": [ref], "purpose": "¿Muestra el audio 83 bpm?"})["result"]["data"]
    key = tool("request_musical_investigation", {
        "projectId": pid, "analyzer": "key-check", "params": {"key": "F# mayor"},
        "sessionId": session["session"]["id"], "contextRefs": [ref], "purpose": "¿Es F# mayor?"})["result"]["data"]
    assert tempo["verdict"] == "not-supported" and tempo["independent"]["dominantPeriodicityBpm"]
    assert key["verdict"] != "top-ranked" and key["independent"]["best"][0]["label"] != "F# mayor"
    # The base readings are byte-identical afterwards, and served from the same cache.
    for name, before in independent.items():
        after = tool("analyze_dimension", {"projectId": pid, "dimension": name})
        assert json.dumps(after["data"], sort_keys=True) == before
    assert tool("get_song_overview", {"projectId": pid})["tempo"] == overview["tempo"]
    assert tool("get_song_overview", {"projectId": pid})["key"] == overview["key"]


def test_the_right_candidate_is_recognised_and_the_wrong_format_is_explained(audio_project):
    pid = audio_project["id"]
    right = tool("request_musical_investigation", {"projectId": pid, "analyzer": "tempo-check",
                                                   "params": {"bpm": 110}, "purpose": "Tempo conocido"})
    assert right["result"]["data"]["verdict"] in ("consistent", "metric-level")
    failed = tool("request_musical_investigation", {"projectId": pid, "analyzer": "key-check",
                                                    "params": {"key": "tonal"}, "purpose": "Mal formato"})
    assert failed["investigation"]["status"] == "failed" and "A menor" in failed["warnings"][0]


# --- Hypothesis Lab -------------------------------------------------------------------------------------------------


def test_a_hypothesis_cannot_claim_more_than_its_evidence(audio_project):
    pid = audio_project["id"]
    session = tool("create_research_session", {"title": "Hipótesis", "projectId": pid,
                                               "context": [{"text": "Dicen que es 110 bpm"}]})["session"]
    created = tool("create_musical_hypothesis", {
        "claim": "El tempo es estable a 110 bpm", "question": "¿Es estable el pulso?", "sessionId": session["id"],
        "alternatives": ["Hay un rubato leve"], "pending": ["Comparar A y B"]})["hypothesis"]
    hid = created["id"]
    assert created["status"] == "proposed" and "confidence" not in created
    assisted = tool("request_musical_investigation", {
        "projectId": pid, "analyzer": "tempo-check", "params": {"bpm": 110}, "hypothesisId": hid,
        "sessionId": session["id"], "contextRefs": [session["context"][0]["id"]], "purpose": "Contrastar"})
    tool("attach_hypothesis_evidence", {"hypothesisId": hid, "direction": "supports", "kind": "investigation",
                                        "ref": assisted["investigation"]["id"], "note": "Periodicidad compatible"})
    with pytest.raises(ToolError, match="no dependa del contexto"):
        tool("update_musical_hypothesis", {"hypothesisId": hid, "status": "supported"})
    partial = tool("update_musical_hypothesis", {"hypothesisId": hid, "status": "partially-supported",
                                                 "reason": "Solo hay lectura asistida"})["hypothesis"]
    assert partial["supporting"][0]["assisted"] is True and partial["history"][-1]["status"] == "partially-supported"
    independent = tool("request_musical_investigation", {"projectId": pid, "analyzer": "rhythm", "hypothesisId": hid,
                                                         "purpose": "Lectura base del ritmo"})
    tool("attach_hypothesis_evidence", {"hypothesisId": hid, "direction": "supports", "kind": "investigation",
                                        "ref": independent["investigation"]["id"], "note": "Tempo del mapa de pulsos"})
    supported = tool("update_musical_hypothesis", {"hypothesisId": hid, "status": "supported"})["hypothesis"]
    assert supported["statusLabel"] == "Respaldada por las evidencias disponibles"
    contra = tool("attach_hypothesis_evidence", {"hypothesisId": hid, "direction": "contradicts",
                                                 "kind": "evidence-id", "ref": "section-1", "note": "Rubato en B"})
    with pytest.raises(ToolError, match="evidencia en contra"):
        tool("update_musical_hypothesis", {"hypothesisId": hid, "status": "supported"})
    assert contra["hypothesis"]["contradicting"]


def test_user_review_needs_the_users_own_observation(audio_project):
    created = tool("create_musical_hypothesis", {"claim": "El bajo entra en B", "question": "¿Cuándo entra el bajo?",
                                                 "projectId": audio_project["id"]})["hypothesis"]
    with pytest.raises(ToolError, match="observación"):
        tool("update_musical_hypothesis", {"hypothesisId": created["id"], "status": "user-reviewed"})
    tool("record_user_observation", {"hypothesisId": created["id"], "text": "Lo oigo entrar un compás antes"})
    reviewed = tool("update_musical_hypothesis", {"hypothesisId": created["id"], "status": "user-reviewed",
                                                  "reason": "El usuario matizó"})["hypothesis"]
    assert reviewed["observations"][0]["by"] == "user-via-mentor" and reviewed["status"] == "user-reviewed"
    with pytest.raises(ToolError, match="Indica la hipótesis o la sesión"):
        tool("record_user_observation", {"text": "huérfana"})


def test_deleting_a_session_removes_its_notes_but_not_the_song(api, audio_project):
    pid = audio_project["id"]
    session = tool("create_research_session", {"title": "Efímera", "projectId": pid})["session"]
    hypothesis = tool("create_musical_hypothesis", {"claim": "Algo", "question": "¿Algo?",
                                                    "sessionId": session["id"]})["hypothesis"]
    from musiclens_api.studio import research

    with session_scope() as db:
        research.delete(db, session["id"])
    with pytest.raises(ToolError, match="No existe esa hipótesis"):
        tool("get_musical_hypotheses", {"hypothesisId": hypothesis["id"]})
    assert api.get(f"projects/{pid}").status_code == 200


def test_progress_reports_ready_for_an_analysed_project(audio_project):
    progress = tool("get_analysis_progress", {"projectId": audio_project["id"]})
    assert progress["ready"] is True and "beats" in progress["stages"]


# --- Interface routes: the user's side ------------------------------------------------------------------------------


def test_importing_into_a_waiting_session_binds_it_explicitly(api, fixture_folder):
    waiting = tool("create_research_session", {"title": "Esperando", "expected": {"work_title": "Says", "year": 2013}})
    sid = waiting["session"]["id"]
    with open(fixture_folder / "mix.wav", "rb") as handle:
        created = api.post("projects/import", files={"file": ("cap.wav", handle)},
                           data={"analyse": "false", "research_session_id": sid}).json()
    session = api.get(f"research/sessions/{sid}").json()
    assert session["status"] == "active" and session["projectId"] == created["id"]
    pending = api.get(f"projects/{created['id']}/identity").json()["proposals"]
    assert {p["field"] for p in pending} == {"work_title", "year"}  # visible suggestions, not applied data
    # A session that already has its recording refuses a second import, and the import leaves nothing behind.
    before = {p["id"] for p in api.get("projects").json()}
    with open(fixture_folder / "mix.wav", "rb") as handle:
        refused = api.post("projects/import", files={"file": ("otra.wav", handle)},
                           data={"analyse": "false", "research_session_id": sid})
    assert refused.status_code == 422 and {p["id"] for p in api.get("projects").json()} == before
    api.delete(f"projects/{created['id']}")
    assert api.get(f"research/sessions/{sid}").json()["projectId"] is None  # the session outlives the song


def test_the_user_can_review_edit_and_delete_what_the_mentor_wrote(api, audio_project):
    pid = audio_project["id"]
    made = api.post("research/sessions", json={"title": "Mía", "projectId": pid, "questions": ["¿Por qué crece?"]})
    assert made.status_code == 201 and made.json()["questions"][0]["text"] == "¿Por qué crece?"
    sid = made.json()["id"]
    hypothesis = tool("create_musical_hypothesis", {"claim": "Crece por densidad", "question": "¿Por qué crece?",
                                                    "sessionId": sid})["hypothesis"]
    hid = hypothesis["id"]
    assert api.post(f"research/hypotheses/{hid}/review", json={}).status_code == 422  # needs an observation first
    api.post(f"research/hypotheses/{hid}/observations", json={"text": "Lo noto en B"})
    reviewed = api.post(f"research/hypotheses/{hid}/review", json={"reason": "Lo he escuchado"}).json()
    assert reviewed["status"] == "user-reviewed" and reviewed["observations"][0]["by"] == "user"
    assert [h["id"] for h in api.get("research/hypotheses", params={"sessionId": sid}).json()] == [hid]
    api.patch(f"research/sessions/{sid}", json={"addConclusions": ["La densidad guía la forma"], "status": "finished"})
    assert api.get(f"research/sessions/{sid}").json()["status"] == "finished"
    assert api.delete(f"research/hypotheses/{hid}").status_code == 204
    assert api.delete(f"research/sessions/{sid}").status_code == 204
    assert api.get(f"research/sessions/{sid}").status_code == 422


# --- Selective reanalysis -------------------------------------------------------------------------------------------


def test_reanalysis_needs_permission_runs_as_a_job_and_is_compared_with_the_previous_run(api, fixture_folder,
                                                                                         run_queued_job):
    with open(fixture_folder / "mix.wav", "rb") as handle:
        created = api.post("projects/import", files={"file": ("re.wav", handle)}, data={"profile": "light"}).json()
    run_queued_job(created["latestJob"]["id"])
    pid = created["id"]
    preview = tool("request_reanalysis", {"projectId": pid, "purpose": "Repetir el pulso", "stages": ["beats"]})
    assert preview["queued"] is False
    queued = tool("request_reanalysis", {"projectId": pid, "purpose": "Repetir el pulso", "stages": ["beats"],
                                         "confirm": True, "profile": "light"})["investigation"]
    assert queued["status"] == "queued" and queued["jobId"]
    with pytest.raises(ToolError, match="análisis en curso"):
        tool("request_reanalysis", {"projectId": pid, "purpose": "Otra vez", "confirm": True})
    waiting = tool("get_investigation_result", {"investigationId": queued["id"]})
    assert waiting["investigation"]["status"] == "queued" and waiting["result"] is None
    run_queued_job(queued["jobId"])
    done = tool("get_investigation_result", {"investigationId": queued["id"]})
    assert done["investigation"]["status"] == "done"
    comparison = done["comparison"]
    assert comparison["available"] and comparison["earlierRunId"] != comparison["laterRunId"]
    assert comparison["tempo"]["before"]["bpm"] == comparison["tempo"]["after"]["bpm"]  # same input, same pulse
    assert tool("get_analysis_progress", {"projectId": pid})["ready"] is True
    api.delete(f"projects/{pid}")


# --- Mentor-directed listening ----------------------------------------------------------------------------------------


class Window:
    """A window that confirms what it is sent, like the real one."""

    def __init__(self):
        self.sent = []

    def send(self, project_id, action, payload):
        self.sent.append((project_id, action, payload))
        return {"available": True, "delivered": True, "presented": True, "status": "applied"}

    def state(self, _project_id):
        return {"available": True, "research": {"sessionId": "x"}}


def with_window(window: Window, name: str, arguments: dict) -> dict:
    with session_scope() as session:
        return call_tool(ToolContext(session, window.send, window.state), name, arguments)


def test_auditory_validation_asks_the_question_and_never_gives_the_answer(audio_project):
    pid = audio_project["id"]
    session = tool("create_research_session", {"title": "Escucha", "projectId": pid})["session"]
    hypothesis = tool("create_musical_hypothesis", {
        "claim": "La sección B suena más densa", "question": "¿Qué cambia entre A y B?", "sessionId": session["id"],
        "start": 18, "end": 30})["hypothesis"]
    window = Window()
    prepared = with_window(window, "prepare_auditory_validation", {
        "hypothesisId": hypothesis["id"], "question": "¿Cuántas capas oyes en cada fragmento?",
        "regions": [{"label": "A", "start": 2, "end": 10}, {"label": "B", "start": 20, "end": 28}]})
    assert prepared["heard"] is False and prepared["presented"] is True
    scene = window.sent[-1][2]["presentation"]
    assert [s["label"] for s in scene["sequence"]] == ["A", "B"] and scene["explanations"] == []
    assert "más densa" not in json.dumps(scene)  # the claim is not leaked into what the user reads first
    assert scene["actions"] == [] and not window.sent[-1][2].get("play")
    saved = tool("get_musical_hypotheses", {"hypothesisId": hypothesis["id"]})["hypotheses"][0]
    assert saved["validations"][0]["ref"] == prepared["presentationId"]
    assert tool("get_research_session", {"sessionId": session["id"]})["session"]["links"]["presentations"]
    # Without regions it uses the hypothesis region; without any region there is nothing to listen to.
    default = with_window(Window(), "prepare_auditory_validation", {"hypothesisId": hypothesis["id"],
                                                                     "question": "¿Qué oyes?"})
    assert default["presented"] is True
    bare = tool("create_musical_hypothesis", {"claim": "Algo", "question": "¿Algo?", "projectId": pid})["hypothesis"]
    with pytest.raises(ToolError, match="no tiene región"):
        with_window(Window(), "prepare_auditory_validation", {"hypothesisId": bare["id"], "question": "¿Qué?"})
    orphan = tool("create_musical_hypothesis", {"claim": "Sin canción", "question": "¿Cuál?"})["hypothesis"]
    with pytest.raises(ToolError, match="no tiene proyecto"):
        with_window(Window(), "prepare_auditory_validation", {"hypothesisId": orphan["id"], "question": "¿Qué?"})


def test_the_window_reports_the_research_session_to_the_mentor():
    state = with_window(Window(), "get_workspace_state", {})
    assert state["research"] == {"sessionId": "x"}


def test_a_listening_script_can_follow_the_hypotheses_and_skip_what_was_studied(api, tmp_path_factory,
                                                                                  run_queued_job):
    from musiclens_engine import fixtures

    folder = fixtures.write_fixture("pedagogy", tmp_path_factory.mktemp("pedagogy"))
    with open(folder / "reference.mid", "rb") as handle:
        made = api.post("projects/import", files={"file": ("p.mid", handle)}).json()
    run_queued_job(made["latestJob"]["id"])
    pid = made["id"]
    plain = tool("create_listening_script", {"projectId": pid, "preset": "development"})
    assert plain["personalised"] is False
    cues = api.get(f"listening-scripts/{plain['script']['id']}").json()["cues"]
    studied = cues[0]["techniqueId"]
    session = tool("create_research_session", {"title": "Guion", "projectId": pid})["session"]
    target = cues[-1]["perceive"]
    hypothesis = tool("create_musical_hypothesis", {
        "claim": "Pasa algo aquí", "question": "¿Qué pasa?", "sessionId": session["id"],
        "start": target["start"], "end": target["end"]})["hypothesis"]
    custom = tool("create_listening_script", {"projectId": pid, "preset": "development", "sessionId": session["id"],
                                              "hypothesisIds": [hypothesis["id"]], "skipTechniques": [studied]})
    assert custom["personalised"] is True
    personalised = api.get(f"listening-scripts/{custom['script']['id']}").json()
    assert all(cue["techniqueId"] != studied for cue in personalised["cues"])
    assert any("personalizado" in limitation for limitation in personalised["limitations"])
    assert custom["script"]["id"] in tool("get_research_session", {"sessionId": session["id"]})["session"]["links"][
        "scripts"]


# --- Guide and honesty about what the mentor perceives -----------------------------------------------------------------


def test_audio_access_is_unknown_until_declared_and_the_guide_names_real_tools(api):
    from musiclens_api.studio import resources
    from musiclens_api.tools import TOOLS

    session = tool("create_research_session", {"title": "Acceso"})["session"]
    assert tool("get_research_session", {"sessionId": session["id"]})["auditoryAccess"]["access"] == "unknown"
    declared = tool("declare_audio_access", {"access": "descriptors", "note": "solo texto"})["auditoryAccess"]
    assert declared["access"] == "descriptors" and "nunca «he oído»" in declared["meaning"]
    assert tool("get_research_session", {"sessionId": session["id"]})["auditoryAccess"]["access"] == "descriptors"
    tool("declare_audio_access", {"access": "unknown"})
    # Every tool the research guide and prompts mention must exist, so the mentor is never sent to a missing tool.
    names = set(TOOLS)
    text = resources.RESEARCH_GUIDE + " ".join(task for _, task in resources.RESEARCH_PROMPTS.values())
    mentioned = set(re.findall(r"\b([a-z]+(?:_[a-z]+)+)\b", text))
    missing = {m for m in mentioned if m not in names and m not in {"context_assisted"}}
    assert not missing, missing
    assert "musiclens://guide/research-lab" in resources.static_resources()
    assert "musiclens://capabilities/client-audio" in resources.static_resources()


def test_items_made_elsewhere_can_be_referenced_from_a_session(api):
    item_id = "11111111-1111-4111-8111-111111111111"
    session = tool("create_research_session", {"title": "Vínculos"})["session"]
    linked = tool("link_to_research_session", {"sessionId": session["id"], "kind": "findings", "itemId": item_id})
    assert linked["session"]["findings"] == [item_id]
    tool("link_to_research_session", {"sessionId": session["id"], "kind": "findings", "itemId": item_id})
    assert tool("get_research_session", {"sessionId": session["id"]})["session"]["links"]["findings"] == [item_id]
    with pytest.raises(ToolError):
        tool("link_to_research_session", {"sessionId": session["id"], "kind": "nonsense", "itemId": item_id})


def test_a_checkpoint_needs_permission_survives_for_another_conversation_and_the_user_can_delete_it(api):
    session = tool("create_research_session", {"title": "Progreso"})["session"]
    data = {"sessionId": session["id"], "summary": "Entendió la repetición con variación", "learned": ["Capas"],
            "studiedTechniques": ["layered-entry"], "nextStep": "Probar en SynthMate"}
    preview = tool("save_learning_checkpoint", data)
    assert preview["saved"] is False and tool("get_research_session", {"sessionId": session["id"]})["session"][
        "checkpoints"] == []
    saved = tool("save_learning_checkpoint", {**data, "confirm": True})["checkpoint"]
    # Another conversation finds the session and what was already covered.
    assert tool("list_research_sessions", {})["sessions"]
    resumed = tool("get_research_session", {"sessionId": session["id"]})["session"]
    assert resumed["checkpoints"][0]["nextStep"] == "Probar en SynthMate"
    assert research_studied(session["id"]) == ["layered-entry"]
    assert api.get(f"research/sessions/{session['id']}").json()["checkpoints"][0]["id"] == saved["id"]
    assert api.delete(f"research/sessions/{session['id']}/checkpoints/{saved['id']}").status_code == 204
    assert api.delete(f"research/sessions/{session['id']}/checkpoints/{saved['id']}").status_code == 422
    assert api.get(f"research/sessions/{session['id']}").json()["checkpoints"] == []


def research_studied(session_id: str) -> list[str]:
    from musiclens_api.studio import research

    with session_scope() as session:
        return research.studied_techniques(session, session_id)


# --- Scenario F: own work, no title, no stable pulse ---------------------------------------------------------------------


def test_own_music_without_title_artist_or_stable_pulse_is_still_investigated_honestly(api, tmp_path_factory,
                                                                                         run_queued_job):
    from musiclens_engine import fixtures

    folder = fixtures.write_fixture("no_pulse", tmp_path_factory.mktemp("nopulse"))
    with open(folder / "mix.wav", "rb") as handle:
        created = api.post("projects/import", files={"file": ("take 3.wav", handle)}, data={"profile": "light"}).json()
    run_queued_job(created["latestJob"]["id"])
    pid = created["id"]
    # No metadata anywhere: the work has a usable name, and nothing was invented for it.
    assert api.get(f"projects/{pid}/identity").json()["workTitle"] in (None, "")
    listed = tool("list_projects", {})["items"]
    assert next(p for p in listed if p["id"] == pid)["displayTitle"]
    # A tempo candidate for audio without a pulse is not confirmed, and the answer says why.
    session = tool("create_research_session", {"title": "Mi toma", "projectId": pid})["session"]
    answer = tool("request_musical_investigation", {"projectId": pid, "analyzer": "tempo-check", "sessionId": session["id"],
                                                    "params": {"bpm": 120}, "purpose": "¿Tiene pulso de 120?"})
    assert answer["investigation"]["summary"]["verdict"] in ("not-supported", "insufficient")
    assert "no es el pulso percibido" in " ".join(answer["warnings"])
    # The hypothesis cannot be marked supported on that evidence.
    hypothesis = tool("create_musical_hypothesis", {"claim": "Pulso fijo de 120", "question": "¿Pulso?",
                                                    "sessionId": session["id"], "projectId": pid})["hypothesis"]
    tool("attach_hypothesis_evidence", {"hypothesisId": hypothesis["id"], "direction": "supports",
                                        "kind": "investigation", "ref": answer["investigation"]["id"]})
    with pytest.raises(ToolError):
        tool("update_musical_hypothesis", {"hypothesisId": hypothesis["id"], "status": "supported", "reason": "Seguro"})
    api.delete(f"projects/{pid}")
