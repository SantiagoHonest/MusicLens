"""Native projects: exact times from the tempo map, real instances, and nothing assumed silently."""

import copy
import json
from pathlib import Path

import pytest
from musiclens_engine import native
from musiclens_engine.adapters.registry import create_adapters
from musiclens_engine.pipeline import Pipeline

EXAMPLE = Path(__file__).parents[3] / "apps" / "api" / "tests" / "fixtures" / "connect" / "snapshot.example.json"


class RecordingSink:
    def __init__(self):
        self.stages, self.results = {}, {}

    def stage(self, name, status, progress=0.0, message=None):
        self.stages[name] = (status, message)

    def result(self, name, payload):
        self.results[name] = payload


@pytest.fixture
def snapshot():
    return json.loads(EXAMPLE.read_text())


def test_tempo_map_sums_each_segment():
    tempo = native.TempoMap(960, ((0, 120.0), (3840, 60.0)))
    assert tempo.seconds(3840) == pytest.approx(2.0)  # one 4/4 bar at 120
    assert tempo.seconds(4800) == pytest.approx(3.0)  # then one beat at 60
    assert tempo.tick_at(3.0) == pytest.approx(4800)


def test_loop_instances_are_tiled_in_their_real_place(snapshot):
    timeline = native.build_timeline(snapshot)
    bass = next(track for track in timeline["tracks"] if track["key"] == "sm:base")
    assert [note["start"] for note in bass["notes"]] == [0.0, 2.0]
    assert bass["function"] == "bass"
    assert timeline["downbeats"][:2] == [0.0, 2.0]


def test_played_scenes_become_sections(snapshot):
    sections = native.build_timeline(snapshot)["sections"]
    assert sections[0]["label"] == "Intro"
    assert sections[0]["provenance"] == "native-performed"


def test_missing_instances_and_audio_are_declared(snapshot):
    changed = copy.deepcopy(snapshot)
    for loop in changed["loops"]:
        loop["instances"] = []
    timeline = native.build_timeline(changed)
    assert any("se repite sobre el horizonte" in item for item in timeline["assumptions"])
    assert any("Sin audio maestro" in item for item in timeline["assumptions"])


def test_native_pipeline_skips_models_and_keeps_scenes(tmp_path, snapshot):
    source = tmp_path / "native.json"
    source.write_text(json.dumps(native.build_timeline(snapshot)))
    sink = RecordingSink()
    adapters = create_adapters(tmp_path / "no-runners", tmp_path / "no-models")
    state = Pipeline(tmp_path / "cache", adapters, "standard", sink).run(source, kind="native")
    assert sink.stages["separation"] == ("skipped", "No hace falta: SynthMate envía cada capa y sus notas reales.")
    assert sink.stages["beats"][0] == "succeeded"
    assert sink.results["beats"]["source"] == "synthmate"
    assert {"sm:base", "sm:pulso"} <= set(state.tracks)
    assert state.tracks["original"].label == "Síntesis de MusicLens"
    assert state.sections[0].label == "Intro"


def test_sound_label_is_text_for_preset_objects(snapshot):
    layer = {"preset": {"id": "fagot", "name": "Fagot", "source": "factory"}, "instrumentId": "base:fagot"}
    assert native.sound_label(layer) == "Fagot"
    assert native.sound_label({"preset": "fagot"}) == "fagot"
    assert native.sound_label({"instrumentId": "base:fagot"}) == "base:fagot"
    labels = [track["soundLabel"] for track in native.build_timeline(snapshot)["tracks"]]
    assert all(label is None or isinstance(label, str) for label in labels)
