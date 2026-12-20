"""Shared fixtures. Tests use a temporary data folder, no models and no network."""

import os
import tempfile

# Must be set before importing the application.
os.environ["MUSICLENS_DATA_DIR"] = tempfile.mkdtemp(prefix="musiclens-test-")
os.environ["MUSICLENS_RUNNERS_DIR"] = "/nonexistent"
os.environ["MUSICLENS_OLLAMA_URL"] = "http://127.0.0.1:9"

import pytest
from fastapi.testclient import TestClient
from musiclens_api.main import app
from musiclens_api.run_job import run_analysis
from musiclens_engine import fixtures


@pytest.fixture(scope="session")
def anonymous():
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        yield client


@pytest.fixture(scope="session")
def api(anonymous):
    token = anonymous.get("/api/v1/token").json()["token"]
    client = TestClient(app, base_url="http://127.0.0.1:8765/api/v1/", headers={"x-musiclens-token": token})
    return client


@pytest.fixture(scope="session")
def fixture_folder(tmp_path_factory):
    return fixtures.write_fixture("aba", tmp_path_factory.mktemp("fixtures"))


@pytest.fixture(scope="session")
def run_queued_job():
    return _run_queued_job


def _run_queued_job(job_id):
    from musiclens_api.database import session_scope
    from musiclens_api.models import Job

    with session_scope() as session:
        job = session.get(Job, job_id)
        job.status = "running"
    run_analysis(job)


@pytest.fixture(scope="session")
def song(api, fixture_folder):
    """A MIDI project analysed for real. It needs no models and has exact notes."""
    with open(fixture_folder / "reference.mid", "rb") as handle:
        project = api.post("projects/import", files={"file": ("aba.mid", handle)}, data={"title": "Forma ABA"}).json()
    _run_queued_job(project["latestJob"]["id"])
    return api.get(f"projects/{project['id']}").json()


@pytest.fixture
def anyio_backend():
    return "asyncio"
