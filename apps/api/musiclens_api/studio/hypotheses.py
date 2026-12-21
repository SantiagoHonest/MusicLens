"""Hypothesis Lab: provisional musical claims that evolve with the evidence. No numeric confidence, ever.

The status is the mentor's reading, but the server refuses statuses the record cannot back up: a claim cannot be
`supported` without independent evidence in its favour, nor when evidence against it is still attached.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Hypothesis, Investigation, ResearchSession, new_id, now

STATUSES = {
    "proposed": "Propuesta",
    "investigating": "En investigación",
    "partially-supported": "Parcialmente respaldada",
    "supported": "Respaldada por las evidencias disponibles",
    "contradicted": "Contradicha",
    "indeterminate": "Indeterminada",
    "user-reviewed": "Revisada por el usuario",
}
EVIDENCE_KINDS = ("investigation", "insight", "finding", "evidence-id")
DIRECTIONS = ("supports", "contradicts")
MAX_ITEMS = 40


class HypothesisError(Exception):
    """Readable reason why a hypothesis change is not accepted."""


def _text(value: object, name: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HypothesisError(f"«{name}» necesita texto.")
    return value.strip()[:limit]


def _get(session: Session, hypothesis_id: str) -> Hypothesis:
    item = session.get(Hypothesis, hypothesis_id)
    if item is None:
        raise HypothesisError("No existe esa hipótesis.")
    return item


def view(item: Hypothesis) -> dict:
    return {"id": item.id, "sessionId": item.session_id, "projectId": item.project_id, "question": item.question,
            "claim": item.claim, "start": item.start, "end": item.end, "entities": item.entities,
            "contextRefs": item.context_refs, "supporting": item.supporting, "contradicting": item.contradicting,
            "pending": item.pending, "alternatives": item.alternatives, "limitations": item.limitations,
            "validations": item.validations, "observations": item.observations, "status": item.status,
            "statusLabel": STATUSES[item.status], "history": item.history, "author": item.author,
            "createdAt": item.created_at, "updatedAt": item.updated_at}


def _record_status(item: Hypothesis, status: str, reason: str, by: str) -> None:
    item.status = status
    item.history = [*item.history, {"status": status, "reason": reason[:300], "by": by, "at": now()}]


def create(session: Session, claim: str, question: str, author: str, session_id: str | None = None,
           project_id: str | None = None, start: float | None = None, end: float | None = None,
           entities: dict | None = None, context_refs: list[str] | None = None, alternatives: list[str] | None = None,
           limitations: list[str] | None = None, pending: list[str] | None = None) -> dict:
    research = session.get(ResearchSession, session_id) if session_id else None
    if session_id and research is None:
        raise HypothesisError("No existe esa sesión de investigación.")
    if research and research.project_id and project_id and research.project_id != project_id:
        raise HypothesisError("El proyecto no coincide con el de la sesión.")
    refs = context_refs or []
    if refs and not research:
        raise HypothesisError("Para citar contexto indica la sesión que lo contiene.")
    if research and (missing := [r for r in refs if r not in {c["id"] for c in research.context}]):
        raise HypothesisError(f"Contexto desconocido en la sesión: {missing[0][:40]}.")
    if (start is None) != (end is None) or (start is not None and end <= start):
        raise HypothesisError("La región necesita inicio y fin, con el fin posterior al inicio.")
    item = Hypothesis(session_id=session_id, project_id=project_id or (research.project_id if research else None),
                      question=_text(question, "question", 500), claim=_text(claim, "claim", 500), start=start, end=end,
                      entities=entities or {}, context_refs=refs, alternatives=[_text(a, "alternative", 300) for a in
                                                                                alternatives or []],
                      limitations=[_text(x, "limitation", 300) for x in limitations or []],
                      pending=[{"id": new_id(), "text": _text(p, "pending", 300), "done": False} for p in pending or []],
                      supporting=[], contradicting=[], validations=[], observations=[], history=[], author=author)
    _record_status(item, "proposed", "Creada", author)
    session.add(item)
    session.flush()
    return view(item)


def attach_evidence(session: Session, hypothesis_id: str, direction: str, kind: str, ref: str, note: str,
                    by: str) -> dict:
    """Link existing evidence. An investigation keeps the origin it was run with, so assisted evidence stays visible."""
    item = _get(session, hypothesis_id)
    if direction not in DIRECTIONS or kind not in EVIDENCE_KINDS:
        raise HypothesisError(f"Dirección ({', '.join(DIRECTIONS)}) o tipo ({', '.join(EVIDENCE_KINDS)}) no válidos.")
    entry = {"id": new_id(), "kind": kind, "ref": ref[:120], "note": note[:300], "by": by, "at": now(),
             "assisted": False}
    if kind == "investigation":
        investigation = session.get(Investigation, ref)
        if investigation is None or (item.project_id and investigation.project_id != item.project_id):
            raise HypothesisError("Esa investigación no existe en el proyecto de la hipótesis.")
        entry["assisted"] = investigation.origin == "context-assisted"
        entry["origin"] = investigation.origin
        item.project_id = item.project_id or investigation.project_id
    field = "supporting" if direction == "supports" else "contradicting"
    if len(getattr(item, field)) >= MAX_ITEMS:
        raise HypothesisError(f"La hipótesis admite {MAX_ITEMS} evidencias por lado.")
    setattr(item, field, [*getattr(item, field), entry])
    if item.status == "proposed":
        _record_status(item, "investigating", "Se adjuntó la primera evidencia", by)
    item.updated_at = now()
    session.flush()
    return view(item)


def _check_status(item: Hypothesis, status: str) -> None:
    independent = [e for e in item.supporting if not e["assisted"]]
    if status == "supported" and not independent:
        raise HypothesisError("«Respaldada» necesita al menos una evidencia a favor que no dependa del contexto "
                              "externo. Investiga sin candidato (analyze_dimension) y adjúntala.")
    if status == "supported" and item.contradicting:
        raise HypothesisError("Hay evidencia en contra adjunta: usa «partially-supported» o explica por qué no "
                              "pesa y retírala.")
    if status == "partially-supported" and not item.supporting:
        raise HypothesisError("«Parcialmente respaldada» necesita alguna evidencia a favor.")
    if status == "contradicted" and not item.contradicting:
        raise HypothesisError("«Contradicha» necesita evidencia en contra adjunta.")
    if status == "user-reviewed" and not item.observations:
        raise HypothesisError("«Revisada por el usuario» necesita una observación suya (record_user_observation).")


def update(session: Session, hypothesis_id: str, changes: dict, by: str) -> dict:
    """Any of: claim, question, region, entities, addAlternatives, addLimitations, addPending, completePending,
    removeEvidence, status + reason."""
    item = _get(session, hypothesis_id)
    if "claim" in changes:
        item.claim = _text(changes["claim"], "claim", 500)
    if "question" in changes:
        item.question = _text(changes["question"], "question", 500)
    if "start" in changes or "end" in changes:
        start, end = changes.get("start", item.start), changes.get("end", item.end)
        if (start is None) != (end is None) or (start is not None and end <= start):
            raise HypothesisError("La región necesita inicio y fin, con el fin posterior al inicio.")
        item.start, item.end = start, end
    if "entities" in changes:
        item.entities = changes["entities"]
    item.alternatives = [*item.alternatives, *(_text(a, "alternative", 300) for a in changes.get("addAlternatives", []))]
    item.limitations = [*item.limitations, *(_text(x, "limitation", 300) for x in changes.get("addLimitations", []))]
    item.pending = [*item.pending, *({"id": new_id(), "text": _text(p, "pending", 300), "done": False}
                                     for p in changes.get("addPending", []))]
    done = set(changes.get("completePending", []))
    item.pending = [{**p, "done": p["done"] or p["id"] in done} for p in item.pending]
    drop = set(changes.get("removeEvidence", []))
    item.supporting = [e for e in item.supporting if e["id"] not in drop]
    item.contradicting = [e for e in item.contradicting if e["id"] not in drop]
    if status := changes.get("status"):
        if status not in STATUSES:
            raise HypothesisError(f"Estado desconocido. Usa: {', '.join(STATUSES)}.")
        _check_status(item, status)
        _record_status(item, status, str(changes.get("reason", ""))[:300], by)
    item.updated_at = now()
    session.flush()
    return view(item)


def add_observation(session: Session, hypothesis_id: str, text: str, by: str = "user") -> dict:
    item = _get(session, hypothesis_id)
    item.observations = [*item.observations, {"id": new_id(), "text": _text(text, "observation", 1000), "by": by,
                                              "at": now()}]
    item.updated_at = now()
    session.flush()
    return view(item)


def add_validation(session: Session, hypothesis_id: str, kind: str, ref: str, note: str) -> dict:
    """An auditory check prepared for the user (a listening exercise, a comparison). Preparing it proves nothing."""
    item = _get(session, hypothesis_id)
    item.validations = [*item.validations, {"id": new_id(), "kind": kind[:40], "ref": ref[:120], "note": note[:300],
                                            "at": now()}]
    item.updated_at = now()
    session.flush()
    return view(item)


def get_row(session: Session, hypothesis_id: str) -> Hypothesis:
    return _get(session, hypothesis_id)


def get(session: Session, hypothesis_id: str) -> dict:
    return view(_get(session, hypothesis_id))


def list_for(session: Session, project_id: str | None = None, session_id: str | None = None) -> list[dict]:
    query = select(Hypothesis).order_by(Hypothesis.updated_at.desc())
    if project_id:
        query = query.where(Hypothesis.project_id == project_id)
    if session_id:
        query = query.where(Hypothesis.session_id == session_id)
    return [view(h) for h in session.scalars(query)]


def delete(session: Session, hypothesis_id: str) -> None:
    session.delete(_get(session, hypothesis_id))
