"""Plain data types shared by the engine, the API and the evaluation tools. All times are seconds."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Note:
    start: float
    end: float
    pitch: int
    velocity: int | None = None
    # None when the model does not report a confidence; never invented.
    confidence: float | None = None

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class Beat:
    time: float
    index: int
    downbeat: bool = False
    confidence: float | None = None


@dataclass
class Chord:
    start: float
    end: float
    label: str
    score: float = 0.0
    bass: str | None = None
    inversion: int | None = None
    alternatives: list[dict] = field(default_factory=list)
    # Pitch classes that actually sounded and support the label.
    evidence: dict = field(default_factory=dict)


@dataclass
class Section:
    start: float
    end: float
    label: str
    interpretation: str | None = None
    similar_to: list[dict] = field(default_factory=list)


@dataclass
class Event:
    time: float
    type: str
    description: str
    end: float | None = None
    track_keys: list[str] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)


@dataclass
class TrackResult:
    """One analysable layer. `key` is stable between runs so user corrections survive re-analysis."""

    key: str
    kind: str  # audio | midi | hybrid
    label: str
    source: str  # demucs | basic-pitch | yourmt3 | midi-file | reference | original
    instrument: str | None = None
    audio_path: str | None = None
    notes: list[Note] = field(default_factory=list)
    alternatives: dict[str, list[Note]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    is_drum: bool = False


def to_dict(value) -> dict:
    return asdict(value)


def notes_from_dicts(items: list[dict]) -> list[Note]:
    return [Note(**item) for item in items]
