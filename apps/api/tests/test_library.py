import shutil
from pathlib import Path

import pytest
from musiclens_api.config import get_settings


def import_file(api, path, name=None, **data):
    with open(path, "rb") as handle:
        return api.post("projects/import", files={"file": (name or path.name, handle)}, data=data)


def test_import_audio_analyse_and_delete(api, fixture_folder, run_queued_job):
    response = import_file(api, fixture_folder / "mix.wav", artist="Prueba")
    assert response.status_code == 201
    project = response.json()
    assert project["analysisStatus"] == "queued"
    run_queued_job(project["latestJob"]["id"])
    project = api.get(f"projects/{project['id']}").json()
    # Without model weights the result is partial and each stage explains why.
    assert project["analysisStatus"] == "partial"
    assert "librosa" in project["stages"]["beats"]["message"]
    folder = get_settings().projects_dir / project["id"]
    assert folder.exists()
    assert api.delete(f"projects/{project['id']}").status_code == 204
    assert not folder.exists()
    assert api.get(f"projects/{project['id']}").status_code == 404


def test_same_audio_shares_cache_until_the_last_project_is_deleted(api, fixture_folder, run_queued_job):
    first, second = (import_file(api, fixture_folder / "stems" / "bass.wav", analyse="false").json() for _ in range(2))
    run = api.post(f"projects/{first['id']}/analysis", json={"profile": "light"}).json()
    run_queued_job(run["id"])
    caches = set(get_settings().cache_dir.iterdir())
    api.delete(f"projects/{first['id']}")
    assert set(get_settings().cache_dir.iterdir()) == caches
    api.delete(f"projects/{second['id']}")
    assert len(set(get_settings().cache_dir.iterdir())) == len(caches) - 1


@pytest.mark.parametrize(
    ("name", "content", "status"),
    [
        ("song.wav", b"garbage", 422),
        ("song.wav", b"", 422),
        ("song.exe", b"MZ", 415),
        ("song.mid", b"bad", 422),
        ("noext", b"x", 415),
    ],
)
def test_bad_files_are_rejected_and_leave_nothing_behind(api, tmp_path, name, content, status):
    before = set(get_settings().projects_dir.iterdir())
    response = api.post("projects/import", files={"file": (name, content)})
    assert response.status_code == status
    assert response.json()["detail"]
    assert set(get_settings().projects_dir.iterdir()) == before


def test_malicious_file_name_cannot_leave_the_project_folder(api, fixture_folder):
    project = import_file(api, fixture_folder / "reference.mid", name="../../../etc/evil.mid", analyse="false").json()
    assert project["originalName"] == "evil.mid"
    files = list((get_settings().projects_dir / project["id"]).iterdir())
    assert [f.name for f in files] == ["original.mid"]
    api.delete(f"projects/{project['id']}")


def test_not_enough_disk_space(api, fixture_folder, monkeypatch):
    usage = shutil.disk_usage(Path.home())
    monkeypatch.setattr("musiclens_api.services.storage.shutil.disk_usage", lambda _: usage._replace(free=10_000_000))
    response = import_file(api, fixture_folder / "reference.mid")
    assert response.status_code == 507
    assert "Espacio insuficiente" in response.json()["detail"]


def test_size_and_duration_limits(api, fixture_folder, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    assert import_file(api, fixture_folder / "mix.wav").status_code == 413
    monkeypatch.setattr(get_settings(), "max_upload_mb", 500)
    monkeypatch.setattr(get_settings(), "max_duration_minutes", 0.5)
    assert import_file(api, fixture_folder / "mix.wav").status_code == 422


def test_search_filter_and_edit(api, song):
    api.patch(f"projects/{song['id']}", json={"artist": "Yo", "tags": ["estudio"]})
    assert [p["id"] for p in api.get("projects", params={"q": "forma"}).json()] == [song["id"]]
    assert [p["id"] for p in api.get("projects", params={"tag": "estudio"}).json()] == [song["id"]]
    assert api.get("projects", params={"status": "failed"}).json() == []
    assert api.patch(f"projects/{song['id']}", json={"audio_sha256": "x"}).status_code == 422


def test_cancel_queued_job(api, fixture_folder):
    project = import_file(api, fixture_folder / "reference.mid").json()
    assert api.delete(f"projects/{project['id']}").status_code == 409
    job = api.post(f"jobs/{project['latestJob']['id']}/cancel").json()
    assert job["status"] == "cancelled"
    assert api.get(f"projects/{project['id']}").json()["analysisStatus"] == "cancelled"
    api.delete(f"projects/{project['id']}")


def test_download_needs_consent(api):
    assert api.post("models/demucs/download", json={}).status_code == 422
    assert api.post("models/demucs/download", json={"consent": False}).status_code == 422
