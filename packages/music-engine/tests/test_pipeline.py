"""The pipeline with no model environment: it must degrade, say so and never invent results."""

import json

import pytest
from musiclens_engine import evaluate, fixtures
from musiclens_engine.adapters.base import AdapterUnavailable
from musiclens_engine.adapters.registry import create_adapters
from musiclens_engine.pipeline import STAGES, Pipeline


class RecordingSink:
    def __init__(self):
        self.stages, self.results = {}, {}

    def stage(self, name, status, progress=0.0, message=None):
        self.stages[name] = (status, message)

    def result(self, name, payload):
        self.results[name] = payload


@pytest.fixture(scope="module")
def without_models(tmp_path_factory):
    root = tmp_path_factory.mktemp("pipe")
    adapters = create_adapters(root / "no-runners", root / "no-models")
    return root, adapters


def test_missing_models_degrade_with_reasons(without_models):
    root, adapters = without_models
    folder = fixtures.write_fixture("aba", root)
    sink = RecordingSink()
    state = Pipeline(root / "cache", adapters, "standard", sink).run(folder / "mix.wav")
    assert list(sink.stages) == list(STAGES)
    assert sink.stages["beats"][0] == "degraded"
    assert "librosa" in sink.stages["beats"][1]
    assert sink.stages["separation"][0] == "skipped"
    assert sink.stages["transcription"][0] == "skipped"
    assert list(state.tracks) == ["original"]
    assert state.beat_map["meterRegions"] == []  # librosa cannot find bars, so none are claimed
    truth = json.loads((folder / "truth.json").read_text())
    assert evaluate.compare_chords(truth["chords"], state.chords) > 0.5


def test_midi_project_is_exact_and_labelled_as_synthetic(without_models):
    root, adapters = without_models
    folder = fixtures.write_fixture("aba", root)
    sink = RecordingSink()
    state = Pipeline(root / "cache-midi", adapters, "standard", sink).run(folder / "reference.mid", is_midi=True)
    assert "sintetizado" in state.tracks["original"].warnings[0]
    assert [s.label[0] for s in state.sections] == ["A", "B", "A"]
    assert state.key["label"] == "D menor"
    truth = json.loads((folder / "truth.json").read_text())
    assert evaluate.compare_chords(truth["chords"], state.chords) > 0.9


def test_adapter_contract(without_models):
    _, adapters = without_models
    for adapter in adapters.values():
        status = adapter.probe()
        assert not status["available"]
        assert status["reason"]
        assert adapter.manifest({})["version"]
        adapter.cancel()  # nothing running: must be harmless
        with pytest.raises(AdapterUnavailable):
            adapter.run({})
