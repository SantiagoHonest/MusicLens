import io
import json
import zipfile

import pytest


def get(api, song, path, **params):
    response = api.get(f"projects/{song['id']}/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def correct(api, song, kind, **payload):
    return api.post(f"projects/{song['id']}/corrections", json={"kind": kind, "payload": payload})


def undo_all(api, song):
    while api.post(f"projects/{song['id']}/corrections/undo").status_code == 200:
        pass


def test_results_are_complete(api, song):
    assert song["analysisStatus"] == "succeeded"
    assert len(get(api, song, "tracks")) == 6
    assert get(api, song, "beats")["meterRegions"][0]["numerator"] == 4
    assert [s["label"][0] for s in get(api, song, "sections")] == ["A", "B", "A"]
    assert get(api, song, "chords")["key"]["label"] == "D menor"
    assert {e["type"] for e in get(api, song, "events")} >= {"entry", "exit", "section"}
    assert get(api, song, "motifs")[0]["occurrences"]
    series = get(api, song, "features", start=0, end=10)["series"]
    assert all(item["unit"] for item in series)
    assert get(api, song, "manifest")["summary"]["noteCount"] > 300
    assert get(api, song, "questions")[0] == "¿Qué cambia entre A y A'?"


def test_notes_by_range(api, song):
    bass = next(t for t in get(api, song, "tracks") if t["label"] == "bass")
    notes = get(api, song, "notes", track=bass["key"], start=5, end=10)
    assert notes
    assert all(n["end"] > 5 and n["start"] < 10 for n in notes)
    assert (
        api.get(f"projects/{song['id']}/notes", params={"track": bass["key"], "start": 5, "end": 2}).status_code == 422
    )
    assert api.get(f"projects/{song['id']}/notes", params={"track": "nope"}).status_code == 404


def test_audio_supports_ranges_and_slow_versions(api, song):
    url = f"projects/{song['id']}/audio/original"
    partial = api.get(url, headers={"range": "bytes=44-1043"})
    assert partial.status_code == 206
    assert len(partial.content) == 1000
    full, slow = api.get(url), api.get(url, params={"rate": 0.5})
    assert len(slow.content) == pytest.approx(2 * len(full.content), rel=0.01)
    assert api.get(url, params={"rate": 0.33}).status_code == 422


@pytest.mark.parametrize("key", ["..%2F..%2Ftoken", "%2Fetc%2Fpasswd", "stem:../../x"])
def test_audio_paths_cannot_escape(api, song, key):
    assert api.get(f"projects/{song['id']}/audio/{key}").status_code == 404
    assert api.get(f"projects/{song['id']}/peaks/{key}").status_code == 404


def test_compare_sections(api, song):
    a, b, a2 = get(api, song, "sections")
    body = {
        "projectId": song["id"],
        "a": {"start": a["start"], "end": a["end"]},
        "b": {"start": b["start"], "end": b["end"]},
    }
    result = api.post("compare", json=body).json()
    assert {"drums", "pluck"} <= {i["label"] for i in result["added"]}
    assert "piano" in {i["label"] for i in result["removed"]}
    body["b"] = {"start": a2["start"], "end": a2["end"]}
    again = api.post("compare", json=body).json()
    assert any("+12 semitonos" in i["detail"] for i in again["modified"])


def test_note_corrections_undo_and_redo(api, song):
    bass = next(t["key"] for t in get(api, song, "tracks") if t["label"] == "bass")
    original = get(api, song, "notes", track=bass)
    first = original[0]
    match = {"pitch": first["pitch"], "start": first["start"]}
    assert correct(api, song, "note.update", trackKey=bass, match=match, changes={"pitch": 50}).status_code == 201
    assert get(api, song, "notes", track=bass)[0]["pitch"] == 50
    correct(api, song, "note.delete", trackKey=bass, match={**match, "pitch": 50})
    correct(api, song, "note.add", trackKey=bass, note={"start": 0.1, "end": 0.4, "pitch": 33})
    assert get(api, song, "notes", track=bass)[0]["source"] == "user"
    undo_all(api, song)
    assert get(api, song, "notes", track=bass) == original
    state = api.post(f"projects/{song['id']}/corrections/redo").json()
    assert (state["active"], state["canRedo"]) == (1, True)
    undo_all(api, song)


def test_corrections_and_annotations_survive_reanalysis(api, song, run_queued_job):
    chord = get(api, song, "chords")["chords"][1]
    correct(api, song, "chord.set", start=chord["start"], end=chord["end"], label="Ebmaj7")
    correct(api, song, "section.rename", time=1, label="Intro")
    correct(api, song, "track.update", trackKey="midi-file:0", label="Mi bajo", roles=["pulso"])
    note = api.post("annotations", json={"projectId": song["id"], "start": 3, "body": "Escuchar el bajo"}).json()
    job = api.post(f"projects/{song['id']}/analysis", json={"profile": "standard", "stages": ["features"]}).json()
    run_queued_job(job["id"])
    updated = get(api, song, "chords")["chords"][1]
    assert (updated["label"], updated["detectedLabel"], updated["corrected"]) == ("Ebmaj7", chord["label"], True)
    assert get(api, song, "sections")[0]["label"] == "Intro"
    track = next(t for t in get(api, song, "tracks") if t["key"] == "midi-file:0")
    assert (track["label"], track["roles"][0]["role"]) == ("Mi bajo", "pulso")
    assert [a["id"] for a in api.get("annotations", params={"projectId": song["id"]}).json()] == [note["id"]]
    api.delete(f"annotations/{note['id']}")
    undo_all(api, song)


def test_section_split_merge_and_beat_corrections(api, song):
    correct(api, song, "section.split", time=8.0)
    assert len(get(api, song, "sections")) == 4
    correct(api, song, "section.merge", time=9.0)
    assert len(get(api, song, "sections")) == 3
    correct(api, song, "beat.scale", factor="halve")
    beat_map = get(api, song, "beats")
    assert beat_map["source"] == "user"
    assert beat_map["tempo"]["median"] == pytest.approx(55, abs=0.5)
    undo_all(api, song)


@pytest.mark.parametrize(
    ("kind", "payload"),
    [
        ("chord.set", {"start": 1, "end": 2, "label": "<script>"}),
        ("chord.set", {"start": 3, "end": 2, "label": "C"}),
        ("note.add", {"trackKey": "midi-file:0", "note": {"start": 0, "end": 1, "pitch": 200}}),
        ("drop.table", {}),
    ],
)
def test_invalid_corrections(api, song, kind, payload):
    assert correct(api, song, kind, **payload).status_code == 422


def test_failed_reanalysis_keeps_the_previous_result(api, song):
    from musiclens_api.run_job import finish

    job = api.post(f"projects/{song['id']}/analysis", json={}).json()
    finish(job["id"], "failed", "prueba")
    project = api.get(f"projects/{song['id']}").json()
    assert project["analysisStatus"] == "succeeded"
    assert get(api, song, "sections")


def test_reference_midi_evaluation(api, song, fixture_folder):
    with open(fixture_folder / "reference.mid", "rb") as handle:
        tracks = api.put(f"projects/{song['id']}/reference", files={"file": handle}).json()["tracks"]
    bass = next(t["key"] for t in tracks if t["name"] == "bass")
    result = get(api, song, "reference/evaluation", track=bass, reference=bass)
    assert result["results"]["midi-file"]["f1"] == 1
    shifted = get(api, song, "reference/evaluation", track=bass, reference=bass, offsetSec=0.2)
    assert shifted["results"]["midi-file"]["f1"] < 0.1


def test_exports(api, song):
    def export(fmt, **extra):
        response = api.post("exports", json={"projectId": song["id"], "format": fmt, **extra})
        assert response.status_code == 200
        return response

    assert export("midi").content[:4] == b"MThd"
    data = export("json").json()
    assert (data["schema"], data["schemaVersion"]) == ("MusicLensProject", "1.0")
    assert "/Users/" not in json.dumps(data)
    report = export("markdown").text
    assert "## Secciones" in report
    assert "no la partitura" in report
    names = zipfile.ZipFile(io.BytesIO(export("zip").content)).namelist()
    assert "project.json" in names
    assert not any(name.startswith("audio/") for name in names)
    names = zipfile.ZipFile(io.BytesIO(export("zip", includeAudio=True).content)).namelist()
    assert "audio/original.mid" in names


@pytest.mark.parametrize("technique", ["layering", "motif", "pulse", "voice_leading"])
def test_exercises_are_original(api, song, technique):
    exercise = api.post("exercises", json={"projectId": song["id"], "technique": technique}).json()
    spec = exercise["spec"]
    assert (spec["schema"], spec["version"]) == ("SynthMateExercise", 1)
    assert spec["key"] != "D menor"
    assert api.get(f"exercises/{exercise['id']}/midi").content[:4] == b"MThd"
    layers = api.get(f"exercises/{exercise['id']}/notes").json()
    assert all(layer["notes"] for layer in layers)
    assert api.patch(f"exercises/{exercise['id']}", json={"done": True}).json()["done"]
    api.delete(f"exercises/{exercise['id']}")


def test_empty_project(api, fixture_folder):
    with open(fixture_folder / "reference.mid", "rb") as handle:
        project = api.post("projects/import", files={"file": ("x.mid", handle)}, data={"analyse": "false"}).json()
    for path in ("tracks", "sections", "events", "motifs"):
        assert get(api, project, path) == []
    assert get(api, project, "chords")["chords"] == []
    assert get(api, project, "beats")["tempo"] is None
    assert api.post("exports", json={"projectId": project["id"], "format": "midi"}).status_code == 422
    assert api.post("exports", json={"projectId": project["id"], "format": "markdown"}).status_code == 200
    api.delete(f"projects/{project['id']}")


def test_function_editor_keeps_the_estimate_and_can_return_to_it(api, song):
    key = "midi-file:0"
    before = next(t for t in get(api, song, "tracks") if t["key"] == key)
    assert correct(api, song, "track.update", trackKey=key, functions=["ostinato", "pulse"]).status_code == 201
    edited = next(t for t in get(api, song, "tracks") if t["key"] == key)
    assert [f["function"] for f in edited["functions"]] == ["ostinato", "pulse"]
    assert all(f["basis"] == "user" for f in edited["functions"])
    assert [f["function"] for f in edited["detectedFunctions"]] == [f["function"] for f in before["functions"]]
    assert correct(api, song, "track.update", trackKey=key, resetFunctions=True).status_code == 201
    restored = next(t for t in get(api, song, "tracks") if t["key"] == key)
    assert restored["functions"] == before["functions"] and restored["detectedFunctions"] == []
    assert correct(api, song, "track.update", trackKey=key, functions=["unknown"]).status_code == 422
    undo_all(api, song)
