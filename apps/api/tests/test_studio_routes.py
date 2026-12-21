"""Studio REST contracts: catalog, presentations, learning paths, experiments, findings and workspace."""

import pytest
from musiclens_api.studio import learning


def presentation(song, **extra):
    return {"projectId": song["id"], "title": "Bajo y melodía", "objective": "Escuchar cómo conviven", **extra}


def test_catalog_is_complete(api):
    data = api.get("studio/catalog").json()
    ids = {v["id"] for v in data["visualizations"]}
    for lab in ("x-ray", "exploded", "weave", "harmony", "voice-flow", "rhythm", "motif-dna", "sound-lab",
                "frequency-habitat", "evolution", "transition", "energy", "negative-space"):
        assert lab in ids
    workspaces = {w["id"] for w in data["workspaces"]}
    assert {"overview", "arrangement", "deep", "compare", "sound", "experiment", "learning"} <= workspaces
    for workspace in data["workspaces"]:
        assert all(pane in ids for pane in workspace["panes"])
    assert len(data["experiments"]) >= 17
    assert len(data["taxonomy"]["functions"]) == 15


def test_valid_presentation_is_normalised(api, song):
    tracks = [t["key"] for t in api.get(f"projects/{song['id']}/tracks").json() if t["key"] != "original"]
    body = presentation(
        song,
        workspace="layers",
        split="vertical",
        panes=[{"visualization": "weave", "mode": "register", "params": {"maxVoices": 4}},
               {"visualization": "voice-flow", "params": {"voices": [f"{tracks[0]}:v0"]}}],
        region={"start": 2, "end": 10},
        loop=True,
        highlights=[{"start": 2, "end": 10, "trackKeys": tracks[:2]}],
        sequence=[{"label": "Bajo", "solo": tracks[:1]}, {"label": "Mezcla", "source": "original"}],
        experiment={"type": "shift_register", "params": {"trackKeys": tracks[:1], "semitones": 12}},
        explanations=[{"text": "Movimiento contrario", "evidenceIds": ["section-0"]}],
    )
    result = api.post("presentations/validate", json=body).json()
    assert result["valid"], result["errors"]
    assert any("secuencia" in w for w in result["warnings"])


@pytest.mark.parametrize(
    "change,needle",
    [
        ({"panes": [{"visualization": "script-runner"}]}, "visualización desconocida"),
        ({"panes": [{"visualization": "weave", "mode": "html"}]}, "modo"),
        ({"panes": [{"visualization": "weave", "params": {"onclick": "x"}}]}, "no admitidos"),
        ({"highlights": [{"start": 0, "end": 2, "trackKeys": ["nope"]}]}, "inexistentes"),
        ({"region": {"start": 0, "end": 9999}}, "fuera"),
        ({"experiment": {"type": "rm -rf"}}, "experimento"),
        ({"loop": True}, "región"),
    ],
)
def test_invalid_presentations_are_rejected(api, song, change, needle):
    result = api.post("presentations/validate", json=presentation(song, **change)).json()
    assert not result["valid"]
    assert needle in " ".join(result["errors"]).lower()


def test_unknown_fields_are_rejected(api, song):
    result = api.post("presentations/validate", json=presentation(song, script="alert(1)")).json()
    assert not result["valid"]


def test_presentation_is_saved_and_listed(api, song):
    saved = api.post("presentations", json={"presentation": presentation(song)}).json()
    assert saved["presentation"]["id"] == saved["id"]
    listed = api.get(f"projects/{song['id']}/presentations", params={"saved": True}).json()
    assert any(p["id"] == saved["id"] for p in listed)


@pytest.mark.parametrize("path_id", [k for k, p in learning.PATHS.items() if p.get("requires") != "native"])
def test_every_learning_path_builds_valid_scenes(api, song, path_id):
    started = api.post(f"projects/{song['id']}/learning", json={"pathId": path_id})
    assert started.status_code == 201, started.text
    data = started.json()
    assert data["steps"]
    for step in data["steps"]:
        check = api.post("presentations/validate", json=step["presentation"]).json()
        assert check["valid"], (step["phase"], check["errors"])


def test_learning_progress_is_persisted(api, song):
    data = api.post(f"projects/{song['id']}/learning", json={"pathId": "voices"}).json()
    api.patch(f"learning/{data['id']}", json={"completeStep": 0, "answer": "Se mueven en contra"})
    moved = api.patch(f"learning/{data['id']}", json={"current": 1}).json()
    assert moved["current"] == 1 and moved["steps"][0]["done"]
    finished = api.patch(f"learning/{data['id']}", json={"finish": True, "summary": "Listo"}).json()
    assert finished["status"] == "finished"


def test_experiment_snapshot_validates_parameters(api, song):
    tracks = [t["key"] for t in api.get(f"projects/{song['id']}/tracks").json() if t["key"] != "original"]
    bad = api.post(f"projects/{song['id']}/experiments", json={"type": "shift_register",
                                                              "params": {"semitones": 99}})
    assert bad.status_code == 422
    good = api.post(f"projects/{song['id']}/experiments",
                    json={"type": "shift_register", "params": {"trackKeys": tracks[:1], "semitones": -12}}).json()
    edited = api.patch(f"experiments/{good['id']}", json={"params": {"trackKeys": tracks[:1], "semitones": 7},
                                                         "state": {"history": 2}}).json()
    assert edited["config"]["params"]["semitones"] == 7 and edited["config"]["state"] == {"history": 2}


def test_findings_form_the_notebook(api, song):
    created = api.post(f"projects/{song['id']}/findings", json={
        "kind": "interpretation", "title": "Bajo pedal", "concept": "Nota pedal",
        "application": "Mantener la tónica bajo tres acordes", "start": 0, "end": 8, "visualization": "harmony",
    }).json()
    assert created["author"] == "user"
    assert any(f["id"] == created["id"] for f in api.get("findings", params={"projectId": song["id"]}).json())
    assert api.delete(f"findings/{created['id']}").status_code == 204


def test_workspace_state_roundtrip(api, song):
    state = {"workspace": "layers", "panes": [{"visualization": "weave"}], "region": {"start": 1, "end": 2}}
    api.put(f"projects/{song['id']}/workspace", json=state)
    assert api.get(f"projects/{song['id']}/workspace").json() == state


def test_analysis_endpoint_and_catalog(api, song):
    listed = api.get(f"projects/{song['id']}/analyses").json()
    assert any(a["id"] == "voices" and a["status"] == "available" for a in listed)
    result = api.get(f"projects/{song['id']}/analyses/tension", params={"start": 0, "end": 20}).json()
    assert result["analyzer"] == "energy"
    assert api.get(f"projects/{song['id']}/analyses/unknown").status_code == 422


def test_mentor_can_be_disabled(api):
    api.patch("preferences", json={"mentorEnabled": False})
    assert api.get("mentor/status").json()["enabled"] is False
    session = api.get("sessions", params={"projectId": "x"})
    assert session.status_code in (200, 404, 422)
    api.patch("preferences", json={"mentorEnabled": True})


def test_native_paths_refuse_audio_projects(api, song):
    native = [k for k, p in learning.PATHS.items() if p.get("requires") == "native"]
    assert len(native) == 10
    response = api.post(f"projects/{song['id']}/learning", json={"pathId": native[0]})
    assert response.status_code == 422 and "SynthMate" in response.text
