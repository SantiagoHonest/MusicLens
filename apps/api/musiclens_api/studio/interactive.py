"""Finite declarative vocabulary. No markup, expressions, remote assets or callbacks."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..services.layers import Key, Strict

Component = Literal[
    "CompositionTimeline",
    "LayerBlocks",
    "VoiceRelationshipMap",
    "RegisterMap",
    "PianoRoll",
    "PianoKeyboard",
    "ChordDiagram",
    "ScaleMap",
    "HarmonicTimeline",
    "MotifContour",
    "MotifComparison",
    "RhythmGrid",
    "EnergyCurve",
    "TensionCurve",
    "FrequencySpectrum",
    "Waveform",
    "Envelope",
    "ParameterCurve",
    "XYPlot",
    "BarChart",
    "LineChart",
    "Heatmap",
    "AnnotationLayer",
    "AudioPlayer",
    "MidiPlayer",
    "ABComparison",
    "LoopControl",
    "ParameterSlider",
    "Toggle",
    "ChoiceSelector",
    "TextExplanation",
    "ExerciseCard",
]
Variable = Literal[
    "bass", "transpose", "tempo", "delay", "filter", "gain", "inversion", "voice", "stretch", "step", "loop"
]
LIMITS = dict(
    bass=(0, 127),
    transpose=(-36, 36),
    tempo=(30, 300),
    delay=(0, 2),
    filter=(50, 18000),
    gain=(0, 1),
    inversion=(0, 8),
    voice=(-1, 15),
    stretch=(0.25, 4),
    step=(0, 31),
    loop=(0, 1),
)
Pitch = Annotated[int, Field(ge=0, le=127)]


class Tone(Strict):
    beat: float = Field(ge=0, le=128)
    duration: float = Field(gt=0, le=64)
    pitches: list[Pitch] = Field(min_length=1, max_length=12)
    velocity: int = Field(80, ge=1, le=127)
    voice: int = Field(0, ge=0, le=15)
    instrument: Literal["teclas", "base", "colchon", "melodia", "pulso", "destellos", "ritmo", "tension"] = "teclas"
    articulation: Literal["normal", "staccato", "legato"] = "normal"


class Automation(Strict):
    beat: float = Field(ge=0, le=128)
    gain: float = Field(ge=0, le=1)


class Example(Strict):
    notes: list[Tone] = Field(min_length=1, max_length=256)
    tempo: float = Field(100, ge=30, le=300)
    repeats: int = Field(1, ge=1, le=8)
    automation: list[Automation] = Field([], max_length=32)

    @model_validator(mode="after")
    def budget(self):
        if sum(len(n.pitches) for n in self.notes) * self.repeats > 512:
            raise ValueError("Máximo 512 notas")
        return self


class Graphic(Strict):
    kind: Literal["line", "point", "rect", "curve", "arrow", "label", "band", "relation"]
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    x2: float = Field(0, ge=0, le=100)
    y2: float = Field(0, ge=0, le=100)
    label: Key | None = None


Coordinate = Annotated[float, Field(ge=0, le=100)]
SERIES = {
    "EnergyCurve",
    "TensionCurve",
    "FrequencySpectrum",
    "Waveform",
    "Envelope",
    "ParameterCurve",
    "BarChart",
    "LineChart",
    "Heatmap",
}


class Block(Strict):
    points: list[tuple[Coordinate, Coordinate]] = Field([], max_length=512)
    type: Component
    title: Key | None = None
    text: str = Field("", max_length=1500)
    bind: Variable | None = None
    choices: list[Key] = Field([], max_length=32)
    values: list[float] = Field([], max_length=1024)
    graphics: list[Graphic] = Field([], max_length=100)
    trackKey: Key | None = None
    step: int | None = Field(None, ge=0, le=31)
    span: Literal[1, 2] = 1
    audition: bool = False


class Interactive(Strict):
    schemaVersion: Literal[1] = 1
    layout: Literal["rows", "columns", "main", "tabs", "comparison", "sequence"] = "columns"
    variables: dict[Variable, float] = {}
    example: Example | None = None
    blocks: list[Block] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def bounds(self):
        for k, v in self.variables.items():
            lo, hi = LIMITS[k]
            if not lo <= v <= hi:
                raise ValueError(f"{k} fuera de rango")
        for b in self.blocks:
            if b.type in SERIES and not b.values:
                raise ValueError("Este gráfico requiere values")
            if b.type == "XYPlot" and not b.points:
                raise ValueError("XYPlot requiere points")
            if b.type == "ABComparison" and not self.example:
                raise ValueError("ABComparison necesita un ejemplo")
            if b.type == "PianoKeyboard" and b.bind not in (None, "bass"):
                raise ValueError("El teclado controla el bajo")
            if b.type in ("ParameterSlider", "Toggle", "ChoiceSelector") and not b.bind:
                raise ValueError("Falta bind")
            if b.type == "ChoiceSelector" and not b.choices:
                raise ValueError("Faltan opciones")
        if len(self.model_dump_json()) > 150000:
            raise ValueError("Escena demasiado grande")
        return self
