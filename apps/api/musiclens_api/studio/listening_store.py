"""Persisted listening scripts: create from a preset or settings, list, read (with staleness), edit and delete.

Persisted data (cues, settings) is kept apart from runtime state (seen, pinned and saved cues). A script written
for another analysis or set of corrections is marked stale and stays readable as history; regenerating builds a
new revision of it for the current state.
"""

from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ListeningScript, now
from ..services.library import NotFound, Song
from . import listening_script as scripts
from .store import StoreError

MAX_SCRIPTS_PER_PROJECT = 30


def view(item: ListeningScript, current_fingerprint: str | None = None) -> dict:
    return {
        "id": item.id, "projectId": item.project_id, "runId": item.run_id, "revision": item.revision,
        "schemaVersion": item.schema_version, "title": item.title, "focus": item.focus, "style": item.style,
        "level": item.level, "density": item.density, "generator": item.generator, "author": item.author,
        "config": item.config, "cues": item.cues, "limitations": item.limitations, "state": item.state,
        "stale": current_fingerprint is not None and item.fingerprint != current_fingerprint,
        "createdAt": item.created_at, "updatedAt": item.updated_at,
    }


def _settings(preset: str | None, focus: str | None, style: str | None, density: str | None) -> dict:
    base = dict(scripts.PRESETS.get(preset or "", scripts.PRESETS["enjoy"]))
    settings = {**base, **{k: v for k, v in (("focus", focus), ("style", style), ("density", density)) if v}}
    if settings["focus"] not in scripts.FOCUSES:
        raise StoreError(f"Enfoque desconocido. Usa: {', '.join(scripts.FOCUSES)}.")
    if settings["style"] not in scripts.STYLES:
        raise StoreError(f"Estilo desconocido. Usa: {', '.join(scripts.STYLES)}.")
    if settings["density"] not in scripts.DENSITIES:
        raise StoreError(f"Densidad desconocida. Usa: {', '.join(scripts.DENSITIES)}.")
    return settings


def create(session: Session, project_id: str, preset: str | None = None, focus: str | None = None,
           style: str | None = None, density: str | None = None, title: str | None = None,
           author: str = "user", emphasis: dict | None = None) -> dict:
    song = Song(session, project_id)
    count = len(session.scalars(select(ListeningScript.id).where(ListeningScript.project_id == project_id)).all())
    if count >= MAX_SCRIPTS_PER_PROJECT:
        raise StoreError(f"Hay {count} guiones en esta canción: borra alguno antes de crear otro.")
    settings = _settings(preset, focus, style, density)
    built = scripts.generate(song, settings["focus"], settings["style"], settings["density"], emphasis)
    item = ListeningScript(
        project_id=project_id, run_id=song.project.active_run_id, revision=len(song.corrections),
        fingerprint=scripts.fingerprint(song), schema_version=scripts.SCHEMA_VERSION,
        title=(title or settings["title"])[:200], focus=settings["focus"], style=settings["style"],
        density=settings["density"], generator="rules" if author == "user" else "mentor", author=author,
        config={"preset": preset, **({"emphasis": emphasis} if emphasis else {})}, cues=built["cues"], limitations=built["limitations"], state={},
    )
    session.add(item)
    session.flush()
    return view(item, item.fingerprint)


def _get(session: Session, script_id: str) -> ListeningScript:
    item = session.get(ListeningScript, script_id)
    if item is None:
        raise NotFound("Ese guion de escucha no existe.")
    return item


def list_scripts(session: Session, project_id: str) -> list[dict]:
    current = scripts.fingerprint(Song(session, project_id))
    query = select(ListeningScript).where(ListeningScript.project_id == project_id)
    return [view(item, current) for item in session.scalars(query.order_by(ListeningScript.updated_at.desc()))]


def get(session: Session, script_id: str) -> dict:
    item = _get(session, script_id)
    return view(item, scripts.fingerprint(Song(session, item.project_id)))


def update(session: Session, script_id: str, title: str | None = None, cues: list[dict] | None = None,
           state: dict | None = None) -> dict:
    """Edit the title, the cues (validated one by one: ranges, ids, fields) or the runtime state."""
    item = _get(session, script_id)
    song = Song(session, item.project_id)
    if title is not None:
        item.title = title[:200]
    if cues is not None:
        item.cues = _validated(cues, song.project.duration or 0)
        item.generator = "user" if item.generator == "rules" else item.generator
    if state is not None:
        item.state = {key: value for key, value in state.items() if key in ("seen", "pinned", "saved")}
    item.updated_at = now()
    return view(item, scripts.fingerprint(song))


def _validated(cues: list[dict], duration: float) -> list[dict]:
    if len(cues) > 60:
        raise StoreError("Un guion admite como máximo 60 comentarios.")
    clean, seen = [], set()
    for index, raw in enumerate(cues):
        try:
            cue = scripts.Cue(**raw).model_dump()
        except ValidationError as error:
            first = error.errors()[0]
            raise StoreError(f"Comentario {index + 1}: {'.'.join(map(str, first['loc']))}: {first['msg']}") from error
        if cue["id"] in seen:
            raise StoreError(f"Comentario {index + 1}: id repetido.")
        if cue["phenomenon"]["end"] > duration + 1:
            raise StoreError(f"Comentario {index + 1}: fuera de la canción.")
        seen.add(cue["id"])
        clean.append(cue)
    return sorted(clean, key=lambda c: c["perceive"]["start"])


def regenerate(session: Session, script_id: str) -> dict:
    """Rebuild the cues for the current analysis with the same settings; the title and runtime state stay."""
    item = _get(session, script_id)
    song = Song(session, item.project_id)
    built = scripts.generate(song, item.focus, item.style, item.density, item.config.get("emphasis"))
    item.cues, item.limitations = built["cues"], built["limitations"]
    item.run_id, item.revision, item.fingerprint = song.project.active_run_id, len(song.corrections), scripts.fingerprint(song)
    item.generator = "rules"
    item.updated_at = now()
    return view(item, item.fingerprint)


def delete(session: Session, script_id: str) -> None:
    session.delete(_get(session, script_id))
