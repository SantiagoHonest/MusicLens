"""Composition reading on the analysed fixture: contract, element corrections, reconciliation and comparison."""

from musiclens_api.database import session_scope
from musiclens_api.services.library import Song
from musiclens_api.studio import analyzers


def reading(song_id: str, analyzer: str = "composition", params: dict | None = None) -> dict:
    with session_scope() as session:
        return analyzers.run_cached(Song(session, song_id), analyzer, params or {})["data"]


def test_reading_separates_elements_from_tracks(song):
    data = reading(song["id"])
    assert data["meter"]["state"] in {"stable", "variable", "uncertain", "none"}
    assert data["axis"] == ("bars" if data["meter"]["state"] == "stable" else "time")
    keys = [r["key"] for e in data["elements"] for r in e["representations"]]
    assert len(keys) == len(set(keys)), "a representation belongs to one element"
    for element in data["elements"]:
        assert element["id"].startswith("el-") and 0 <= element["colorIndex"] < 8
        assert all("id" in f for f in element["functions"])
    for relation in data["relations"]:
        assert all(isinstance(pair, list) for pair in relation["representations"])


def ref(element: dict) -> dict:
    return {"anchor": element["anchor"], "keys": [r["key"] for r in element["representations"]]}


def test_rename_and_visibility_are_reversible_overlays(api, song):
    element = reading(song["id"])["elements"][0]
    api.post(f"projects/{song['id']}/corrections", json={"kind": "element.rename",
                                                        "payload": {"ref": ref(element), "name": "Mi línea"}})
    api.post(f"projects/{song['id']}/corrections", json={"kind": "element.visibility",
                                                        "payload": {"ref": ref(element), "visibility": "secondary"}})
    renamed = next(e for e in reading(song["id"])["elements"] if e["anchor"] == element["anchor"])
    assert renamed["name"] == "Mi línea" and renamed["nameSource"] == "user"
    assert renamed["visibility"] == "secondary"
    api.post(f"projects/{song['id']}/corrections/undo")
    api.post(f"projects/{song['id']}/corrections/undo")
    restored = next(e for e in reading(song["id"])["elements"] if e["anchor"] == element["anchor"])
    assert restored["name"] == element["name"]


def test_correction_for_missing_material_is_a_conflict(api, song):
    api.post(f"projects/{song['id']}/corrections", json={"kind": "element.rename", "payload": {
        "ref": {"anchor": "stem:ghost", "keys": ["stem:ghost"]}, "name": "Fantasma"}})
    data = reading(song["id"])
    assert any(c["kind"] == "element.rename" for c in data["conflicts"])
    assert all(e["name"] != "Fantasma" for e in data["elements"])
    api.post(f"projects/{song['id']}/corrections/undo")


def test_region_comparison_statuses(song):
    data = reading(song["id"])
    duration = data["duration"]
    half = duration / 2
    result = reading(song["id"], "composition-compare", {"aStart": 0, "aEnd": half, "bStart": half, "bEnd": duration})
    statuses = {"stays", "transforms", "appears", "disappears", "returns", "undetermined"}
    assert all(row["status"] in statuses for row in result["elements"])
    assert any("Permanece" in item for item in result["limitations"])


# --- Mentor tools and scenes on the semantic views -------------------------------------------------

from musiclens_api.tools import TOOLS, ToolContext, call_tool  # noqa: E402


def tool(name: str, arguments: dict) -> dict:
    def no_window(*_args):
        return {"available": False, "delivered": False, "presented": False}

    with session_scope() as session:
        return call_tool(ToolContext(session, no_window, lambda _id: {"available": False}), name, arguments)


def test_composition_tools_share_the_interface_reading(song):
    reading_ids = [e["id"] for e in reading(song["id"])["elements"] if e["visibility"] != "hidden"]
    result = tool("get_composition_map", {"projectId": song["id"]})
    payload = result.get("data", result)
    assert [e["id"] for e in payload["elements"]] == reading_ids
    assert {"analyze_coexistence", "analyze_material", "compare_sound", "get_composition_map"} <= set(TOOLS)
    duration = reading(song["id"])["duration"]
    compared = tool("compare_regions", {"projectId": song["id"], "a": [0, duration / 2], "b": [duration / 2, duration]})
    assert "elements" in compared.get("data", compared)


def test_scene_view_ids_are_checked(song):
    data = reading(song["id"])
    element, region = data["elements"][0]["id"], data["regions"][0]["id"]
    base = {"projectId": song["id"], "title": "Mapa"}
    good = tool("validate_presentation", {"presentation": {**base, "view": {"elementIds": [element], "regionId": region}}})
    assert good["valid"], good
    bad = tool("validate_presentation", {"presentation": {**base, "view": {"elementIds": ["el-99"]}}})
    assert not bad["valid"] and any("el-99" in e for e in bad["errors"])


def test_external_mentor_flow_on_the_map(song):
    """Read the map, compare two regions element by element, then show it with a view: never claims it was shown."""
    data = tool("get_composition_map", {"projectId": song["id"]})
    data = data.get("data", data)
    regions = data["regions"]
    a, b = (regions[0], regions[-1]) if len(regions) > 1 else (regions[0], regions[0])
    compared = tool("compare_regions", {"projectId": song["id"], "a": [a["start"], a["end"]], "b": [b["start"], b["end"]]})
    rows = compared.get("data", compared)["elements"]
    emphasis = [row["element"] for row in rows][:2] or [data["elements"][0]["id"]]
    presentation = {"projectId": song["id"], "title": "Qué cambia", "view": {
        "intent": "composition", "elementIds": emphasis, "compare": [a["id"], b["id"]] if a is not b else None}}
    result = tool("present_analysis", {"presentation": presentation})
    assert result["persisted"] is True
    assert result.get("presented") is not True  # no window in the test: the scene is stored, not shown


def test_reanalysis_identity_change_keeps_or_rejects_a_correction():
    from musiclens_api.studio.composition import _matches

    ref_ = {"anchor": "stem:piano", "keys": ["stem:piano", "mix:yourmt3:0"]}

    def element(*keys):
        return {"representations": [{"key": key} for key in keys]}

    # Same material, one more transcription after the reanalysis: the correction still applies.
    assert _matches(element("stem:piano", "mix:yourmt3:0", "mix:basic-pitch"), ref_)
    # The transcription moved to another element: the anchor still holds half the material.
    assert _matches(element("stem:piano"), ref_)
    # The anchor now belongs to other material: never applied to something else (it becomes a conflict).
    assert not _matches(element("mix:yourmt3:0", "stem:other"), ref_)
    assert not _matches(element("stem:piano", "stem:a", "stem:b"), {"anchor": "stem:piano",
                                                                    "keys": ["stem:piano", "stem:x", "stem:y"]})
