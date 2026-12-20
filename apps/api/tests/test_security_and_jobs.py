import subprocess
import sys
import threading
import time

import pytest
from musiclens_api.database import session_scope
from musiclens_api.models import Job
from musiclens_api.worker import Worker


def test_mutations_need_the_token(anonymous):
    assert anonymous.post("/api/v1/annotations", json={}).status_code == 403
    assert anonymous.delete("/api/v1/projects/x", headers={"x-musiclens-token": "wrong"}).status_code == 403


@pytest.mark.parametrize(
    "headers",
    [
        {"host": "evil.example"},
        {"host": "127.0.0.1.evil.example:8765"},
        {"origin": "https://evil.example"},
        {"origin": "null"},
    ],
)
def test_foreign_host_and_origin_are_blocked(anonymous, headers):
    assert anonymous.get("/api/v1/token", headers=headers).status_code == 403


def test_local_origin_is_allowed(anonymous):
    assert anonymous.get("/api/v1/token", headers={"origin": "http://127.0.0.1:5273"}).status_code == 200


def test_static_files_cannot_escape(anonymous):
    assert b"root:" not in anonymous.get("/..%2f..%2f..%2f..%2fetc/passwd").content


def job_status(job_id):
    with session_scope() as session:
        return session.get(Job, job_id)


def wait_for(condition, seconds=40):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError("timeout")


@pytest.fixture
def long_job(api, tmp_path):
    from musiclens_engine import fixtures

    path = fixtures.write_fixture("aba", tmp_path) / "mix.wav"
    with open(path, "rb") as handle:
        project = api.post("projects/import", files={"file": ("a.wav", handle)}).json()
    yield project
    api.delete(f"projects/{project['id']}")


def test_worker_cancels_a_running_process(api, long_job):
    worker = Worker()
    thread = threading.Thread(target=worker.run_forever)
    thread.start()
    job_id = long_job["latestJob"]["id"]
    try:
        wait_for(lambda: job_status(job_id).stage is not None)
        api.post(f"jobs/{job_id}/cancel")
        wait_for(lambda: job_status(job_id).status == "cancelled", 10)
    finally:
        worker.stop()
        thread.join(15)
    assert api.get(f"projects/{long_job['id']}").json()["analysisStatus"] == "cancelled"


def test_worker_recovers_after_a_crash_and_retry_works(api, long_job):
    job_id = long_job["latestJob"]["id"]
    with session_scope() as session:
        session.get(Job, job_id).status = "running"  # as left behind by a killed worker
    worker = Worker()
    worker._recover()
    assert job_status(job_id).status == "interrupted"
    retry = api.post(f"projects/{long_job['id']}/analysis", json={"profile": "light"}).json()
    worker._supervise(worker._claim())
    finished = job_status(retry["id"])
    assert finished.status == "partial"
    assert finished.peak_rss_mb > 50


def test_only_one_worker(api):
    first = subprocess.Popen([sys.executable, "-m", "musiclens_api.worker"], stderr=subprocess.DEVNULL)
    try:
        wait_for(lambda: api.get("capabilities").json()["workerRunning"])
        second = subprocess.run(
            [sys.executable, "-m", "musiclens_api.worker"], capture_output=True, text=True, timeout=20
        )
        assert second.returncode == 1
        assert "already running" in second.stderr
    finally:
        first.terminate()
        first.wait(10)
