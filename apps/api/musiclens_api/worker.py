"""Persistent queue worker: one heavy job at a time, each in its own process group."""

from __future__ import annotations

import fcntl
import logging
import os
import signal
import subprocess
import sys
import time

import psutil
from sqlalchemy import select

from .config import get_settings
from .database import migrate, session_scope
from .models import Job, now
from .run_job import finish

log = logging.getLogger("musiclens.worker")
POLL_SECONDS = 0.5
KILL_AFTER_SECONDS = 4


class Worker:
    def __init__(self):
        self.stopping = False

    def run_forever(self) -> None:
        self._recover()
        while not self.stopping:
            job_id = self._claim()
            if job_id:
                self._supervise(job_id)
            else:
                time.sleep(POLL_SECONDS)

    def stop(self, *_signal) -> None:
        self.stopping = True

    def _recover(self) -> None:
        """Jobs left running by a crash become interrupted. Finished stages are cached, so retrying is cheap."""
        with session_scope() as session:
            stale = list(session.scalars(select(Job.id).where(Job.status == "running")))
        for job_id in stale:
            finish(job_id, "interrupted", "La aplicación se cerró durante el análisis. Puedes reintentarlo.")

    def _claim(self) -> str | None:
        with session_scope() as session:
            job = session.scalar(select(Job).where(Job.status == "queued").order_by(Job.created_at).limit(1))
            if job is None:
                return None
            job.status, job.started_at = "running", now()
            return job.id

    def _supervise(self, job_id: str) -> None:
        log.info("Job %s started", job_id)
        peak = 0
        with open(get_settings().logs_dir / f"job-{job_id}.log", "w") as output:
            process = subprocess.Popen(
                [sys.executable, "-m", "musiclens_api.run_job", job_id],
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            while process.poll() is None:
                if self.stopping or self._cancel_requested(job_id):
                    self._terminate(process)
                    status = "interrupted" if self.stopping else "cancelled"
                    finish(job_id, status, "Análisis detenido." if status == "cancelled" else "La aplicación se cerró.")
                    return
                peak = max(peak, _tree_rss_mb(process.pid))
                time.sleep(POLL_SECONDS)
        with session_scope() as session:
            job = session.get(Job, job_id)
            if job is None:
                return  # the project was deleted meanwhile
            job.peak_rss_mb = peak
            crashed = job.status == "running"
        if crashed:
            finish(
                job_id, "failed", f"El proceso de análisis terminó de forma inesperada (código {process.returncode})."
            )
        log.info("Job %s finished, peak memory %s MB", job_id, peak)

    def _cancel_requested(self, job_id: str) -> bool:
        with session_scope() as session:
            job = session.get(Job, job_id)
            return job is None or job.cancel_requested

    def _terminate(self, process: subprocess.Popen) -> None:
        """Stop the job and any model it started."""
        _signal_group(process.pid, signal.SIGTERM)
        try:
            process.wait(KILL_AFTER_SECONDS)
        except subprocess.TimeoutExpired:
            pass
        _signal_group(process.pid, signal.SIGKILL)
        process.wait()


def _signal_group(group: int, number: int) -> None:
    try:
        os.killpg(group, number)
    except (ProcessLookupError, PermissionError):
        log.debug("Process group %s already gone", group)


def _tree_rss_mb(pid: int) -> int:
    try:
        root = psutil.Process(pid)
        return sum(p.memory_info().rss for p in [root, *root.children(recursive=True)]) // 1_000_000
    except psutil.Error:
        return 0


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    settings.create_folders()
    with open(settings.data_dir / "worker.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("Another MusicLens worker is already running.")
        migrate()
        worker = Worker()
        signal.signal(signal.SIGTERM, worker.stop)
        signal.signal(signal.SIGINT, worker.stop)
        worker.run_forever()


if __name__ == "__main__":
    main()
