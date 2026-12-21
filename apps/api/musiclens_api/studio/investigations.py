"""Investigations: questions put to the recording, logged with their origin and reproducible from the cache.

The analyzers know nothing about the session or its context. This layer only classifies each request:
  independent      the base reading, asked without a question or parameters
  specific         a targeted question (region, parameters, hypothesis) that uses nothing from outside the audio
  context-assisted an external candidate or prior is used (tempo-check, key-check, or context refs were given)
The result stays in the analyzer cache; the log keeps what was asked, why, and which run and version answered.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Hypothesis, Investigation, Job, ResearchSession
from ..services.library import Song
from ..services.queueing import has_active_job, queue_analysis
from . import analyzers
from .candidate_checks import CANDIDATE_ANALYZERS
from .run_compare import compare_runs

ORIGINS = {
    "independent": "Análisis independiente",
    "specific": "Investigación específica",
    "context-assisted": "Asistida por contexto",
}
ASSISTED_ANALYZERS = {a.id for a in CANDIDATE_ANALYZERS}
MAX_LOG = 200


class InvestigationError(Exception):
    """Readable reason why an investigation cannot be requested."""


def classify(analyzer_id: str, params: dict, context_refs: list[str], hypothesis_id: str | None) -> str:
    if context_refs or analyzer_id in ASSISTED_ANALYZERS:
        return "context-assisted"
    return "specific" if params or hypothesis_id else "independent"


def view(item: Investigation) -> dict:
    return {"id": item.id, "projectId": item.project_id, "sessionId": item.session_id,
            "hypothesisId": item.hypothesis_id, "analyzer": item.analyzer, "params": item.params,
            "origin": item.origin, "originLabel": ORIGINS.get(item.origin, item.origin), "purpose": item.purpose,
            "contextRefs": item.context_refs, "status": item.status, "jobId": item.job_id, "runId": item.run_id, "version": item.version,
            "summary": item.summary, "supersedes": item.supersedes, "error": item.error, "createdAt": item.created_at}


def _check_links(session: Session, song: Song, session_id: str | None, hypothesis_id: str | None,
                 context_refs: list[str]) -> None:
    if session_id:
        research = session.get(ResearchSession, session_id)
        if research is None:
            raise InvestigationError("No existe esa sesión de investigación.")
        if research.project_id != song.project.id:
            raise InvestigationError("La sesión no está asociada a este proyecto. Usa attach_project_to_session.")
        known = {c["id"] for c in research.context}
        if missing := [ref for ref in context_refs if ref not in known]:
            raise InvestigationError(f"Contexto desconocido en la sesión: {missing[0][:40]}.")
    elif context_refs:
        raise InvestigationError("Para citar contexto indica también la sesión que lo contiene.")
    if hypothesis_id:
        hypothesis = session.get(Hypothesis, hypothesis_id)
        if hypothesis is None or (hypothesis.project_id and hypothesis.project_id != song.project.id):
            raise InvestigationError("Esa hipótesis no existe en este proyecto.")


def _summary(envelope: dict) -> dict:
    data = envelope.get("data", {})
    return {"verdict": data.get("verdict"), "findings": len(envelope.get("findings", [])),
            "cached": envelope.get("cached", False), "limitations": envelope.get("limitations", [])[:3]}


def request(session: Session, song: Song, analyzer_id: str, params: dict, purpose: str,
            session_id: str | None = None, hypothesis_id: str | None = None, context_refs: list[str] | None = None,
            supersedes: str | None = None) -> tuple[dict, dict]:
    """Run (or fetch from cache) one analyzer and log it. Returns the log entry and the analyzer envelope."""
    refs = context_refs or []
    _check_links(session, song, session_id, hypothesis_id, refs)
    analyzer = analyzers.resolve(analyzer_id)
    clean = {k: v for k, v in params.items() if v is not None and k in {*analyzer.parameters, "start", "end"}}
    item = Investigation(project_id=song.project.id, session_id=session_id, hypothesis_id=hypothesis_id,
                         analyzer=analyzer.id, params=clean, purpose=purpose[:500], context_refs=refs,
                         origin=classify(analyzer.id, clean, refs, hypothesis_id), supersedes=supersedes,
                         run_id=song.run_id, version=analyzer.version)
    try:
        envelope = analyzers.run_cached(song, analyzer.id, clean)
        item.status, item.summary = "done", _summary(envelope)
    except analyzers.AnalyzerError as error:
        envelope, item.status, item.error = {}, "failed", str(error)
    session.add(item)
    session.flush()
    _trim_log(session, song.project.id)
    return view(item), envelope


REANALYSIS = "reanalysis"
JOB_DONE = ("succeeded", "partial")
JOB_FAILED = ("failed", "cancelled", "interrupted")


def request_reanalysis(session: Session, song: Song, profile: str, stages: list[str], purpose: str,
                       session_id: str | None = None) -> dict:
    """Queue a new analysis run for selected stages. The earlier run is kept, so the two can be compared."""
    _check_links(session, song, session_id, None, [])
    if has_active_job(session, song.project.id):
        raise InvestigationError("Ya hay un análisis en curso para esta canción: espera a que termine.")
    job = queue_analysis(session, song.project, profile, stages)
    item = Investigation(project_id=song.project.id, session_id=session_id, analyzer=REANALYSIS, origin="specific",
                         params={"profile": profile, "stages": stages}, purpose=purpose[:500], status="queued",
                         job_id=job.id, run_id=job.run_id, summary={"previousRunId": song.run_id})
    session.add(item)
    session.flush()
    return view(item)


def _refresh_reanalysis(session: Session, item: Investigation) -> None:
    """Follow the job: when it ends, keep what changed against the run it replaced."""
    job = session.get(Job, item.job_id) if item.job_id else None
    if job is None or item.status in ("done", "failed"):
        return
    if job.status in JOB_DONE:
        previous = item.summary.get("previousRunId")
        comparison = compare_runs(session, previous, item.run_id) if previous else {
            "available": False, "reason": "No había un análisis anterior con el que comparar."}
        item.status, item.summary = "done", {**item.summary, "comparison": comparison, "jobStatus": job.status}
    elif job.status in JOB_FAILED:
        item.status, item.error = "failed", job.message or f"El análisis terminó como «{job.status}»."
    else:
        item.status = "running" if job.status == "running" else "queued"


def _trim_log(session: Session, project_id: str) -> None:
    rows = list(session.scalars(select(Investigation).where(Investigation.project_id == project_id)
                                .order_by(Investigation.created_at.desc())))
    for row in rows[MAX_LOG:]:
        session.delete(row)


def get(session: Session, investigation_id: str) -> Investigation:
    item = session.get(Investigation, investigation_id)
    if item is None:
        raise InvestigationError("No existe esa investigación.")
    return item


def result(session: Session, investigation_id: str) -> dict:
    """The log entry plus the current reading. `stale` says the project was analysed again since it was asked."""
    item = get(session, investigation_id)
    song = Song(session, item.project_id)
    if item.analyzer == REANALYSIS:
        _refresh_reanalysis(session, item)
        return {"investigation": view(item), "envelope": None, "stale": False,
                "comparison": item.summary.get("comparison")}
    if item.status != "done":
        return {"investigation": view(item), "envelope": None, "stale": False, "comparison": None}
    envelope = analyzers.run_cached(song, item.analyzer, item.params)
    comparison = None
    if item.supersedes and (previous := session.get(Investigation, item.supersedes)):
        before = analyzers.run_cached(Song(session, previous.project_id), previous.analyzer, previous.params)
        comparison = {"previousId": previous.id, "paramsChanged": previous.params != item.params,
                      "dataChanged": _digest(before.get("data")) != _digest(envelope.get("data")),
                      "previousSummary": previous.summary}
    return {"investigation": view(item), "envelope": envelope, "stale": item.run_id != song.run_id,
            "comparison": comparison}


def _digest(data: object) -> str:
    return json.dumps(data, sort_keys=True, default=str)


def list_for(session: Session, project_id: str, session_id: str | None = None, hypothesis_id: str | None = None,
             limit: int = 30) -> list[dict]:
    query = select(Investigation).where(Investigation.project_id == project_id)
    if session_id:
        query = query.where(Investigation.session_id == session_id)
    if hypothesis_id:
        query = query.where(Investigation.hypothesis_id == hypothesis_id)
    return [view(i) for i in session.scalars(query.order_by(Investigation.created_at.desc()).limit(limit))]
