"""Identity of the work: optional, with provenance, and never an input of the analysis."""

import pytest
from musiclens_api.database import session_scope
from musiclens_api.services.library import Song
from musiclens_api.studio import analyzers
from musiclens_api.tools import ToolContext, ToolError, call_tool


@pytest.fixture(scope="module")
def project(api, fixture_folder, run_queued_job):
    with open(fixture_folder / "reference.mid", "rb") as handle:
        created = api.post("projects/import", files={"file": ("sin-titulo.mid", handle)}).json()
    run_queued_job(created["latestJob"]["id"])
    return api.get(f"projects/{created['id']}").json()


def _tool(name: str, arguments: dict) -> dict:
    def no_window(*_args):
        return {"available": False, "delivered": False, "presented": False}

    with session_scope() as session:
        return call_tool(ToolContext(session, no_window, lambda _id: {"available": False}), name, arguments)


def test_a_project_without_identity_is_analysed_and_described_honestly(project, api):
    identity = api.get(f"projects/{project['id']}/identity").json()
    assert identity["workTitle"] is None and identity["provenance"] == {} and identity["authorship"] == "unknown"
    assert identity["displayTitle"] == project["title"] == "sin-titulo"
    assert identity["observed"]["durationSeconds"] == project["duration"]
    assert identity["observed"]["captureIntegrity"] == {"status": "unknown"}


def test_editing_identity_keeps_the_analysis_cache_and_records_provenance(project, api):
    pid = project["id"]
    with session_scope() as session:
        analyzers.run_cached(Song(session, pid), "layers", {})
    changes = {"workTitle": "Says", "artist": "Nils Frahm", "composer": "Nils Frahm", "album": "Spaces", "year": 2013,
               "authorship": "external", "references": [{"label": "Entrevista", "url": "https://example.org/a"}]}
    updated = api.patch(f"projects/{pid}/identity", json=changes).json()
    assert updated["displayTitle"] == "Says" and updated["artist"] == "Nils Frahm"
    assert updated["provenance"]["work_title"]["status"] == "confirmed"
    assert api.get(f"projects/{pid}").json()["displayTitle"] == "Says"
    with session_scope() as session:
        again = analyzers.run_cached(Song(session, pid), "layers", {})
    assert again["cached"] is True  # the same cache entry: metadata is not part of any key
    assert [p["id"] for p in api.get("projects", params={"q": "says"}).json()] == [pid]


@pytest.mark.parametrize("changes", [{"year": 3000}, {"authorship": "mine"}, {"references": [{"url": "ftp://x"}]},
                                     {"unknown": 1}])
def test_invalid_identity_is_rejected_and_nothing_changes(project, api, changes):
    before = api.get(f"projects/{project['id']}/identity").json()
    assert api.patch(f"projects/{project['id']}/identity", json=changes).status_code == 422
    assert api.get(f"projects/{project['id']}/identity").json() == before


def test_clearing_a_field_is_allowed(project, api):
    api.patch(f"projects/{project['id']}/identity", json={"album": "X"})
    cleared = api.patch(f"projects/{project['id']}/identity", json={"album": None}).json()
    assert cleared["album"] is None


def test_the_mentor_sees_identity_and_what_is_unconfirmed(project):
    with session_scope() as session:
        from musiclens_api.services import identity as service

        row = service.get_or_create(session, Song(session, project["id"]).project)
        row.composer = "Alguien (dato sin confirmar)"
        row.provenance = {k: v for k, v in row.provenance.items() if k != "composer"}
    context = _tool("get_project_context", {"projectId": project["id"]})["identity"]
    assert context["displayTitle"] == "Says" and context["artist"] == "Nils Frahm"
    assert "composer" in context["unconfirmed"] and "workTitle" not in context["unconfirmed"]


def test_mentor_suggestions_need_permission_and_wait_for_the_user(project, api):
    args = {"projectId": project["id"], "field": "version", "value": "Directo", "source": "mentor-knowledge",
            "reason": "Lo recuerdo de la discografía"}
    assert _tool("propose_project_metadata", args)["saved"] is False
    saved = _tool("propose_project_metadata", {**args, "confirm": True})
    assert saved["status"] == "proposed"
    identity = api.get(f"projects/{project['id']}/identity").json()
    assert identity["version"] is None and [p["field"] for p in identity["proposals"]] == ["version"]
    # A value the user already confirmed cannot be proposed over.
    with pytest.raises(ToolError, match="confirmado"):
        _tool("propose_project_metadata", {**args, "field": "year", "value": 2012, "confirm": True})


def test_accepting_a_proposal_confirms_it_and_rejecting_discards_it(project, api):
    pid = project["id"]
    api.patch(f"projects/{pid}/identity", json={"version": None})
    _tool("propose_project_metadata", {"projectId": pid, "field": "version", "value": "Estudio", "confirm": True,
                                       "source": "inferred", "reason": "Por el título del álbum"})
    proposal = api.get(f"projects/{pid}/identity").json()["proposals"][0]
    accepted = api.post(f"projects/{pid}/identity/proposals/{proposal['id']}/accept").json()
    assert accepted["version"] == "Estudio" and accepted["proposals"] == []
    assert accepted["provenance"]["version"]["source"] == "accepted:inferred"
    _tool("propose_project_metadata", {"projectId": pid, "field": "composer", "value": "Otro", "confirm": True,
                                       "source": "inferred", "reason": "Prueba de rechazo"})
    pending = api.get(f"projects/{pid}/identity").json()["proposals"][0]
    rejected = api.post(f"projects/{pid}/identity/proposals/{pending['id']}/reject").json()
    assert rejected["composer"] == "Alguien (dato sin confirmar)" and rejected["proposals"] == []


def test_import_remembers_how_the_recording_arrived(api, fixture_folder):
    with open(fixture_folder / "mix.wav", "rb") as handle:
        created = api.post("projects/import", files={"file": ("cap.wav", handle)},
                           data={"analyse": "false", "recorded": "true", "import_source": "tab-capture",
                                 "capture_integrity": "gaps"}).json()
    observed = api.get(f"projects/{created['id']}/identity").json()["observed"]
    assert observed["importSource"] == "tab-capture" and observed["captureIntegrity"]["status"] == "gaps"
    api.delete(f"projects/{created['id']}")
