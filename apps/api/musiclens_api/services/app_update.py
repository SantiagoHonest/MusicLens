"""State of the running app versus the code on disk, and the request to refresh it.

The launcher (`scripts/launcher.sh`) owns the processes. This module only reports what changed and leaves a flag file
that the launcher picks up to rebuild the interface and restart the services.
"""

from __future__ import annotations

import os
import subprocess
import time
import uuid
from pathlib import Path

from ..config import REPOSITORY, get_settings

BOOT_ID = uuid.uuid4().hex  # Changes on every restart; the interface waits for it to change after an update.
STARTED_AT = time.time()

WEB_SOURCES = ("src", "index.html", "package.json", "vite.config.ts", "public")
PYTHON_SOURCES = ("apps/api/musiclens_api", "packages/music-engine/musiclens_engine", "packages/mcp-server")
SKIPPED_FOLDERS = {"__pycache__", "node_modules", ".pytest_cache"}


def is_managed() -> bool:
    """True when the launcher started this process, so it can restart it."""
    return os.environ.get("MUSICLENS_LAUNCHER") == "1"


def update_flag() -> Path:
    return get_settings().data_dir / "update.flag"


def request_update() -> None:
    update_flag().write_text(str(time.time()))


def repository_state() -> dict:
    """Branch, short commit and whether there are uncommitted changes. Empty values when git is unavailable."""
    return {
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "commit": _git("rev-parse", "--short", "HEAD"),
        "dirty": bool(_git("status", "--porcelain")),
    }


def needs_build() -> bool:
    """The interface served from `dist` is older than its sources."""
    index = get_settings().web_dist / "index.html"
    if not index.is_file():
        return True
    return _newest_change(REPOSITORY / "apps" / "web", WEB_SOURCES) > index.stat().st_mtime


def needs_restart() -> bool:
    """Python code changed after this process started."""
    return _newest_change(REPOSITORY, PYTHON_SOURCES, suffix=".py") > STARTED_AT


def _newest_change(base: Path, names: tuple[str, ...], suffix: str | None = None) -> float:
    newest = 0.0
    for name in names:
        root = base / name
        files = [root] if root.is_file() else _walk(root)
        for path in files:
            if suffix is None or path.suffix == suffix:
                newest = max(newest, path.stat().st_mtime)
    return newest


def _walk(root: Path):
    if not root.is_dir():
        return
    for current, folders, files in os.walk(root):
        folders[:] = [folder for folder in folders if folder not in SKIPPED_FOLDERS]
        for file in files:
            yield Path(current) / file


def _git(*arguments: str) -> str:
    try:
        result = subprocess.run(
            ["git", *arguments], cwd=REPOSITORY, capture_output=True, text=True, timeout=3, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""
