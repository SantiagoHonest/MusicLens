"""API contracts. The TypeScript types of the web app are generated from these models."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from musiclens_engine.harmony import parse_chord
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Seconds = Annotated[float, Field(ge=0, le=36000)]
Pitch = Annotated[int, Field(ge=0, le=127)]
TrackKey = Annotated[str, Field(max_length=80)]
Profile = Literal["light", "standard", "deep"]
Stage = Literal["features", "beats", "separation", "transcription", "harmony", "structure", "motifs"]
Role = Literal["base", "colchon", "pulso", "melodia", "destellos", "tension", "teclas", "ritmo"]
FunctionId = Literal[
    "foundation", "bass", "pad", "pulse", "ostinato", "lead", "countermelody", "counterpoint", "sparkle", "texture",
    "percussion", "tension", "transition", "accent", "structural_silence",
]
Family = Literal["bass", "harmony", "pulse", "melody", "counterpoint", "percussion", "texture", "voice", "unclassified"]
Confidence = Literal["alta", "media", "baja"]
HexColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class Out(BaseModel):
    """Response model. Unknown fields are kept so new analysis data is never dropped silently."""

    model_config = ConfigDict(extra="allow")


# --- Responses --------------------------------------------------------------------------


class StageOut(Out):
    status: str
    progress: float
    message: str | None
    seconds: float


class JobOut(Out):
    id: str
    kind: Literal["analysis", "download"]
    projectId: str | None
    runId: str | None
    status: Literal["queued", "running", "partial", "succeeded", "failed", "cancelled", "interrupted"]
    stage: str | None
    progress: float
    message: str | None
    peakRssMb: int | None
    model: str | None
    createdAt: str
    startedAt: str | None
    finishedAt: str | None
    stages: dict[str, StageOut] = {}


class FormPartOut(Out):
    label: str
    start: float
    end: float


class NativeProjectOut(Out):
    source: str
    nativeId: str
    latestRevision: int
    analysedRevision: int | None
    updatedAt: str


class ProjectOut(Out):
    id: str
    title: str
    artist: str | None
    tags: list[str]
    sourceType: Literal["audio", "recording", "midi", "synthmate"]
    originalName: str
    duration: float | None
    createdAt: str
    openedAt: str | None
    analysisStatus: str
    activeRunId: str | None
    profile: str | None
    stages: dict[str, StageOut]
    latestJob: JobOut | None
    form: list[FormPartOut]
    native: NativeProjectOut | None = None
    displayTitle: str
    workTitle: str | None = None
    pendingProposals: int = 0


class RoleOut(Out):
    role: Role
    score: float | None
    reasons: list[str]


class FunctionOut(Out):
    function: FunctionId
    label: str
    family: Family
    confidence: Confidence
    basis: Literal["rules", "user", "native"]
    reasons: list[str]


class RegionOut(Out):
    start: float
    end: float


class ActivityOut(Out):
    presence: Literal["present", "residual", "silent"] | None = None
    regions: list[RegionOut] = []
    levelVsMixDb: float | None = None


class TrackOut(Out):
    id: str
    key: str
    position: int
    kind: Literal["audio", "midi", "hybrid"]
    label: str
    source: str
    instrument: str | None
    hasAudio: bool
    isDrum: bool
    warnings: list[str]
    roles: list[RoleOut]
    functions: list[FunctionOut] = []
    detectedFunctions: list[FunctionOut] = Field([], description="The estimate, kept when the user replaced it")
    family: Family = "unclassified"
    color: HexColor | None = None
    activity: ActivityOut
    noteSources: dict[str, int]
    activeSource: str | None
    corrected: bool


class NoteOut(Out):
    id: str
    start: float
    end: float
    pitch: int
    velocity: int | None
    confidence: float | None
    source: str
    corrected: bool = False


class BeatOut(Out):
    id: str
    time: float
    index: int
    downbeat: bool
    confidence: float | None


class MeterRegionOut(Out):
    start: float
    numerator: int
    denominator: int | None
    bars: int
    source: str
    agreement: float


class PulseOut(Out):
    clear: bool
    reason: str | None


class TempoPointOut(Out):
    time: float
    bpm: float


class TempoOut(Out):
    median: float
    min: float
    max: float
    stable: bool
    curve: list[TempoPointOut]


class BeatMapOut(Out):
    beats: list[BeatOut]
    meterRegions: list[MeterRegionOut]
    pulse: PulseOut | None
    tempo: TempoOut | None
    source: str | None


class AlternativeOut(Out):
    label: str
    score: float


class VoiceMoveOut(BaseModel):
    from_: int = Field(alias="from")
    to: int


class MotionOut(Out):
    common: list[int]
    moves: list[VoiceMoveOut]
    totalSemitones: int


class ChordEvidenceOut(Out):
    pitches: list[int] = []
    chroma: list[float] = []
    source: str | None = None


class ChordOut(Out):
    id: str
    start: float
    end: float
    label: str
    score: float | None
    bass: str | None
    inversion: int | None
    numeral: str | None = None
    alternatives: list[AlternativeOut]
    evidence: ChordEvidenceOut
    motionFromPrevious: MotionOut | None = None
    corrected: bool = False
    detectedLabel: str | None = None


class KeyCandidateOut(Out):
    label: str
    score: float


class KeyOut(Out):
    label: str | None
    ambiguous: bool
    candidates: list[KeyCandidateOut]


class LocalKeyOut(KeyOut):
    start: float
    end: float


class HarmonyOut(Out):
    chords: list[ChordOut]
    key: KeyOut | None
    localKeys: list[LocalKeyOut]


class SectionOut(Out):
    id: str
    start: float
    end: float
    label: str
    interpretation: str | None
    corrected: bool = False


class EventOut(Out):
    id: str
    time: float
    end: float | None
    type: Literal["entry", "exit", "section", "spectral"]
    description: str
    track_keys: list[str]
    evidence: dict[str, Any]


class OccurrenceOut(Out):
    start: float
    end: float
    transposition: int
    similarity: float
    differences: dict[str, Any]


class MotifOut(Out):
    id: str
    trackKey: str
    intervals: list[int]
    rhythm: list[float]
    pitches: list[int]
    occurrences: list[OccurrenceOut]


class SeriesOut(Out):
    name: str
    label: str
    unit: str
    values: list[float | None]


class FeaturesOut(Out):
    hopSec: float | None
    start: float
    series: list[SeriesOut]


class CompareItemOut(Out):
    kind: Literal["track", "chord", "motif", "measure"]
    ref: str
    label: str
    detail: str


class LayerFactsOut(Out):
    label: str
    activeShare: float
    notesPerSecond: float | None
    medianPitch: float | None


class RegionFactsOut(Out):
    start: float
    end: float
    progression: list[str]
    layers: dict[str, LayerFactsOut]
    measures: dict[str, float]
    motifs: list[str]


class CompareOut(Out):
    a: RegionFactsOut
    b: RegionFactsOut
    common: list[CompareItemOut]
    added: list[CompareItemOut]
    removed: list[CompareItemOut]
    modified: list[CompareItemOut]


class GridOut(Out):
    beatsPerBar: int
    subdivisions: int
    bars: int
    strength: list[float]
    syncopation: dict[str, Any]
    offbeatShare: float


class RhythmLayerOut(Out):
    trackKey: str
    label: str
    method: str
    onsets: int
    onsetsPerSecond: float
    grid: GridOut | None


class RhythmOut(Out):
    layers: list[RhythmLayerOut]
    pulse: PulseOut | None
    tempo: TempoOut | None


class AnnotationOut(Out):
    id: str
    projectId: str
    start: float
    end: float | None
    trackKey: str | None
    body: str
    author: Literal["user", "mentor"]
    createdAt: str


class ExerciseOut(Out):
    id: str
    projectId: str | None
    title: str
    objective: str
    spec: dict[str, Any]
    done: bool
    createdAt: str


class ModelOut(Out):
    id: str
    name: str
    version: str
    purpose: str
    available: bool
    environmentReady: bool
    weightsReady: bool
    reason: str | None
    downloadBytes: int
    codeLicense: str
    weightsLicense: str
    limitations: list[str]


class CapabilitiesOut(Out):
    platform: str
    appleSilicon: bool
    memoryGb: float
    freeDiskMb: int
    ffmpeg: bool
    workerRunning: bool
    models: list[ModelOut]
    dataDir: str
    limits: dict[str, int]


# --- Requests ---------------------------------------------------------------------------


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectPatch(In):
    title: str | None = Field(None, min_length=1, max_length=300)
    artist: str | None = Field(None, max_length=300)
    tags: list[Annotated[str, Field(min_length=1, max_length=40)]] | None = Field(None, max_length=20)


Authorship = Literal["own", "external", "unknown"]


class ReferenceIn(In):
    label: str = Field("", max_length=100)
    url: str = Field(max_length=500)


class IdentityPatch(In):
    """Descriptive data of the work, all optional. Only the fields sent change; null or empty clears one."""

    workTitle: str | None = Field(None, max_length=300)
    artist: str | None = Field(None, max_length=300)
    composer: str | None = Field(None, max_length=300)
    album: str | None = Field(None, max_length=300)
    year: int | None = Field(None, ge=1000, le=2100)
    version: str | None = Field(None, max_length=300)
    authorship: Authorship | None = None
    references: list[ReferenceIn] | None = Field(None, max_length=10)
    notes: str | None = Field(None, max_length=4000)


class IdentityProposalOut(Out):
    id: str
    field: str
    value: Any
    source: str
    reason: str
    createdAt: str


class IdentityProvenanceOut(Out):
    status: Literal["confirmed"]
    source: str
    updatedAt: str


class ObservedOut(Out):
    durationSeconds: float | None
    sourceType: Literal["audio", "recording", "midi", "synthmate"]
    importSource: str
    captureIntegrity: dict[str, Any]
    originalName: str
    audioSha256: str


class IdentityOut(Out):
    projectName: str
    displayTitle: str
    workTitle: str | None
    artist: str | None
    composer: str | None
    album: str | None
    year: int | None
    version: str | None
    authorship: Authorship
    references: list[dict[str, str]]
    notes: str | None
    tags: list[str]
    provenance: dict[str, IdentityProvenanceOut]
    proposals: list[IdentityProposalOut]
    observed: ObservedOut


class AnalysisRequest(In):
    profile: Profile = "standard"
    stages: list[Stage] = Field(default=[], description="Stages to recompute even if their result is cached")


class RegionIn(In):
    start: Seconds
    end: Seconds

    @model_validator(mode="after")
    def check(self):
        if self.end <= self.start:
            raise ValueError("El final debe ser posterior al inicio.")
        return self


class CompareRequest(In):
    projectId: str
    a: RegionIn
    b: RegionIn


class NoteMatch(In):
    pitch: Pitch
    start: Seconds


class NoteIn(In):
    start: Seconds
    end: Seconds
    pitch: Pitch
    velocity: int = Field(80, ge=1, le=127)


class NoteChanges(In):
    start: Seconds | None = None
    end: Seconds | None = None
    pitch: Pitch | None = None


class NoteAdd(In):
    trackKey: TrackKey
    note: NoteIn


class NoteUpdate(In):
    trackKey: TrackKey
    match: NoteMatch
    changes: NoteChanges


class NoteDelete(In):
    trackKey: TrackKey
    match: NoteMatch


class ChordSet(RegionIn):
    label: str = Field(max_length=12)

    @field_validator("label")
    @classmethod
    def known_chord(cls, value: str) -> str:
        if value != "N" and not parse_chord(value):
            raise ValueError("Acorde no reconocido. Ejemplos: C, F#m, Bbmaj7, Am7/G, N (sin acorde).")
        return value


class SectionRename(In):
    time: Seconds
    label: str = Field(min_length=1, max_length=30)


class SectionPoint(In):
    time: Seconds


class TrackUpdate(In):
    trackKey: TrackKey
    label: str | None = Field(None, min_length=1, max_length=100)
    roles: list[Role] | None = Field(None, max_length=8)
    functions: list[FunctionId] | None = Field(None, max_length=4)
    resetFunctions: bool = Field(False, description="Return to the estimated (or SynthMate-configured) functions")
    color: HexColor | Literal["auto"] | None = Field(None, description="Colour override; «auto» restores the family")
    activeSource: str | None = Field(None, max_length=40)


class BeatDownbeat(In):
    time: Seconds
    numerator: int = Field(ge=2, le=15)


class BeatScale(In):
    factor: Literal["halve", "double"]


class BeatGrid(RegionIn):
    bpm: float = Field(ge=20, le=300)
    numerator: int = Field(ge=2, le=15)


class ElementRef(In):
    """Which element a correction speaks about: its anchor representation and the keys it held at that moment."""
    anchor: TrackKey
    keys: list[TrackKey] = Field([], max_length=16)


class ElementGroup(In):
    keys: list[TrackKey] = Field(min_length=2, max_length=16)


class ElementSplit(In):
    key: TrackKey


class ElementRename(In):
    ref: ElementRef
    name: str = Field(min_length=1, max_length=80)


class ElementFunction(In):
    ref: ElementRef
    functions: list[FunctionId] = Field(max_length=4)


class ElementVisibility(In):
    ref: ElementRef
    visibility: Literal["main", "secondary", "hidden"]


class ElementConfirm(In):
    ref: ElementRef
    identity: Literal["confirmed", "uncertain", "rejected"]
    instrument: str | None = Field(None, max_length=60)


CORRECTION_MODELS: dict[str, type[BaseModel]] = {
    "note.add": NoteAdd,
    "note.update": NoteUpdate,
    "note.delete": NoteDelete,
    "chord.set": ChordSet,
    "section.rename": SectionRename,
    "section.split": SectionPoint,
    "section.merge": SectionPoint,
    "track.update": TrackUpdate,
    "beat.downbeat": BeatDownbeat,
    "beat.scale": BeatScale,
    "beat.grid": BeatGrid,
    "element.group": ElementGroup,
    "element.split": ElementSplit,
    "element.rename": ElementRename,
    "element.function": ElementFunction,
    "element.visibility": ElementVisibility,
    "element.confirm": ElementConfirm,
}


class CorrectionRequest(In):
    kind: str
    payload: dict[str, Any]


class CorrectionState(BaseModel):
    active: int
    canUndo: bool
    canRedo: bool


class AnnotationRequest(In):
    projectId: str
    start: Seconds
    end: Seconds | None = None
    trackKey: TrackKey | None = None
    body: str = Field(min_length=1, max_length=4000)


class AnnotationPatch(In):
    body: str = Field(min_length=1, max_length=4000)


class ExerciseRequest(In):
    projectId: str
    technique: Literal["layering", "motif", "pulse", "voice_leading"]
    start: Seconds | None = None
    end: Seconds | None = None


class ExercisePatch(In):
    done: bool


class SessionRequest(In):
    projectId: str
    title: str = Field("Conversación", max_length=200)


class Selection(In):
    start: Seconds | None = None
    end: Seconds | None = None
    trackKeys: list[TrackKey] = Field(default=[], max_length=40)
    voiceIds: list[str] = Field(default=[], max_length=40)
    motifId: str | None = Field(None, max_length=120)
    chordId: str | None = Field(None, max_length=40)


class MessageRequest(In):
    content: str = Field(min_length=1, max_length=4000)
    model: str = Field(min_length=1, max_length=100)
    selection: Selection | None = None


class ExportRequest(In):
    projectId: str
    format: Literal["midi", "json", "markdown", "zip"]
    includeAudio: bool = False
    trackKeys: list[TrackKey] | None = Field(None, max_length=40)


class UiState(In):
    projectId: str | None = None
    selection: Selection | None = None
    position: float = 0
    view: str | None = Field(None, max_length=40)
    # Studio state published by the window: workspace, panes, playback, scene, experiment and learning step.
    workspace: dict[str, Any] | None = None
    playback: dict[str, Any] | None = None
    focus: dict[str, Any] | None = None
    scene: dict[str, Any] | None = None
    experiment: dict[str, Any] | None = None
    learning: dict[str, Any] | None = None
    audio: dict[str, Any] | None = None
    # Listening Companion: script, mode (flow/focus), active cue and phase.
    listeningSession: dict[str, Any] | None = None
    # Research laboratory: the session the user has open in the research tab.
    research: dict[str, Any] | None = None


class UiAck(In):
    ok: bool
    reason: str | None = Field(None, max_length=300)
    status: Literal["applied", "failed", "expired", "cancelled", "prepared"] | None = None
    applied: dict[str, Any] | None = None


class ToolRequest(In):
    arguments: dict[str, Any] = {}


class DownloadRequest(In):
    consent: Literal[True] = Field(description="Explicit consent to download the weights from the internet")


class PreferencesPatch(In):
    mentorEnabled: bool | None = None
    mentorModel: str | None = Field(None, max_length=100)
    mcpEnabled: bool | None = None
    defaultProfile: Profile | None = None
    connectMentorPlayback: bool | None = None
