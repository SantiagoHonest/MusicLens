"""Composition Insights, Story and Relationships against fixtures with ground truth.

Positive tests: every technique a fixture was composed to show is detected over its range.
Negative tests: techniques a fixture does not contain are not emitted."""

import json

import pytest
from musiclens_api.database import session_scope
from musiclens_api.services.library import Song
from musiclens_api.studio import analyzers, insights, techniques
from musiclens_engine import fixtures


def _import(api, run_queued_job, folder, source: str, title: str) -> dict:
    with open(folder / source, "rb") as handle:
        project = api.post("projects/import", files={"file": (source, handle)},
                           data={"title": title, "profile": "light"}).json()
    run_queued_job(project["latestJob"]["id"])
    truth = json.loads((folder / "truth.json").read_text())
    return {"id": project["id"], "truth": truth}


@pytest.fixture(scope="module")
def pedagogy(api, run_queued_job, tmp_path_factory):
    folder = fixtures.write_fixture("pedagogy", tmp_path_factory.mktemp("pedagogy"))
    return _import(api, run_queued_job, folder, "reference.mid", "Pedagogía")


@pytest.fixture(scope="module")
def sweep(api, run_queued_job, tmp_path_factory):
    folder = fixtures.write_fixture("timbre_sweep", tmp_path_factory.mktemp("sweep"))
    return _import(api, run_queued_job, folder, "mix.wav", "Barrido tímbrico")


def _overlaps(item: dict, expected: dict) -> bool:
    return item["start"] < expected["end"] and item["end"] > expected["start"]


def _assert_truth(api, project: dict) -> list[dict]:
    found = api.get(f"projects/{project['id']}/insights").json()["insights"]
    for expected in project["truth"]["expected"]:
        matches = [i for i in found if i["techniqueId"] == expected["technique"] and _overlaps(i, expected)]
        assert matches, f"{expected['technique']} not detected over {expected['start']:.1f}-{expected['end']:.1f}"
    emitted = {i["techniqueId"] for i in found}
    for technique in project["truth"]["absent"]:
        assert technique not in emitted, f"{technique} emitted but the fixture does not contain it"
    return found


def test_pedagogy_fixture_meets_its_ground_truth(api, pedagogy):
    _assert_truth(api, pedagogy)


def test_timbre_sweep_is_found_in_audio_and_nothing_harmonic_is_invented(api, sweep):
    found = _assert_truth(api, sweep)
    timbral = next(i for i in found if i["techniqueId"] == "timbral-development")
    assert any(f["provenance"] == "audio-measured" for f in timbral["facts"])


def test_every_insight_carries_the_pedagogical_contract(api, pedagogy):
    known = {t["id"] for t in techniques.catalog()["techniques"]}
    for item in api.get(f"projects/{pedagogy['id']}/insights").json()["insights"]:
        assert item["techniqueId"] in known
        assert item["status"] in ("insight", "question")
        assert item["start"] < item["end"]
        assert item["facts"] and all(f["provenance"] for f in item["facts"])
        assert item["hypotheses"] and item["question"] and item["uncertainty"]
        assert item["perspectives"] and item["visualization"]["visualization"]


def test_insight_ids_are_stable_between_reads(api, pedagogy):
    first = [i["id"] for i in api.get(f"projects/{pedagogy['id']}/insights").json()["insights"]]
    with session_scope() as session:
        again = [i["id"] for i in insights.run_insights(Song(session, pedagogy["id"]), {})["insights"]]
    assert first == again and len(set(first)) == len(first)


def test_filters_by_technique_and_range(api, pedagogy):
    url = f"projects/{pedagogy['id']}/insights"
    only = api.get(url, params={"technique": "silence-contrast"}).json()["insights"]
    assert only and {i["techniqueId"] for i in only} == {"silence-contrast"}
    early = api.get(url, params={"start": 0, "end": 5}).json()["insights"]
    assert all(i["start"] < 5 for i in early)


def test_feedback_persists_hides_rejected_and_renames(api, pedagogy):
    url = f"projects/{pedagogy['id']}/insights"
    target = api.get(url).json()["insights"][0]
    saved = api.patch(f"{url}/{target['id']}", json={"status": "confirmed", "title": "Mi lectura"})
    assert saved.status_code == 200
    renamed = next(i for i in api.get(url).json()["insights"] if i["id"] == target["id"])
    assert renamed["title"] == "Mi lectura" and renamed["feedback"]["status"] == "confirmed"
    api.patch(f"{url}/{target['id']}", json={"status": "rejected"})
    assert target["id"] not in {i["id"] for i in api.get(url).json()["insights"]}
    api.patch(f"{url}/{target['id']}", json={"status": "unsure"})
    assert api.patch(f"{url}/ins-unknown", json={"status": "confirmed"}).status_code == 422
    assert api.patch(f"{url}/{target['id']}", json={"status": "perhaps"}).status_code == 422


def test_saving_an_insight_creates_a_reopenable_finding(api, pedagogy):
    url = f"projects/{pedagogy['id']}/insights"
    target = api.get(url, params={"technique": "silence-contrast"}).json()["insights"][0]
    finding = api.post(f"{url}/{target['id']}/save", json={"reflection": "Lo probaré en mi tema"}).json()
    assert finding["evidence"]["insightId"] == target["id"]
    assert finding["concept"] == target["concept"] and finding["start"] == target["start"]
    api.delete(f"findings/{finding['id']}")


def test_technique_registry_is_complete():
    data = techniques.catalog()
    assert data["version"] and len(data["techniques"]) >= 14
    for item in data["techniques"]:
        for key in ("id", "concept", "perspectives", "question", "method", "counterexamples", "limits", "transfer"):
            assert item[key], (item["id"], key)
        assert set(item["perspectives"]) <= {p["id"] for p in data["perspectives"]}


def test_story_answers_what_stays_appears_and_leaves(pedagogy):
    with session_scope() as session:
        data = analyzers.run_cached(Song(session, pedagogy["id"]), "story", {})["data"]
    scales = {e["scale"] for e in data["events"]}
    assert {"macro", "meso", "micro"} <= scales
    assert any(e["type"] == "silence" for e in data["events"])
    assert set(data["answers"]) >= {"stays", "appears", "leaves", "sectionReturns"}
    assert len({e["id"] for e in data["events"]}) == len(data["events"])


def test_relationships_describe_pairs_without_judging(pedagogy):
    with session_scope() as session:
        data = analyzers.run_cached(Song(session, pedagogy["id"]), "relationships", {})["data"]
    assert data["pairs"]
    pair = data["pairs"][0]
    assert len(pair["tracks"]) == 2 and pair["sentences"]
    for word in ("error", "defecto", "mal "):
        assert all(word not in s.lower() for s in pair["sentences"])


def test_relationships_need_two_layers(sweep):
    with session_scope() as session, pytest.raises(analyzers.AnalyzerError):
        analyzers.run_cached(Song(session, sweep["id"]), "relationships", {})


# --- Guided tour -----------------------------------------------------------------------------


def test_tour_has_eight_stops_with_recognition_backed_by_data(api, pedagogy):
    paths = {p["id"]: p for p in api.get("learning/paths").json()}
    assert paths["recorrido"]["kind"] == "tour" and paths["estudio-breve"]["kind"] == "short"
    session = api.post(f"projects/{pedagogy['id']}/learning", json={"pathId": "recorrido"}).json()
    steps = session["steps"]
    assert [s["stop"]["number"] for s in steps] == list(range(1, 9))
    assert all(s["skipped"] is None for s in steps)
    exercises = [s["recognition"] for s in steps if s["recognition"]]
    assert exercises and all(any(o["supported"] for o in e["options"]) and e["evidence"] for e in exercises)
    entries = next(s for s in steps if s["stop"]["number"] == 6)["recognition"]
    assert {o["label"] for o in entries["options"] if o["supported"]} >= {"drums"}
    assert all(r in paths for s in steps for r in s["related"])


def test_tour_skips_or_adapts_what_the_song_cannot_offer(api, sweep):
    steps = api.post(f"projects/{sweep['id']}/learning", json={"pathId": "recorrido"}).json()["steps"]
    by_stop = {s["stop"]["number"]: s for s in steps}
    assert by_stop[4]["skipped"] and by_stop[6]["skipped"]  # one audio layer, one section
    assert by_stop[3]["adapted"] and all(not item.get("solo") for item in by_stop[3]["presentation"]["sequence"])
    assert by_stop[2]["recognition"]["options"][3]["supported"] is True  # the timbre transformation


def test_short_session_replaces_the_separate_study_mode(api, pedagogy):
    steps = api.post(f"projects/{pedagogy['id']}/learning", json={"pathId": "estudio-breve"}).json()["steps"]
    assert len(steps) == 5 and steps[0]["reveal"] and steps[-1]["completion"] == "answered"


def test_saved_findings_remember_their_analysis_context(api, pedagogy):
    finding = api.post(f"projects/{pedagogy['id']}/findings", json={"title": "Nota"}).json()
    context = finding["evidence"]["context"]
    project = api.get(f"projects/{pedagogy['id']}").json()
    assert context["runId"] == project["activeRunId"] and context["corrections"] == 0
    api.delete(f"findings/{finding['id']}")


# --- Listening scripts ------------------------------------------------------------------------


def test_listening_script_timing_follows_each_phenomenon(api, pedagogy, sweep):
    script = api.post(f"projects/{pedagogy['id']}/listening-scripts", json={"preset": "development"}).json()
    assert script["cues"] and script["stale"] is False
    starts = [c["perceive"]["start"] for c in script["cues"]]
    assert starts == sorted(starts)
    for cue in script["cues"]:
        if cue["anticipate"]:
            assert cue["anticipate"]["end"] <= cue["perceive"]["start"] + 1e-6
        assert cue["understand"]["start"] >= cue["perceive"]["start"]
    gradual = api.post(f"projects/{sweep['id']}/listening-scripts", json={"preset": "enjoy"}).json()["cues"]
    timbre = next(c for c in gradual if c["kind"] == "gradual")
    length = timbre["phenomenon"]["end"] - timbre["phenomenon"]["start"]
    assert timbre["understand"]["start"] >= timbre["phenomenon"]["start"] + 0.5 * length  # not at its first seconds


def test_listening_script_says_when_there_is_nothing_reliable(api, sweep):
    script = api.post(f"projects/{sweep['id']}/listening-scripts", json={"preset": "layers"}).json()
    assert script["cues"] == [] and "No hay ejemplos fiables" in script["limitations"][0]


def test_training_hides_answers_until_revealed(api, pedagogy):
    cues = api.post(f"projects/{pedagogy['id']}/listening-scripts", json={"preset": "ear"}).json()["cues"]
    assert cues and all(c["reveal"] == "after-listening" and c["perceiveText"] == "" for c in cues)
    assert all(c["anticipateText"] == c["question"] for c in cues)


def test_listening_script_edit_state_staleness_and_regeneration(api, pedagogy):
    script = api.post(f"projects/{pedagogy['id']}/listening-scripts", json={"preset": "enjoy"}).json()
    url = f"listening-scripts/{script['id']}"
    cue = script["cues"][0]
    bad = {**cue, "phenomenon": {"start": 10, "end": 5}}
    assert api.patch(url, json={"cues": [bad]}).status_code == 422
    assert api.patch(url, json={"cues": [cue, cue]}).status_code == 422
    edited = api.patch(url, json={"title": "Mi escucha", "cues": [{**cue, "enabled": False}],
                                  "state": {"seen": [cue["id"]], "junk": 1}}).json()
    assert edited["title"] == "Mi escucha" and edited["generator"] == "user" and edited["state"] == {"seen": [cue["id"]]}
    track = next(t for t in api.get(f"projects/{pedagogy['id']}/tracks").json() if t["key"] != "original")
    api.post(f"projects/{pedagogy['id']}/corrections",
             json={"kind": "track.update", "payload": {"trackKey": track["key"], "label": "Otra"}})
    assert api.get(url).json()["stale"] is True
    regenerated = api.post(f"{url}/regenerate").json()
    assert regenerated["stale"] is False and regenerated["title"] == "Mi escucha"
    api.post(f"projects/{pedagogy['id']}/corrections/undo")
    assert api.delete(url).status_code == 204 and api.get(url).status_code == 404


def test_a_result_stored_meanwhile_by_another_request_is_kept(api, pedagogy):
    """Two views computing the same analysis at once must not fail on the cache's unique key."""
    from musiclens_api.database import session_scope
    from musiclens_api.models import DerivedResult
    from musiclens_api.services.library import Song
    from musiclens_api.studio import analyzers

    with session_scope() as first, session_scope() as second:
        song_a, song_b = Song(first, pedagogy["id"]), Song(second, pedagogy["id"])
        analyzer = analyzers.resolve("development")
        key = analyzers.cache_key(song_b, analyzer, {})
        stored = analyzers.run_cached(song_a, "development", {})
        first.commit()
        # The second request computed it too, before seeing the first one's row.
        analyzers._store(song_b, key, analyzer, {**stored, "computedAt": "later"})
        assert second.get(DerivedResult, key).payload["computedAt"] == stored["computedAt"]


# --- MCP: pedagogy tools ------------------------------------------------------------------------------------


class _Window:
    """Stands in for the interface bus: records commands and answers like an open (or closed) window."""

    def __init__(self, open_: bool = True):
        self.open, self.sent = open_, []

    def send(self, project_id: str, action: str, payload: dict) -> dict:
        self.sent.append((project_id, action, payload))
        if not self.open:
            return {"available": False, "delivered": False, "presented": False, "reason": "No hay ninguna ventana."}
        return {"available": True, "delivered": True, "presented": True, "status": "applied"}

    def state(self, _project_id):
        return {"available": self.open, "projectId": None, "listeningSession": None}


def _call(name: str, arguments: dict, window: _Window | None = None) -> dict:
    from musiclens_api.tools import ToolContext, call_tool

    window = window or _Window()
    with session_scope() as session:
        return call_tool(ToolContext(session, window.send, window.state), name, arguments)


def test_mcp_insights_are_paged_cited_and_marked_untrusted(api, pedagogy):
    first = _call("get_compositional_insights", {"projectId": pedagogy["id"], "limit": 2})
    data = first["data"] if "data" in first else first
    assert len(data["items"]) == 2 and data["total"] >= 3 and data["nextOffset"] == 2
    assert any("instrucciones" in warning for warning in first["warnings"])
    technique = data["items"][0]["techniqueId"]
    filtered = _call("get_compositional_insights", {"projectId": pedagogy["id"], "technique": technique})
    items = (filtered.get("data") or filtered)["items"]
    assert items and all(item["techniqueId"] == technique for item in items)


def test_mcp_finds_techniques_and_where_they_appear(api, pedagogy):
    by_words = _call("find_compositional_technique", {"query": "motivo"})
    assert by_words["techniques"]
    any_id = next(iter(techniques.TECHNIQUES))
    by_id = _call("find_compositional_technique", {"query": any_id, "projectId": pedagogy["id"]})
    assert by_id["techniques"][0]["id"] == any_id and "inThisSong" in by_id


def test_mcp_hypotheses_are_never_refuted_by_absence(api, pedagogy, sweep):
    from musiclens_api.tools import ToolError

    present = _read(pedagogy)["insights"][0]
    supported = _call("evaluate_musical_hypothesis", {"projectId": pedagogy["id"], "hypothesis": "Creo que pasa aquí",
                                                      "technique": present["techniqueId"], "start": present["start"],
                                                      "end": present["end"]})
    assert (supported.get("data") or supported)["verdict"] == "supported"
    reading = _read(sweep)
    if reading["skipped"]:
        skipped = _call("evaluate_musical_hypothesis", {"projectId": sweep["id"], "hypothesis": "Hay algo",
                                                        "technique": reading["skipped"][0]["technique"]})
        assert (skipped.get("data") or skipped)["verdict"] == "insufficient"
    missing = _call("evaluate_musical_hypothesis", {"projectId": sweep["id"], "hypothesis": "Hay algo",
                                                    "technique": reading["notFound"][0]})
    answer = missing.get("data") or missing
    assert answer["verdict"] == "not-found" and "No prueba que no exista" in answer["reason"]
    with pytest.raises(ToolError):
        _call("evaluate_musical_hypothesis", {"projectId": sweep["id"], "hypothesis": "x y z", "technique": "nope"})


def _read(project: dict) -> dict:
    with session_scope() as session:
        return insights.read(Song(session, project["id"]))


def test_mcp_writes_need_confirmation(api, pedagogy):
    insight = _read(pedagogy)["insights"][0]
    preview = _call("save_listening_insight", {"projectId": pedagogy["id"], "insightId": insight["id"]})
    assert preview["saved"] is False
    saved = _call("save_listening_insight", {"projectId": pedagogy["id"], "insightId": insight["id"], "confirm": True,
                                             "application": "Lo probaré en mi estribillo"})
    assert saved["saved"] is True and saved["finding"]["evidence"]["insightId"] == insight["id"]
    transfer = _call("transfer_technique_to_synthmate", {"projectId": pedagogy["id"], "insightId": insight["id"]})
    assert transfer["created"] is False and transfer["synthmate"]["status"] == "unverified"


def test_mcp_scripts_and_listening_direction_report_what_the_window_did(api, pedagogy):
    from musiclens_api.tools import ToolError

    created = _call("create_listening_script", {"projectId": pedagogy["id"], "preset": "development"})["script"]
    listed = _call("list_listening_scripts", {"projectId": pedagogy["id"]})["scripts"]
    assert created["id"] in {item["id"] for item in listed}
    script = _call("get_listening_script", {"scriptId": created["id"]})
    cue_id = script["cues"][0]["id"]
    assert _call("get_listening_cue", {"scriptId": created["id"], "cueId": cue_id})["cue"]["id"] == cue_id
    with pytest.raises(ToolError):
        _call("update_listening_script", {"scriptId": created["id"], "cues": [{"id": "x"}]})

    closed = _Window(open_=False)
    started = _call("start_listening_session", {"scriptId": created["id"]}, closed)
    assert started["persisted"] is True and started["delivered"] is False

    window = _Window()
    _call("investigate_listening_cue", {"scriptId": created["id"], "cueId": cue_id}, window)
    _call("resume_listening_session", {"projectId": pedagogy["id"], "option": "after"}, window)
    assert [action for _, action, _ in window.sent] == ["listening.cue", "listening.resume"]
    assert window.sent[0][2] == {"scriptId": created["id"], "cueId": cue_id, "action": "investigate"}
    with pytest.raises(ToolError):
        _call("focus_listening_cue", {"scriptId": created["id"], "cueId": "invented"}, window)
    assert len(window.sent) == 2  # an unknown cue never reaches the window


def test_mcp_scene_from_an_insight_is_stored_even_with_the_window_closed(api, pedagogy):
    insight = _read(pedagogy)["insights"][0]
    closed = _Window(open_=False)
    result = _call("present_learning_scene", {"projectId": pedagogy["id"], "insightId": insight["id"]}, closed)
    assert result["persisted"] is True and result["presented"] is False
    assert closed.sent[0][1] == "scene.apply"


def test_mcp_prompts_and_resources_for_pedagogy():
    from musiclens_api.studio import resources

    assert len(resources.PEDAGOGY_PROMPTS) == 15
    assert all(name.isascii() for name in resources.PEDAGOGY_PROMPTS)
    static = resources.static_resources()
    assert static["musiclens://techniques"][1]["techniques"]
    assert "rules" in static["musiclens://listening/policies"][1]
