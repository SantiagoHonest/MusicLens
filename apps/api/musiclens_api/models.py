"""Database tables.

Tracks and notes are rows because they are queried by range. Beats, chords, sections, events and
motifs are always read whole per run, so each is one JSON artifact with stable item ids.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(300))
    artist: Mapped[str | None] = mapped_column(String(300))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    source_type: Mapped[str] = mapped_column(String(20))  # audio | recording | midi | synthmate
    original_name: Mapped[str] = mapped_column(String(300))
    original_file: Mapped[str] = mapped_column(String(60))  # file name inside the project folder
    audio_sha256: Mapped[str] = mapped_column(String(64), index=True)
    duration: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    opened_at: Mapped[str | None] = mapped_column(String(40))
    analysis_status: Mapped[str] = mapped_column(String(20), default="none")
    active_run_id: Mapped[str | None] = mapped_column(String(36))


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    profile: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    stages: Mapped[dict] = mapped_column(JSON, default=dict)
    manifest: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    finished_at: Mapped[str | None] = mapped_column(String(40))


class Artifact(Base):
    __tablename__ = "artifacts"

    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    payload: Mapped[dict | list] = mapped_column(JSON)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(20))  # analysis | download
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    stage: Mapped[str | None] = mapped_column(String(30))
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    peak_rss_mb: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    started_at: Mapped[str | None] = mapped_column(String(40))
    finished_at: Mapped[str | None] = mapped_column(String(40))


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(80))
    position: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(10))  # audio | midi | hybrid
    label: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(40))
    instrument: Mapped[str | None] = mapped_column(String(100))
    audio_path: Mapped[str | None] = mapped_column(String(200))  # relative to the audio cache folder
    is_drum: Mapped[bool] = mapped_column(Boolean, default=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    roles: Mapped[list] = mapped_column(JSON, default=list)
    activity: Mapped[dict] = mapped_column(JSON, default=dict)
    note_sources: Mapped[dict] = mapped_column(JSON, default=dict)  # transcription source -> note count
    active_source: Mapped[str | None] = mapped_column(String(40))


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    track_id: Mapped[str] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(40))
    start: Mapped[float] = mapped_column(Float)
    end: Mapped[float] = mapped_column(Float)
    pitch: Mapped[int] = mapped_column(Integer)
    velocity: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float | None] = mapped_column(Float)

    __table_args__ = (Index("ix_notes_range", "track_id", "source", "start"),)


class Correction(Base):
    """Versioned overlay of user edits. Analysis results are never modified."""

    __tablename__ = "corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(JSON)
    undone: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class Annotation(Base):
    __tablename__ = "annotations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    start: Mapped[float] = mapped_column(Float)
    end: Mapped[float | None] = mapped_column(Float)
    track_key: Mapped[str | None] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(Text)
    author: Mapped[str] = mapped_column(String(20), default="user")  # user | mentor
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    objective: Mapped[str] = mapped_column(Text)
    spec: Mapped[dict] = mapped_column(JSON)  # SynthMateExercise v1
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class MentorSession(Base):
    __tablename__ = "mentor_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class MentorMessage(Base):
    __tablename__ = "mentor_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("mentor_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSON, default=dict)  # model, tools used, context, interrupted
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class Preference(Base):
    __tablename__ = "preferences"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSON)


# --- Studio -------------------------------------------------------------------------------


class DerivedResult(Base):
    """Cached output of an on-demand analyzer. The key covers run, analyzer version, parameters and corrections."""

    __tablename__ = "derived_results"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    analyzer: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class Finding(Base):
    """A saved discovery: an analysis result, a mentor explanation or a note of the Learning Notebook."""

    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    # measurement | detection | inference | interpretation | correction
    kind: Mapped[str] = mapped_column(String(20))
    dimension: Mapped[str | None] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    concept: Mapped[str | None] = mapped_column(String(200))
    application: Mapped[str | None] = mapped_column(Text)  # how to use it in an original composition
    start: Mapped[float | None] = mapped_column(Float)
    end: Mapped[float | None] = mapped_column(Float)
    elements: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[str | None] = mapped_column(String(10))
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    visualization: Mapped[str | None] = mapped_column(String(40))
    presentation_id: Mapped[str | None] = mapped_column(String(36))
    experiment_id: Mapped[str | None] = mapped_column(String(36))
    learning_session_id: Mapped[str | None] = mapped_column(String(36))
    author: Mapped[str] = mapped_column(String(20), default="user")  # user | mentor | learning
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class Presentation(Base):
    """A validated AnalysisPresentation: a scene the interface can apply again later."""

    __tablename__ = "presentations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    payload: Mapped[dict] = mapped_column(JSON)
    author: Mapped[str] = mapped_column(String(20), default="mentor")
    saved: Mapped[bool] = mapped_column(Boolean, default=False)  # False: only the last one sent, kept for recovery
    presented_at: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class Experiment(Base):
    """A non-destructive experiment configuration (snapshot). Originals are never modified."""

    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    config: Mapped[dict] = mapped_column(JSON)
    saved: Mapped[bool] = mapped_column(Boolean, default=False)
    author: Mapped[str] = mapped_column(String(20), default="user")
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class LearningSession(Base):
    """A guided study: a predefined path or steps created by the mentor."""

    __tablename__ = "learning_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    path_id: Mapped[str | None] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    objective: Mapped[str] = mapped_column(Text, default="")
    steps: Mapped[list] = mapped_column(JSON, default=list)
    current: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | finished
    summary: Mapped[str | None] = mapped_column(Text)
    author: Mapped[str] = mapped_column(String(20), default="user")
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


# --- MusicLens Connect (native instruments, SynthMate first) --------------------------------------------------------


class ConnectClient(Base):
    """A paired instrument. Only the SHA-256 of its token is stored; revoking it closes its sessions."""

    __tablename__ = "connect_clients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    client_id: Mapped[str] = mapped_column(String(120), index=True)
    app_name: Mapped[str] = mapped_column(String(80))
    app_version: Mapped[str] = mapped_column(String(40))
    origin: Mapped[str] = mapped_column(String(300))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    permissions: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    expires_at: Mapped[str] = mapped_column(String(40))
    revoked_at: Mapped[str | None] = mapped_column(String(40))
    last_seen_at: Mapped[str | None] = mapped_column(String(40))


class NativeProject(Base):
    """An instrument project known to MusicLens: one per native id, never duplicated by new snapshots."""

    __tablename__ = "native_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source: Mapped[str] = mapped_column(String(20))  # synthmate
    native_id: Mapped[str] = mapped_column(String(200))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(300))
    latest_revision: Mapped[int] = mapped_column(Integer, default=0)
    analysed_revision: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class ConnectSession(Base):
    __tablename__ = "connect_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    client_row: Mapped[str] = mapped_column(ForeignKey("connect_clients.id", ondelete="CASCADE"), index=True)
    native_project_row: Mapped[str | None] = mapped_column(ForeignKey("native_projects.id", ondelete="SET NULL"))
    native_id: Mapped[str] = mapped_column(String(200))
    project_name: Mapped[str] = mapped_column(String(300))
    mode: Mapped[str] = mapped_column(String(20))  # snapshot | live | capture
    profile: Mapped[str] = mapped_column(String(20))  # symbolic | standard | deep
    state: Mapped[str] = mapped_column(String(20), default="connecting")
    started_at: Mapped[str] = mapped_column(String(40), default=now)
    finalized_at: Mapped[str | None] = mapped_column(String(40))
    last_event_sequence: Mapped[int] = mapped_column(Integer, default=0)
    events_received: Mapped[int] = mapped_column(Integer, default=0)
    events_dropped: Mapped[int] = mapped_column(Integer, default=0)
    assets_received: Mapped[int] = mapped_column(Integer, default=0)
    manifest_version: Mapped[str | None] = mapped_column(String(80))
    transport: Mapped[dict | None] = mapped_column(JSON)
    peer_capabilities: Mapped[dict | None] = mapped_column(JSON)
    last_error: Mapped[str | None] = mapped_column(Text)


class NativeRevision(Base):
    """A full snapshot of the project at one revision, kept exactly as received (the original data)."""

    __tablename__ = "native_revisions"
    __table_args__ = (UniqueConstraint("native_project_row", "revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    native_project_row: Mapped[str] = mapped_column(ForeignKey("native_projects.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str | None] = mapped_column(String(36))
    revision: Mapped[int] = mapped_column(Integer)
    snapshot_id: Mapped[str] = mapped_column(String(36))
    scope: Mapped[dict] = mapped_column(JSON)
    snapshot: Mapped[dict] = mapped_column(JSON)
    received_at: Mapped[str] = mapped_column(String(40), default=now)


class NativeEvent(Base):
    """One musical event of a session. (session, sequence) is unique: repeats are ignored."""

    __tablename__ = "native_events"
    __table_args__ = (UniqueConstraint("session_id", "sequence"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("connect_sessions.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_id: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(20))
    audio_time_ms: Mapped[float] = mapped_column(Float)
    revision: Mapped[int | None] = mapped_column(Integer)
    payload: Mapped[dict] = mapped_column(JSON)


class NativeAsset(Base):
    """An audio file sent by the instrument, stored under the project folder with a name MusicLens chooses."""

    __tablename__ = "native_assets"

    asset_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    native_project_row: Mapped[str | None] = mapped_column(ForeignKey("native_projects.id", ondelete="CASCADE"))
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    layer_id: Mapped[str | None] = mapped_column(String(120))
    capture_point: Mapped[str] = mapped_column(String(30))
    descriptor: Mapped[dict] = mapped_column(JSON)
    file_name: Mapped[str] = mapped_column(String(80))
    sha256: Mapped[str] = mapped_column(String(64))
    bytes: Mapped[int] = mapped_column(Integer)
    received_at: Mapped[str] = mapped_column(String(40), default=now)


class NativeManifest(Base):
    """SynthMateSemanticManifest by version: what the instrument says about itself."""

    __tablename__ = "native_manifests"

    manifest_version: Mapped[str] = mapped_column(String(80), primary_key=True)
    source: Mapped[str] = mapped_column(String(20))
    app_version: Mapped[str] = mapped_column(String(40))
    manifest: Mapped[dict] = mapped_column(JSON)
    received_at: Mapped[str] = mapped_column(String(40), default=now)


class ConnectCommand(Base):
    """A command sent to the instrument and what really happened to it."""

    __tablename__ = "connect_commands"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    command: Mapped[str] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20))  # requested|pending|done|rejected|failed|cancelled|timeout|disconnected
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(String(20), default="mentor")
    requested_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


# --- Pedagogy: insight feedback and listening scripts -------------------------------------------------------------


class InsightFeedback(Base):
    """What the user said about a Composition Insight. Keyed by the insight's stable id, so it survives re-analysis."""

    __tablename__ = "insight_feedback"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    insight_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    status: Mapped[str | None] = mapped_column(String(12))  # confirmed | rejected | unsure
    title: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class ListeningScript(Base):
    """A commented listening (ListeningScript v1): cues over the song's own seconds, kept per project.

    `run_id` and `fingerprint` say which analysis and corrections it was written for: when they change the
    script is marked stale, but it stays readable. `state` holds the runtime progress (seen, pinned, saved cues).
    """

    __tablename__ = "listening_scripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str | None] = mapped_column(String(36))
    revision: Mapped[int | None] = mapped_column(Integer)
    fingerprint: Mapped[str] = mapped_column(String(64))
    schema_version: Mapped[str] = mapped_column(String(8), default="1")
    title: Mapped[str] = mapped_column(String(200))
    focus: Mapped[str] = mapped_column(String(40))
    style: Mapped[str] = mapped_column(String(20))
    level: Mapped[str] = mapped_column(String(20), default="breve")
    density: Mapped[str] = mapped_column(String(20), default="equilibrada")
    generator: Mapped[str] = mapped_column(String(20), default="rules")  # rules | mentor | user
    author: Mapped[str] = mapped_column(String(20), default="user")
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    cues: Mapped[list] = mapped_column(JSON, default=list)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    state: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class ProjectIdentity(Base):
    """What the user (or the mentor, as a proposal) says about the work. Never an input of any analyzer.

    The observed technical facts (duration, hash, format) stay in `Project`. `provenance` records, per descriptive
    field, whether it was confirmed by the user, and `proposals` holds suggestions that are not applied yet.
    """

    __tablename__ = "project_identity"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    work_title: Mapped[str | None] = mapped_column(String(300))
    composer: Mapped[str | None] = mapped_column(String(300))
    album: Mapped[str | None] = mapped_column(String(300))
    year: Mapped[int | None] = mapped_column(Integer)
    version: Mapped[str | None] = mapped_column(String(300))
    authorship: Mapped[str] = mapped_column(String(10), default="unknown")  # own | external | unknown
    external_refs: Mapped[list] = mapped_column(JSON, default=list)  # [{label, url}]
    notes: Mapped[str | None] = mapped_column(Text)
    import_source: Mapped[str] = mapped_column(String(20), default="file")  # file | microphone | tab-capture | midi | synthmate
    capture_integrity: Mapped[dict] = mapped_column(JSON, default=dict)  # {status: unknown|complete|gaps, note}
    provenance: Mapped[dict] = mapped_column(JSON, default=dict)  # field -> {status, source, updatedAt}
    proposals: Mapped[list] = mapped_column(JSON, default=list)  # pending suggestions
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


# --- Research laboratory: a coordination layer over existing entities ------------------------------------------------


class ResearchSession(Base):
    """A line of inquiry about a work. It may exist before any audio does (`awaiting-recording`).

    It only coordinates: scripts, presentations, experiments and learning sessions are referenced by id in `links`.
    `context` holds external information (never evidence about the audio) with its provenance and limits.
    """

    __tablename__ = "research_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")  # awaiting-recording | active | finished
    learning_goal: Mapped[str] = mapped_column(Text, default="")
    expected: Mapped[dict] = mapped_column(JSON, default=dict)  # identity the mentor expects, applied as proposals
    context: Mapped[list] = mapped_column(JSON, default=list)
    questions: Mapped[list] = mapped_column(JSON, default=list)
    perspectives: Mapped[list] = mapped_column(JSON, default=list)
    plan: Mapped[list] = mapped_column(JSON, default=list)
    conclusions: Mapped[list] = mapped_column(JSON, default=list)
    observations: Mapped[list] = mapped_column(JSON, default=list)  # what the user said while listening
    checkpoints: Mapped[list] = mapped_column(JSON, default=list)  # what was learned so far, to resume later
    links: Mapped[dict] = mapped_column(JSON, default=dict)  # kind -> [ids]
    author: Mapped[str] = mapped_column(String(20), default="mentor")
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class Investigation(Base):
    """One question put to the recording: which analyzer, which parameters, why, and where the result is cached.

    `origin` keeps apart what was asked without expectations (independent, specific) from what used external
    context as a prior (context-assisted). The result itself stays in the analyzer cache, not here.
    """

    __tablename__ = "investigations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("research_sessions.id", ondelete="SET NULL"), index=True)
    hypothesis_id: Mapped[str | None] = mapped_column(String(36), index=True)
    analyzer: Mapped[str] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    origin: Mapped[str] = mapped_column(String(20))  # independent | specific | context-assisted | validated-correction
    purpose: Mapped[str] = mapped_column(Text, default="")
    context_refs: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(12), default="done")  # queued | running | done | failed | cancelled
    job_id: Mapped[str | None] = mapped_column(String(36))
    run_id: Mapped[str | None] = mapped_column(String(36))
    version: Mapped[str | None] = mapped_column(String(20))
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    supersedes: Mapped[str | None] = mapped_column(String(36))
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class Hypothesis(Base):
    """A provisional musical claim that evolves during a session. Never a numeric confidence."""

    __tablename__ = "hypotheses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("research_sessions.id", ondelete="SET NULL"), index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    claim: Mapped[str] = mapped_column(Text)
    start: Mapped[float | None] = mapped_column(Float)
    end: Mapped[float | None] = mapped_column(Float)
    entities: Mapped[dict] = mapped_column(JSON, default=dict)  # tracks, motifs, sections involved
    context_refs: Mapped[list] = mapped_column(JSON, default=list)
    supporting: Mapped[list] = mapped_column(JSON, default=list)  # [{kind, id, note}]
    contradicting: Mapped[list] = mapped_column(JSON, default=list)
    pending: Mapped[list] = mapped_column(JSON, default=list)
    alternatives: Mapped[list] = mapped_column(JSON, default=list)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    validations: Mapped[list] = mapped_column(JSON, default=list)  # auditory checks prepared for the user
    observations: Mapped[list] = mapped_column(JSON, default=list)  # what the user said
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    history: Mapped[list] = mapped_column(JSON, default=list)  # [{status, reason, by, at}]
    author: Mapped[str] = mapped_column(String(20), default="mentor")
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class StudioRecord(Base):
    """Immutable layer revisions and per-project Studio state."""
    __tablename__ = "studio_records"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(24), primary_key=True)
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    payload: Mapped[dict] = mapped_column(JSON)
