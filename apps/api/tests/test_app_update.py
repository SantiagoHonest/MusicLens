"""App state and refresh request: only the launcher can restart the services."""

import os
import time

from musiclens_api.services import app_update


def test_state_reports_version_and_pending_changes(api):
    state = api.get("app").json()
    assert state["bootId"] == app_update.BOOT_ID
    assert state["updateAvailable"] == (state["needsBuild"] or state["needsRestart"])
    assert set(state) >= {"branch", "commit", "dirty", "managed"}


def test_update_is_refused_without_the_launcher(api, monkeypatch):
    monkeypatch.delenv("MUSICLENS_LAUNCHER", raising=False)
    assert api.post("app/update").status_code == 409


def test_update_leaves_a_flag_for_the_launcher(api, monkeypatch):
    monkeypatch.setenv("MUSICLENS_LAUNCHER", "1")
    assert api.post("app/update").status_code == 202
    assert app_update.update_flag().is_file()


def test_python_changes_after_start_need_a_restart(tmp_path, monkeypatch):
    source = tmp_path / "code.py"
    source.write_text("x = 1")
    monkeypatch.setattr(app_update, "REPOSITORY", tmp_path)
    monkeypatch.setattr(app_update, "PYTHON_SOURCES", ("code.py",))
    monkeypatch.setattr(app_update, "STARTED_AT", time.time() - 100)
    assert app_update.needs_restart()
    os.utime(source, (time.time() - 200, time.time() - 200))
    assert not app_update.needs_restart()
