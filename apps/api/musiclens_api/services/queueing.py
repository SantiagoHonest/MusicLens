"""Queueing of analysis jobs, shared by the library routes and the mentor's reanalysis request."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AnalysisRun, Job, Project

ACTIVE = ("queued", "running")


def has_active_job(session: Session, project_id: str) -> bool:
    return session.scalar(select(Job.id).where(Job.project_id == project_id, Job.status.in_(ACTIVE))) is not None


def queue_analysis(session: Session, project: Project, profile: str, stages: list[str]) -> Job:
    """A new run. Stages listed in `stages` are recomputed even if cached; the earlier run is kept for comparison."""
    run = AnalysisRun(project_id=project.id, profile=profile)
    session.add(run)
    session.flush()
    job = Job(kind="analysis", project_id=project.id, run_id=run.id, payload={"stages": stages})
    session.add(job)
    project.analysis_status = "queued"
    session.flush()
    return job
