"""Job state, cancellation and live progress over SSE."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..database import get_session, session_scope
from ..models import AnalysisRun, Job
from ..run_job import finish
from ..schemas import JobOut
from ..services import library

router = APIRouter(prefix="/jobs", tags=["jobs"])
STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def recent_jobs(session: Session) -> list[dict]:
    active = Job.status.in_(("queued", "running"))
    latest = select(Job.id).order_by(Job.created_at.desc()).limit(10).scalar_subquery()
    jobs = session.scalars(select(Job).where(active | Job.id.in_(latest)).order_by(Job.created_at.desc()))
    views = []
    for job in jobs:
        run = session.get(AnalysisRun, job.run_id) if job.run_id else None
        views.append({**library.job_view(job), "stages": run.stages if run else {}})
    return views


@router.get("/stream")
async def stream_jobs(request: Request) -> StreamingResponse:
    """Full state on connect and on every change, so a reconnecting client never misses anything."""

    def snapshot() -> str:
        with session_scope() as session:
            return json.dumps(recent_jobs(session))

    async def events():
        previous, idle = None, 0
        while not await request.is_disconnected():
            current = await run_in_threadpool(snapshot)
            if current != previous:
                previous, idle = current, 0
                yield f"data: {current}\n\n"
            elif idle >= 30:
                idle = 0
                yield ": keep-alive\n\n"
            idle += 1
            await asyncio.sleep(0.5)

    return StreamingResponse(events(), media_type="text/event-stream", headers=STREAM_HEADERS)


@router.get("")
def list_jobs(session: Session = Depends(get_session)) -> list[JobOut]:
    return recent_jobs(session)


@router.get("/{job_id}")
def get_job(job_id: str, session: Session = Depends(get_session)) -> JobOut:
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "No existe ese trabajo.")
    run = session.get(AnalysisRun, job.run_id) if job.run_id else None
    return {**library.job_view(job), "stages": run.stages if run else {}}


@router.post("/{job_id}/cancel", status_code=202)
def cancel_job(job_id: str, session: Session = Depends(get_session)) -> JobOut:
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "No existe ese trabajo.")
    if job.status == "queued":
        session.commit()
        finish(job_id, "cancelled", "Análisis detenido.")
        session.refresh(job)
    elif job.status == "running":
        job.cancel_requested = True  # the worker kills the process group
    return library.job_view(job)
