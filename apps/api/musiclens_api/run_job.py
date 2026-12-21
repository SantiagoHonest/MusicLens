"""Executes one job in its own process. The worker starts, watches and kills it."""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import threading
import time
from pathlib import Path

import psutil
from musiclens_engine.adapters.base import AdapterError
from musiclens_engine.adapters.registry import create_adapters
from musiclens_engine.audio import AudioError
from musiclens_engine.pipeline import Pipeline
from sqlalchemy import select

from .config import get_settings
from .connect import ingest
from .database import session_scope
from .models import AnalysisRun, Job, NativeProject, Project, now
from .services import storage
from .services.persistence import DatabaseSink

log = logging.getLogger("musiclens.job")
LOW_MEMORY_BYTES = 4_000_000_000


def exit_if_orphaned() -> None:
    """If the worker dies, stop this process and its model instead of running unsupervised."""
    parent = os.getppid()
    while os.getppid() == parent:
        time.sleep(1)
    os.killpg(os.getpgid(0), signal.SIGTERM)


def run_analysis(job: Job) -> None:
    settings = get_settings()
    with session_scope() as session:
        project, run = session.get(Project, job.project_id), session.get(AnalysisRun, job.run_id)
        run.status = "running"
        project.analysis_status = "running"
    storage.require_space(int((project.duration or 180) * 1.2))
    sink = DatabaseSink(job.id, run.id, project.id)
    low_memory = psutil.virtual_memory().available < LOW_MEMORY_BYTES
    if low_memory:
        log.warning("Low memory available: reducing batch size")
    source, kind = storage.original_path(project), "midi" if project.source_type == "midi" else "audio"
    if project.source_type == "synthmate":
        source, kind = _freeze_native(project)
    pipeline = Pipeline(
        storage.cache_folder(project.audio_sha256),
        create_adapters(settings.runners_dir, settings.models_dir, settings.device),
        run.profile,
        sink,
        set(job.payload.get("stages", [])),
        low_memory,
    )
    pipeline.run(source, kind=kind)
    if project.source_type == "synthmate":
        _mark_analysed(project.id, source)
    finish(job.id, "partial" if sink.is_degraded else "succeeded")


def _freeze_native(project: Project) -> tuple[Path, str]:
    """Analyse a fixed copy: SynthMate may send a newer revision while this one is being analysed.

    The cache is named by the timeline's content, so the same revision is never analysed twice.
    """
    data, digest = ingest.native_input(project)
    with session_scope() as session:
        session.get(Project, project.id).audio_sha256 = digest
    project.audio_sha256 = digest
    folder = storage.cache_folder(digest)
    folder.mkdir(parents=True, exist_ok=True)
    frozen = folder / "native.json"
    if not frozen.exists():
        frozen.write_bytes(data)
    return frozen, "native"


def _mark_analysed(project_id: str, frozen: Path) -> None:
    revision = json.loads(frozen.read_text())["revision"]
    with session_scope() as session:
        item = session.scalar(select(NativeProject).where(NativeProject.project_id == project_id))
        if item:
            item.analysed_revision = revision


def run_download(job: Job) -> None:
    settings = get_settings()
    adapter = create_adapters(settings.runners_dir, settings.models_dir)[job.payload["model"]]
    last = [0.0]

    def on_progress(value: float) -> None:
        if value - last[0] >= 0.01:
            last[0] = value
            with session_scope() as session:
                session.get(Job, job.id).progress = round(value, 3)

    adapter.prepare(on_progress)
    finish(job.id, "succeeded")


def finish(job_id: str, status: str, message: str | None = None) -> None:
    """Close a job and mirror its state on the run and the project."""
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            return
        job.status, job.message, job.finished_at = status, message, now()
        if status in ("succeeded", "partial"):
            job.progress = 1.0
        if job.run_id:
            run, project = session.get(AnalysisRun, job.run_id), session.get(Project, job.project_id)
            run.status, run.finished_at = status, now()
            run.stages = {name: _close_stage(stage, status) for name, stage in run.stages.items()}
            project.analysis_status = status
            if status in ("succeeded", "partial"):
                _drop_old_runs(session, run)
            else:
                _restore_previous_run(session, run, project)


def _previous_runs(session, run: AnalysisRun) -> list[AnalysisRun]:
    query = select(AnalysisRun).where(
        AnalysisRun.project_id == run.project_id,
        AnalysisRun.id != run.id,
        AnalysisRun.status.in_(("succeeded", "partial")),
    )
    return list(session.scalars(query.order_by(AnalysisRun.created_at.desc())))


def _drop_old_runs(session, run: AnalysisRun) -> None:
    """Keep the previous complete run and delete older ones."""
    for old in _previous_runs(session, run)[1:]:
        session.delete(old)


def _restore_previous_run(session, run: AnalysisRun, project: Project) -> None:
    """A failed or cancelled re-analysis must not hide the last good result."""
    previous = _previous_runs(session, run)
    if previous:
        project.active_run_id = previous[0].id
        project.analysis_status = previous[0].status


def _close_stage(stage: dict, status: str) -> dict:
    return {**stage, "status": status} if stage["status"] == "running" else stage


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    threading.Thread(target=exit_if_orphaned, daemon=True).start()
    job_id = sys.argv[1]
    with session_scope() as session:
        job = session.get(Job, job_id)
    try:
        {"analysis": run_analysis, "download": run_download}[job.kind](job)
    except (AudioError, AdapterError, storage.StorageError, ValueError) as error:
        log.exception("Job failed")
        finish(job_id, "failed", str(error))
    except Exception as error:
        log.exception("Unexpected error")
        finish(job_id, "failed", f"Error inesperado ({type(error).__name__}). Consulta el registro del trabajo.")


if __name__ == "__main__":
    main()
