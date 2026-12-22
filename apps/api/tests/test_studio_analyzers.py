"""Studio analyzers on a real analysed fixture: contracts, caching and invalidation by corrections."""

import pytest
from musiclens_api.database import session_scope
from musiclens_api.services.library import Song
from musiclens_api.studio import analyzers

# Native analyzers need a SynthMate project: they are tested in test_connect.py.
STUDIO = [a.id for a in analyzers.ANALYZERS.values() if a.kind == "studio" and a.dimension != "native"]


# Candidate checks need the candidate they are asked about.
CANDIDATES = {"tempo-check": {"bpm": 110}, "key-check": {"key": "A menor"},
              "composition-compare": {"aStart": 0, "aEnd": 4, "bStart": 4, "bEnd": 8},
              "composition-sound": {"aStart": 0, "aEnd": 4, "bStart": 4, "bEnd": 8}}


def run(song_id: str, analyzer: str, params: dict | None = None) -> dict:
    with session_scope() as session:
        return analyzers.run_cached(Song(session, song_id), analyzer, params or {})


@pytest.mark.parametrize("analyzer", STUDIO)
def test_every_studio_analyzer_runs_with_a_complete_envelope(song, analyzer):
    result = run(song["id"], analyzer, CANDIDATES.get(analyzer))
    for key in ("analyzer", "version", "question", "data", "findings", "limitations", "runId"):
        assert key in result, key
    for finding in result["findings"]:
        assert finding["kind"] in {"measurement", "detection", "inference", "interpretation", "correction"}
        assert finding["source"] == result["analyzer"]
        assert finding["confidence"] in {"alta", "media", "baja"}


def test_registry_declares_contract_fields():
    for item in analyzers.catalog():
        for key in ("id", "dimension", "question", "inputs", "dependencies", "algorithm", "outputs",
                    "limitations", "visualizations", "version"):
            assert item[key] is not None, (item["id"], key)
        for dependency in item["dependencies"]:
            assert dependency in analyzers.ANALYZERS


def test_results_are_cached_and_invalidated_by_a_correction(api, song):
    first = run(song["id"], "layers")
    assert run(song["id"], "layers")["cached"] is True
    track = next(t for t in api.get(f"projects/{song['id']}/tracks").json() if t["key"] != "original")
    api.post(f"projects/{song['id']}/corrections", json={"kind": "track.update",
                                                        "payload": {"trackKey": track["key"], "functions": ["pad"]}})
    again = run(song["id"], "layers")
    assert again["cached"] is False
    changed = next(layer for layer in again["data"]["layers"] if layer["key"] == track["key"])
    assert changed["functions"] == ["pad"]
    assert first["runId"] == again["runId"]
    api.post(f"projects/{song['id']}/corrections/undo")


def test_tracks_expose_estimated_functions_and_family(api, song):
    tracks = api.get(f"projects/{song['id']}/tracks").json()
    layers = [t for t in tracks if t["key"] != "original"]
    assert any(t["functions"] for t in layers)
    for track in layers:
        for entry in track["functions"]:
            assert entry["basis"] == "rules" and entry["reasons"]
        assert track["family"]


def test_voices_and_relationships(song):
    data = run(song["id"], "voices")["data"]
    assert data["voices"]
    for relation in data["relationships"]:
        shares = sum(m["share"] for m in relation["motion"].values())
        assert shares == 0 or abs(shares - 1) < 0.05


def test_sonority_measures_the_original_and_refuses_tracks_without_audio(song, api):
    result = run(song["id"], "sonority", {"start": 0, "end": 8, "trackKey": "original"})
    assert result["data"]["measurements"]["centroidHz"] > 0
    assert result["data"]["spectrogram"]["frames"] > 10
    midi_only = next((t for t in api.get(f"projects/{song['id']}/tracks").json() if not t["hasAudio"]), None)
    if midi_only:
        with pytest.raises(analyzers.AnalyzerError):
            run(song["id"], "sonority", {"trackKey": midi_only["key"]})


def test_energy_composite_declares_its_weights(song):
    data = run(song["id"], "energy", {"weights": {"intensity": 1, "novelty": 0}})["data"]
    assert data["composite"]["weights"]["intensity"] == 1
    assert len(data["composite"]["values"]) == len(data["windows"])


def test_development_compares_sections(song):
    data = run(song["id"], "development")["data"]
    assert data["steps"]


def test_region_outside_the_song_is_rejected(song):
    with pytest.raises(analyzers.AnalyzerError):
        run(song["id"], "layers", {"start": 99999, "end": 100000})


def test_provisional_composition_is_never_reused_after_finish(song):
    from musiclens_api.models import DerivedResult

    with session_scope() as session:
        reading = Song(session, song["id"])
        run = reading.run
        finished = run.finished_at
        try:
            run.finished_at = None
            provisional = analyzers.cache_key(reading, analyzers.resolve("composition"), {})
            reading._tracks = []
            assert not analyzers.run_cached(reading, "composition", {})["data"]["elements"]
            assert session.get(DerivedResult, provisional) is None
        finally:
            run.finished_at = finished
        assert analyzers.cache_key(reading, analyzers.resolve("composition"), {}) != provisional
        assert analyzers.run_cached(Song(session, song["id"]), "composition", {})["data"]["elements"]
