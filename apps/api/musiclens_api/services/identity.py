"""Identity of the work (title, artist, composer, album…), kept apart from the technical facts of the recording.

Nothing here feeds an analyzer or a cache key, so editing it never invalidates an analysis. Each descriptive field
records who stated it: `confirmed` (the user wrote it or accepted a proposal) or nothing at all. Suggestions from the
mentor stay in `proposals` until the user accepts them.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Project, ProjectIdentity, new_id, now

TEXT_FIELDS = ("work_title", "composer", "album", "version")
FIELDS = (*TEXT_FIELDS, "artist", "year", "authorship", "notes", "external_refs")
AUTHORSHIP = ("own", "external", "unknown")
IMPORT_SOURCES = ("file", "microphone", "tab-capture", "recording", "midi", "synthmate")
INTEGRITY = ("unknown", "complete", "gaps")
MAX_PROPOSALS = 20
FROM_PROJECT_TYPE = {"audio": "file", "recording": "recording", "midi": "midi", "synthmate": "synthmate"}

SNAKE = {"workTitle": "work_title", "references": "external_refs"}


class IdentityError(Exception):
    """Readable reason why a value is not accepted."""


def clean_value(field: str, value):
    """Normalise one descriptive value, or raise IdentityError. Empty text means 'not set'."""
    if field in (*TEXT_FIELDS, "artist"):
        text = (value or "").strip() if isinstance(value, str) or value is None else None
        if text is None:
            raise IdentityError(f"«{field}» debe ser texto.")
        if len(text) > 300:
            raise IdentityError(f"«{field}» admite 300 caracteres como máximo.")
        return text or None
    if field == "notes":
        text = (value or "").strip() if isinstance(value, str) or value is None else None
        if text is None or len(text) > 4000:
            raise IdentityError("Las observaciones deben ser texto de hasta 4000 caracteres.")
        return text or None
    if field == "year":
        if value in (None, ""):
            return None
        if isinstance(value, bool) or not isinstance(value, int) or not 1000 <= value <= 2100:
            raise IdentityError("El año debe estar entre 1000 y 2100.")
        return value
    if field == "authorship":
        if value is None:
            return "unknown"
        if value not in AUTHORSHIP:
            raise IdentityError(f"La autoría debe ser una de: {', '.join(AUTHORSHIP)}.")
        return value
    if field == "external_refs":
        return _clean_references([] if value is None else value)
    raise IdentityError(f"Campo desconocido: {str(field)[:40]}.")


def _clean_references(value) -> list[dict]:
    if not isinstance(value, list) or len(value) > 10:
        raise IdentityError("Las referencias son una lista de hasta 10 enlaces.")
    cleaned = []
    for item in value:
        url = str(item.get("url", "")).strip() if isinstance(item, dict) else ""
        if not url.startswith(("http://", "https://")) or len(url) > 500:
            raise IdentityError("Cada referencia necesita un enlace http(s) de hasta 500 caracteres.")
        cleaned.append({"label": str(item.get("label", "")).strip()[:100], "url": url})
    return cleaned


def get_or_create(session: Session, project: Project) -> ProjectIdentity:
    item = session.get(ProjectIdentity, project.id)
    if item is None:
        item = ProjectIdentity(project_id=project.id, import_source=FROM_PROJECT_TYPE.get(project.source_type, "file"),
                               external_refs=[], capture_integrity={"status": "unknown"}, provenance={},
                               proposals=[], authorship="unknown")
        session.add(item)
        session.flush()
    return item


def record_import(session: Session, project: Project, import_source: str | None, integrity: dict | None) -> None:
    """Remember how the recording arrived. The client reports it; 'unknown' integrity is the honest default."""
    item = get_or_create(session, project)
    if import_source in IMPORT_SOURCES:
        item.import_source = import_source
    if integrity and integrity.get("status") in INTEGRITY:
        item.capture_integrity = {"status": integrity["status"], "note": str(integrity.get("note", ""))[:300]}
    if project.artist:
        _mark(item, "artist", "user")


def _mark(item: ProjectIdentity, field: str, source: str) -> None:
    item.provenance = {**item.provenance, field: {"status": "confirmed", "source": source, "updatedAt": now()}}


def update(session: Session, project: Project, changes: dict, source: str = "user") -> dict:
    """Apply user-confirmed changes. `changes` uses model field names (work_title, external_refs…)."""
    item = get_or_create(session, project)
    cleaned = {field: clean_value(field, value) for field, value in changes.items()}  # validate all, then write
    for field, value in cleaned.items():
        if field == "artist":
            project.artist = value
        else:
            setattr(item, field, value)
        _mark(item, field, source)
    item.proposals = [p for p in item.proposals if p["field"] not in cleaned]
    item.updated_at = now()
    session.flush()
    return view(session, project)


def propose(session: Session, project: Project, field: str, value, source: str, reason: str) -> dict:
    """Store a suggestion (from the mentor or an external source). It changes nothing until the user accepts it."""
    if field == "artist" and project.artist:
        current = project.artist
    elif field != "artist":
        current = getattr(get_or_create(session, project), field)
    else:
        current = None
    item = get_or_create(session, project)
    if item.provenance.get(field, {}).get("status") == "confirmed" and current not in (None, [], ""):
        raise IdentityError(f"«{field}» ya está confirmado por el usuario. Pídele que lo cambie él.")
    proposal = {"id": new_id(), "field": field, "value": clean_value(field, value), "source": source[:40],
                "reason": reason[:300], "createdAt": now()}
    others = [p for p in item.proposals if p["field"] != field]
    item.proposals = [*others, proposal][-MAX_PROPOSALS:]
    item.updated_at = now()
    session.flush()
    return proposal


def resolve_proposal(session: Session, project: Project, proposal_id: str, accept: bool) -> dict:
    item = get_or_create(session, project)
    found = next((p for p in item.proposals if p["id"] == proposal_id), None)
    if found is None:
        raise IdentityError("Esa propuesta ya no existe.")
    item.proposals = [p for p in item.proposals if p["id"] != proposal_id]
    if accept:
        return update(session, project, {found["field"]: found["value"]}, source=f"accepted:{found['source']}")
    item.updated_at = now()
    session.flush()
    return view(session, project)


def display_title(project: Project, item: ProjectIdentity | None) -> str:
    return (item.work_title if item and item.work_title else None) or project.title


def view(session: Session, project: Project) -> dict:
    """Descriptive data (with provenance) apart from what was observed in the file."""
    item = get_or_create(session, project)
    return {
        "projectName": project.title,
        "displayTitle": display_title(project, item),
        "workTitle": item.work_title, "artist": project.artist, "composer": item.composer, "album": item.album,
        "year": item.year, "version": item.version, "authorship": item.authorship,
        "references": item.external_refs, "notes": item.notes, "tags": project.tags,
        "provenance": item.provenance, "proposals": item.proposals,
        "observed": {"durationSeconds": project.duration, "sourceType": project.source_type,
                     "importSource": item.import_source, "captureIntegrity": item.capture_integrity,
                     "originalName": project.original_name, "audioSha256": project.audio_sha256[:12]},
    }


def compact(session: Session, project: Project) -> dict:
    """Short form for the mentor: only what is set, and which values the user has not confirmed."""
    full = view(session, project)
    descriptive = {key: full[key] for key in ("workTitle", "artist", "composer", "album", "year", "version",
                                              "authorship", "references", "notes") if full[key] not in (None, [], "")}
    if descriptive.get("authorship") == "unknown":
        del descriptive["authorship"]
    unconfirmed = [key for key in descriptive if SNAKE.get(key, key) not in full["provenance"]]
    return {"projectName": full["projectName"], "displayTitle": full["displayTitle"], **descriptive,
            "unconfirmed": unconfirmed,
            "pendingProposals": [{k: p[k] for k in ("id", "field", "value", "source")} for p in full["proposals"]],
            "observed": full["observed"]}
