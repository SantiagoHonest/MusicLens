"""AnalysisPresentation: a declarative scene that turns an analysis into something to see, hear and try.

The structure is fixed and every reference is checked: visualizations, modes and parameters against the catalog;
tracks, voices, regions and evidence against the song. Text fields are data shown to the user, never markup.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..services.library import Song
from . import catalog
from .interactive import Interactive

Seconds = Annotated[float, Field(ge=0, le=36000)]
Key = Annotated[str, Field(max_length=80)]
VoiceId = Annotated[str, Field(max_length=90, pattern=r"^.+:v\d+$")]
Text = Annotated[str, Field(max_length=1500)]
Short = Annotated[str, Field(max_length=200)]
Gain = Annotated[float, Field(ge=0, le=1.5)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Region(Strict):
    start: Seconds
    end: Seconds

    @model_validator(mode="after")
    def ordered(self):
        if self.end <= self.start:
            raise ValueError("end must be greater than start")
        return self


class Pane(Strict):
    visualization: str = Field(max_length=40)
    mode: str | None = Field(None, max_length=40)
    params: dict = {}


class Selection(Strict):
    trackKeys: list[Key] = Field([], max_length=16)
    voiceIds: list[VoiceId] = Field([], max_length=12)
    motifId: str | None = Field(None, max_length=120)
    chordId: str | None = Field(None, max_length=40)


class Highlight(Strict):
    start: Seconds
    end: Seconds
    trackKeys: list[Key] = Field([], max_length=16)
    voiceIds: list[VoiceId] = Field([], max_length=12)
    label: Short | None = None
    tone: Literal["focus", "compare", "warning"] = "focus"


class Annotation(Strict):
    start: Seconds
    end: Seconds | None = None
    trackKey: Key | None = None
    text: Annotated[str, Field(min_length=1, max_length=500)]


class Filter(Strict):
    type: Literal["lowpass", "highpass", "bandpass"]
    frequency: Annotated[float, Field(ge=20, le=20000)]
    q: Annotated[float, Field(ge=0.1, le=20)] = 0.8


class Mix(Strict):
    source: Literal["original", "stems", "midi"] | None = None
    solo: list[Key] = Field([], max_length=16)
    mute: list[Key] = Field([], max_length=16)
    gains: dict[Key, Gain] = {}
    voices: list[VoiceId] = Field([], max_length=8)
    filter: Filter | None = None


class ListenStep(Strict):
    label: Short
    region: Region | None = None
    source: Literal["original", "stems", "midi"] | None = None
    solo: list[Key] = Field([], max_length=16)
    mute: list[Key] = Field([], max_length=16)
    voices: list[VoiceId] = Field([], max_length=8)
    filter: Filter | None = None
    repeat: int = Field(1, ge=1, le=4)
    rate: Literal[0.5, 0.6, 0.75, 0.9, 1.0] = 1.0


class ExperimentRef(Strict):
    type: str = Field(max_length=40)
    params: dict = {}
    title: Short | None = None


class Explanation(Strict):
    text: Text
    kind: Literal["fact", "hypothesis", "interpretation"] = "fact"
    evidenceIds: list[str] = Field([], max_length=20)


class Action(Strict):
    label: Short
    action: Literal["play_sequence", "open_workspace", "open_visualization", "start_experiment", "focus_region",
                    "next_step", "save_finding", "restore"]
    args: dict = {}


ElementId = Annotated[str, Field(pattern=r"^el-\d{1,3}$")]
RegionId = Annotated[str, Field(pattern=r"^region-\d{1,3}$")]


class SceneView(Strict):
    """Show the scene on the semantic views (map, Voces, Lenguaje) instead of a lab workspace."""
    intent: Literal["composition", "voices", "language"] = "composition"
    depth: int = Field(1, ge=1, le=5)
    elementIds: list[ElementId] = Field([], max_length=8)
    regionId: RegionId | None = None
    compare: tuple[RegionId, RegionId] | None = None
    ideaId: str | None = Field(None, pattern=r"^idea-\d{1,3}$")
    layers: list[Literal["structure", "ideas", "energy", "density", "register", "events", "harmony"]] = Field(
        [], max_length=7)


class AnalysisPresentation(Strict):
    version: Literal["1"] = "1"
    id: str | None = Field(None, max_length=36)
    projectId: str = Field(pattern=r"^[0-9a-f-]{36}$")
    title: Short
    objective: Text = ""
    evidenceIds: list[str] = Field([], max_length=50)
    region: Region | None = None
    workspace: str | None = Field(None, max_length=40)
    split: Literal["single", "horizontal", "vertical"] | None = None
    panes: list[Pane] = Field([], max_length=2)
    selection: Selection = Selection()
    highlights: list[Highlight] = Field([], max_length=20)
    dimOthers: bool = False
    annotations: list[Annotation] = Field([], max_length=20)
    mix: Mix | None = None
    loop: bool = False
    sequence: list[ListenStep] = Field([], max_length=12)
    experiment: ExperimentRef | None = None
    questions: list[Annotated[str, Field(max_length=300)]] = Field([], max_length=6)
    explanations: list[Explanation] = Field([], max_length=8)
    actions: list[Action] = Field([], max_length=8)
    inspector: Literal["element", "relationships", "evidence", "explanations", "learning"] | None = "explanations"
    view: SceneView | None = None
    interactive: Interactive | None = None


def song_context(song: Song) -> dict:
    tracks = song.tracks()
    return {
        "trackKeys": {t["key"] for t in tracks},
        "voiceTracks": {t["key"] for t in tracks},
        "duration": song.project.duration or 0,
    }


def _evidence_ids(song: Song) -> set[str]:
    ids = {c["id"] for c in song.chords()} | {e["id"] for e in song.events()}
    ids |= {s["id"] for s in song.sections()} | {m["id"] for m in song.motifs()}
    return ids


def validate(song: Song, presentation: AnalysisPresentation) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Errors block the presentation; warnings are shown with it."""
    errors, warnings = [], []
    context = song_context(song)
    duration = context["duration"]
    keys = context["trackKeys"]
    if presentation.interactive:
        for block in presentation.interactive.blocks:
            if block.trackKey and block.trackKey not in keys:
                errors.append("Pista desconocida en Studio")
            elif block.trackKey and block.type in ("AudioPlayer", "MidiPlayer"):
                track = song.track(block.trackKey)
                if block.type == "MidiPlayer" and not track["activeSource"]:
                    errors.append("La pista carece de reconstrucción MIDI")
                elif not track["activeSource"] and not track["hasAudio"]:
                    errors.append("La pista carece de una fuente reproducible")
    if presentation.projectId != song.project.id:
        errors.append("projectId no corresponde a la canción.")
    if presentation.workspace and presentation.workspace not in catalog.WORKSPACES:
        errors.append(f"Workspace desconocido: {presentation.workspace}.")
    for index, pane in enumerate(presentation.panes):
        spec = catalog.VISUALIZATIONS.get(pane.visualization)
        if spec is None:
            errors.append(f"panes[{index}]: visualización desconocida «{pane.visualization}».")
            continue
        if pane.mode and pane.mode not in spec["modes"]:
            errors.append(f"panes[{index}]: modo «{pane.mode}» no admitido ({', '.join(spec['modes'])}).")
        try:
            pane.params = catalog.validate_params(spec["params"], pane.params, context)
        except catalog.ParamError as error:
            errors.append(f"panes[{index}]: {error}")
    for name, items in (("selection.trackKeys", presentation.selection.trackKeys),
                        *[(f"highlights[{i}]", h.trackKeys) for i, h in enumerate(presentation.highlights)],
                        *([("mix.solo", presentation.mix.solo), ("mix.mute", presentation.mix.mute),
                           ("mix.gains", list(presentation.mix.gains))] if presentation.mix else []),
                        *[(f"sequence[{i}]", [*s.solo, *s.mute]) for i, s in enumerate(presentation.sequence)]):
        unknown = [k for k in items if k not in keys]
        if unknown:
            errors.append(f"{name}: pistas inexistentes {unknown[:5]}")
    voices = [*presentation.selection.voiceIds, *(presentation.mix.voices if presentation.mix else []),
              *[v for h in presentation.highlights for v in h.voiceIds],
              *[v for s in presentation.sequence for v in s.voices]]
    bad_voices = [v for v in voices if v.split(":v")[0] not in keys]
    if bad_voices:
        errors.append(f"Voces de pistas inexistentes: {bad_voices[:5]}")
    regions = [presentation.region, *presentation.highlights, *[s.region for s in presentation.sequence]]
    if any(r is not None and r.end > duration + 1 for r in regions):
        errors.append(f"Hay regiones fuera de la canción (dura {duration:.1f} s).")
    if presentation.loop and presentation.region is None:
        errors.append("loop=true necesita una región.")
    if presentation.experiment:
        spec = catalog.EXPERIMENT_TYPES.get(presentation.experiment.type)
        if spec is None:
            errors.append(f"Tipo de experimento desconocido: {presentation.experiment.type}.")
        else:
            try:
                presentation.experiment.params = catalog.validate_params(
                    spec["params"], presentation.experiment.params, context
                )
            except catalog.ParamError as error:
                errors.append(f"experiment: {error}")
    if presentation.view:
        errors += _view_errors(song, presentation.view)
        if presentation.workspace:
            warnings.append("Con view, la escena se muestra en las vistas semánticas: workspace se ignora.")
    known = _evidence_ids(song)
    cited = [*presentation.evidenceIds, *[e for x in presentation.explanations for e in x.evidenceIds]]
    missing = [e for e in cited if e not in known and ":" not in e]
    if missing:
        warnings.append(f"Evidencias que no existen en el análisis activo: {missing[:5]}")
    if presentation.explanations and not cited:
        warnings.append("Las explicaciones no citan evidencias.")
    if presentation.sequence:
        warnings.append("La secuencia de escucha queda preparada: suena solo cuando el usuario la inicia "
                        "o permitió la reproducción del mentor.")
    return errors, warnings


def _view_errors(song: Song, view: SceneView) -> list[str]:
    """Element, region and idea ids must exist in the current composition reading."""
    from . import analyzers

    try:
        reading = analyzers.run_cached(song, "composition", {})["data"]
    except analyzers.AnalyzerError as error:
        return [f"view: {error}"]
    elements = {e["id"] for e in reading["elements"]}
    regions = {r["id"] for r in reading["regions"]}
    ideas = {i["id"] for i in reading["ideas"]}
    errors = [f"view.elementIds: «{e}» no existe (usa get_composition_map)." for e in view.elementIds if e not in elements]
    wanted_regions = [view.regionId, *(view.compare or ())]
    errors += [f"view: región «{r}» no existe." for r in wanted_regions if r and r not in regions]
    if view.ideaId and view.ideaId not in ideas:
        errors.append(f"view.ideaId: «{view.ideaId}» no existe.")
    return errors


def schema() -> dict:
    return AnalysisPresentation.model_json_schema()
