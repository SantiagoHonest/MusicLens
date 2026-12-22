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
