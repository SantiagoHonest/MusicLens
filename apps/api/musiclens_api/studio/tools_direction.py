"""MCP tools that direct the open interface: visual direction, sound, experiments, learning and presentations
(families 10.3–10.6 and section 11).

Every interface tool returns the window's confirmation. Nothing is reported as shown or played unless the window
confirmed it; sound commands only play if the user allowed mentor playback, otherwise they are prepared and the
result says `played: false`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from ..services.library import Song
from ..tools import Empty, ProjectInput, RangeInput, Seconds, Tool, ToolContext, ToolError, check_range
from . import catalog, store
from .presentation import AnalysisPresentation, Highlight, ListenStep

Keys = list[str]


def _song(ctx: ToolContext, project_id: str) -> Song:
    return Song(ctx.session, project_id)


def _known_tracks(song: Song, keys: list[str]) -> list[str]:
    for key in keys:
        song.track(key)
    return keys


def _voices(song: Song, voice_ids: list[str]) -> list[str]:
    for voice in voice_ids:
        song.track(voice.split(":v")[0])
    return voice_ids


def _send(ctx: ToolContext, project_id: str, action: str, payload: dict) -> dict:
    return ctx.send_ui(project_id, action, payload)


# --- Inputs -------------------------------------------------------------------------------------


class WorkspaceInput(ProjectInput):
    workspace: str = Field(max_length=40, description="Workspace id from the catalog (overview, layers, deep…)")


class VisualizationInput(ProjectInput):
    visualization: str = Field(max_length=40)
    slot: Literal["main", "secondary"] = "main"
    mode: str | None = Field(None, max_length=40)
    params: dict = {}


class LayoutInput(ProjectInput):
    split: Literal["single", "horizontal", "vertical"]
    panes: list[str] = Field(min_length=1, max_length=2, description="Visualization ids")


class FocusInput(RangeInput):
    loop: bool = False


class TracksInput(ProjectInput):
    trackKeys: Keys = Field(max_length=16)


class VoicesInput(ProjectInput):
    voiceIds: Keys = Field(max_length=12)


class MotifSelect(ProjectInput):
    motifId: str = Field(max_length=120)


class HighlightInput(ProjectInput):
    highlights: list[Highlight] = Field(min_length=1, max_length=20)
    dimOthers: bool = False


class AnnotateInput(RangeInput):
    text: str = Field(min_length=1, max_length=500)
    trackKey: str | None = Field(None, max_length=80)


class ModeInput(ProjectInput):
    visualization: str = Field(max_length=40)
    mode: str = Field(max_length=40)


class ParamsInput(ProjectInput):
    visualization: str = Field(max_length=40)
    params: dict


class ComparisonInput(ProjectInput):
    a: tuple[Seconds, Seconds]
    b: tuple[Seconds, Seconds]
    visualization: Literal["evolution", "harmony", "rhythm", "sound-lab", "voice-flow"] = "evolution"


class AnatomyInput(ProjectInput):
    nodeIds: Keys = Field([], max_length=40, description="Node ids from the anatomy analyzer; empty = all")
    depth: int | None = Field(None, ge=1, le=4)


class RevealInput(ProjectInput):
    kind: Literal["tracks", "voices", "motif", "chord", "section", "finding"]
    ids: Keys = Field(min_length=1, max_length=20)


class PlayRegionInput(RangeInput):
    source: Literal["original", "stems", "midi"] | None = None
    loop: bool = False


class GainInput(ProjectInput):
    trackKey: str = Field(max_length=80)
    gain: float = Field(ge=0, le=1.5)


class SpeedInput(ProjectInput):
    rate: Literal[0.5, 0.6, 0.75, 0.9, 1.0]


class SourceInput(ProjectInput):
    source: Literal["original", "stems", "midi"]


class NoteIn(BaseModel):
    pitch: int = Field(ge=21, le=108)
    start: float = Field(0, ge=0, le=30, description="Seconds from now")
    duration: float = Field(0.5, gt=0, le=8)
    velocity: int = Field(80, ge=1, le=127)


class NotesInput(ProjectInput):
    notes: list[NoteIn] = Field(min_length=1, max_length=64)


class ChordInput(ProjectInput):
    chordId: str | None = Field(None, max_length=40)
    pitches: list[int] = Field([], max_length=8)
    duration: float = Field(1.5, gt=0, le=8)

    @model_validator(mode="after")
    def one_source(self):
        if not self.chordId and not self.pitches:
            raise ValueError("chordId or pitches is required")
        if any(not 21 <= p <= 108 for p in self.pitches):
            raise ValueError("pitches must be MIDI 21–108")
        return self


class MotifPlayInput(ProjectInput):
    motifId: str = Field(max_length=120)
    occurrences: list[int] = Field([], max_length=12, description="Occurrence indexes; empty = all in order")


class VoicePlayInput(RangeInput):
    voiceIds: Keys = Field(min_length=1, max_length=4)


class BandInput(RangeInput):
    low: float = Field(ge=20, le=20000)
    high: float = Field(ge=20, le=20000)
    trackKey: str | None = Field(None, max_length=80)

    @model_validator(mode="after")
    def ordered_band(self):
        if self.high <= self.low:
            raise ValueError("high must be greater than low")
        return self


class ComparisonPlayInput(ProjectInput):
    a: tuple[Seconds, Seconds]
    b: tuple[Seconds, Seconds]
    source: Literal["original", "stems", "midi"] = "original"
    repeat: int = Field(1, ge=1, le=4)


class SequenceInput(ProjectInput):
    steps: list[ListenStep] = Field(min_length=1, max_length=12)
    autoplay: bool = Field(False, description="Ask to play now; it only plays if the user allowed mentor playback")


class CancelInput(ProjectInput):
    target: Literal["sequence", "all"] = "sequence"


class CommandInput(BaseModel):
    commandId: str = Field(pattern=r"^[0-9a-f-]{36}$")


class ExperimentCreate(ProjectInput):
    type: str = Field(max_length=40)
    params: dict = {}
    title: str | None = Field(None, max_length=200)


class ExperimentRef(ProjectInput):
    experimentId: str = Field(pattern=r"^[0-9a-f-]{36}$")


class ExperimentConfigure(ExperimentRef):
    params: dict


class ExperimentSave(ExperimentRef):
    title: str | None = Field(None, max_length=200)
    confirm: bool = Field(False, description="True only after the user asked to keep the experiment")


class PathStart(ProjectInput):
    pathId: str = Field(max_length=40)
    present: bool = True


class SessionCreate(ProjectInput):
    title: str = Field(min_length=1, max_length=200)
    objective: str = Field("", max_length=1500)


class StepCreate(BaseModel):
    sessionId: str = Field(pattern=r"^[0-9a-f-]{36}$")
    phase: Literal["question", "observation", "listening", "dismantle", "explanation", "visualization",
                   "comparison", "experiment", "reconstruction", "transfer"]
    prompt: str = Field(min_length=1, max_length=600)
    presentation: dict
    completion: Literal["viewed", "listened", "answered", "experimented"] = "viewed"


class StepMove(BaseModel):
    sessionId: str = Field(pattern=r"^[0-9a-f-]{36}$")
    index: int | None = Field(None, ge=0, le=200)


class FindingSave(ProjectInput):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field("", max_length=6000)
    kind: Literal["measurement", "detection", "inference", "interpretation"] = "interpretation"
    concept: str | None = Field(None, max_length=200)
    application: str | None = Field(None, max_length=4000, description="How to apply it in an original piece")
    start: Seconds | None = None
    end: Seconds | None = None
    elements: Keys = Field([], max_length=40)
    evidenceIds: Keys = Field([], max_length=40)
    visualization: str | None = Field(None, max_length=40)
    presentationId: str | None = Field(None, max_length=36)
    experimentId: str | None = Field(None, max_length=36)
    sessionId: str | None = Field(None, max_length=36)
    confirm: bool = Field(False, description="True only after the user asked to save the finding")


class SessionFinish(BaseModel):
    sessionId: str = Field(pattern=r"^[0-9a-f-]{36}$")
    summary: str | None = Field(None, max_length=4000)


class PresentationInput(BaseModel):
    presentation: dict = Field(description="An AnalysisPresentation (see the musiclens://schema/presentation resource)")


class PresentationSaveInput(PresentationInput):
    confirm: bool = Field(False, description="True only after the user asked to save the scene")


class PresentationRef(BaseModel):
    presentationId: str = Field(pattern=r"^[0-9a-f-]{36}$")


# --- 10.3 Visual direction ------------------------------------------------------------------------


def open_workspace(ctx: ToolContext, args: WorkspaceInput) -> dict:
    if args.workspace not in catalog.WORKSPACES:
        raise ToolError(f"Workspace desconocido. Usa: {', '.join(catalog.WORKSPACES)}.")
    return _send(ctx, args.projectId, "workspace.open", {"workspace": args.workspace})


def _check_visualization(song: Song, visualization: str, mode: str | None, params: dict) -> dict:
    from .presentation import song_context

    spec = catalog.VISUALIZATIONS.get(visualization)
    if spec is None:
        raise ToolError(f"Visualización desconocida. Usa: {', '.join(catalog.VISUALIZATIONS)}.")
    if mode and mode not in spec["modes"]:
        raise ToolError(f"Modo no admitido. Usa: {', '.join(spec['modes'])}.")
    try:
        return catalog.validate_params(spec["params"], params, song_context(song))
    except catalog.ParamError as error:
        raise ToolError(str(error)) from error


def open_visualization(ctx: ToolContext, args: VisualizationInput) -> dict:
    params = _check_visualization(_song(ctx, args.projectId), args.visualization, args.mode, args.params)
    return _send(ctx, args.projectId, "visualization.open",
                 {"visualization": args.visualization, "slot": args.slot, "mode": args.mode, "params": params})


def set_workspace_layout(ctx: ToolContext, args: LayoutInput) -> dict:
    unknown = [p for p in args.panes if p not in catalog.VISUALIZATIONS]
    if unknown:
        raise ToolError(f"Visualizaciones desconocidas: {unknown}.")
    return _send(ctx, args.projectId, "layout.set", {"split": args.split, "panes": args.panes})


def focus_region(ctx: ToolContext, args: FocusInput) -> dict:
    check_range(_song(ctx, args.projectId), args.end)
    return _send(ctx, args.projectId, "focus.region", {"start": args.start, "end": args.end, "loop": args.loop})


def select_tracks(ctx: ToolContext, args: TracksInput) -> dict:
    _known_tracks(_song(ctx, args.projectId), args.trackKeys)
    return _send(ctx, args.projectId, "select.tracks", {"trackKeys": args.trackKeys})


def select_voices(ctx: ToolContext, args: VoicesInput) -> dict:
    _voices(_song(ctx, args.projectId), args.voiceIds)
    return _send(ctx, args.projectId, "select.voices", {"voiceIds": args.voiceIds})


def select_motif(ctx: ToolContext, args: MotifSelect) -> dict:
    song = _song(ctx, args.projectId)
    if not any(m["id"] == args.motifId for m in song.motifs()):
        raise ToolError("No existe ese motivo.")
    return _send(ctx, args.projectId, "select.motif", {"motifId": args.motifId})


def highlight_elements(ctx: ToolContext, args: HighlightInput) -> dict:
    song = _song(ctx, args.projectId)
    for item in args.highlights:
        check_range(song, item.end)
        _known_tracks(song, item.trackKeys)
        _voices(song, item.voiceIds)
    return _send(ctx, args.projectId, "highlight.set",
                 {"items": [h.model_dump() for h in args.highlights], "dimOthers": args.dimOthers})


def annotate_region(ctx: ToolContext, args: AnnotateInput) -> dict:
    """An on-screen note for this scene. Saving it permanently is `save_annotation` with confirm=true."""
    song = _song(ctx, args.projectId)
    check_range(song, args.end)
    if args.trackKey:
        song.track(args.trackKey)
    return _send(ctx, args.projectId, "annotate",
                 {"start": args.start, "end": args.end, "text": args.text, "trackKey": args.trackKey})


def set_visualization_mode(ctx: ToolContext, args: ModeInput) -> dict:
    _check_visualization(_song(ctx, args.projectId), args.visualization, args.mode, {})
    return _send(ctx, args.projectId, "visualization.mode", {"visualization": args.visualization, "mode": args.mode})


def set_visualization_parameters(ctx: ToolContext, args: ParamsInput) -> dict:
    params = _check_visualization(_song(ctx, args.projectId), args.visualization, None, args.params)
    return _send(ctx, args.projectId, "visualization.params", {"visualization": args.visualization, "params": params})


def show_comparison(ctx: ToolContext, args: ComparisonInput) -> dict:
    song = _song(ctx, args.projectId)
    check_range(song, args.a[1], args.b[1])
    return _send(ctx, args.projectId, "comparison.show",
                 {"a": list(args.a), "b": list(args.b), "visualization": args.visualization})


def expand_anatomy(ctx: ToolContext, args: AnatomyInput) -> dict:
    return _send(ctx, args.projectId, "anatomy.expand", {"nodeIds": args.nodeIds, "depth": args.depth})


def collapse_anatomy(ctx: ToolContext, args: AnatomyInput) -> dict:
    return _send(ctx, args.projectId, "anatomy.collapse", {"nodeIds": args.nodeIds, "depth": args.depth})


def reveal_elements(ctx: ToolContext, args: RevealInput) -> dict:
    song = _song(ctx, args.projectId)
    if args.kind == "tracks":
        _known_tracks(song, args.ids)
    if args.kind == "voices":
        _voices(song, args.ids)
    return _send(ctx, args.projectId, "reveal", {"kind": args.kind, "ids": args.ids})


def clear_highlights(ctx: ToolContext, args: ProjectInput) -> dict:
    return _send(ctx, args.projectId, "highlight.clear", {})


def restore_workspace(ctx: ToolContext, args: ProjectInput) -> dict:
    return _send(ctx, args.projectId, "scene.restore", {})


# --- 10.4 Sound -----------------------------------------------------------------------------------


def play_region(ctx: ToolContext, args: PlayRegionInput) -> dict:
    check_range(_song(ctx, args.projectId), args.end)
    return _send(ctx, args.projectId, "transport.play",
                 {"start": args.start, "end": args.end, "source": args.source, "loop": args.loop})


def mute_tracks(ctx: ToolContext, args: TracksInput) -> dict:
    _known_tracks(_song(ctx, args.projectId), args.trackKeys)
    return _send(ctx, args.projectId, "mix.mute", {"trackKeys": args.trackKeys})


def set_track_gain(ctx: ToolContext, args: GainInput) -> dict:
    _song(ctx, args.projectId).track(args.trackKey)
    return _send(ctx, args.projectId, "mix.gain", {"trackKey": args.trackKey, "gain": args.gain})


def play_chord(ctx: ToolContext, args: ChordInput) -> dict:
    song = _song(ctx, args.projectId)
    if args.chordId and not any(c["id"] == args.chordId for c in song.chords()):
        raise ToolError("No existe ese acorde.")
    return _send(ctx, args.projectId, "audition.chord",
                 {"chordId": args.chordId, "pitches": args.pitches, "duration": args.duration})


def play_motif(ctx: ToolContext, args: MotifPlayInput) -> dict:
    song = _song(ctx, args.projectId)
    motif = next((m for m in song.motifs() if m["id"] == args.motifId), None)
    if motif is None:
        raise ToolError("No existe ese motivo.")
    indexes = args.occurrences or list(range(len(motif["occurrences"])))
    if any(i >= len(motif["occurrences"]) for i in indexes):
        raise ToolError(f"El motivo tiene {len(motif['occurrences'])} apariciones.")
    regions = [{"start": motif["occurrences"][i]["start"], "end": motif["occurrences"][i]["end"] + 0.3}
               for i in indexes]
    return _send(ctx, args.projectId, "audition.sequence", {"steps": [
        {"label": f"Aparición {i + 1}", "region": r, "source": "original"} for i, r in zip(indexes, regions,
                                                                                           strict=True)
    ], "autoplay": True})


def play_voice(ctx: ToolContext, args: VoicePlayInput) -> dict:
    song = _song(ctx, args.projectId)
    check_range(song, args.end)
    _voices(song, args.voiceIds)
    return _send(ctx, args.projectId, "audition.voice",
                 {"voiceIds": args.voiceIds, "start": args.start, "end": args.end})


def audition_frequency_band(ctx: ToolContext, args: BandInput) -> dict:
    song = _song(ctx, args.projectId)
    check_range(song, args.end)
    if args.trackKey:
        song.track(args.trackKey)
    return _send(ctx, args.projectId, "audition.band", args.model_dump(exclude={"projectId"}))


def play_comparison(ctx: ToolContext, args: ComparisonPlayInput) -> dict:
    check_range(_song(ctx, args.projectId), args.a[1], args.b[1])
    steps = [{"label": label, "region": {"start": r[0], "end": r[1]}, "source": args.source, "repeat": args.repeat}
             for label, r in (("A", args.a), ("B", args.b))]
    return _send(ctx, args.projectId, "audition.sequence", {"steps": steps, "autoplay": True})


def play_layer_sequence(ctx: ToolContext, args: SequenceInput) -> dict:
    song = _song(ctx, args.projectId)
    for step in args.steps:
        _known_tracks(song, [*step.solo, *step.mute])
        _voices(song, step.voices)
        if step.region:
            check_range(song, step.region.end)
    return _send(ctx, args.projectId, "audition.sequence",
                 {"steps": [s.model_dump() for s in args.steps], "autoplay": args.autoplay})


def cancel_sequence(ctx: ToolContext, args: CancelInput) -> dict:
    return _send(ctx, args.projectId, "cancel", {"target": args.target})


def get_command_status(ctx: ToolContext, args: CommandInput) -> dict:
    status = ctx.get_command(args.commandId) if ctx.get_command else None
    if status is None:
        raise ToolError("Comando desconocido o ya olvidado.")
    return status


def _simple(action: str, model: type[BaseModel], build=None):
    """Interface tool whose payload is its arguments, after checking the project exists."""
    def handler(ctx: ToolContext, args) -> dict:
        _song(ctx, args.projectId)
        payload = build(args) if build else args.model_dump(exclude={"projectId"})
        return _send(ctx, args.projectId, action, payload)
    return handler


# --- 10.5 Experiments -----------------------------------------------------------------------------


def create_experiment(ctx: ToolContext, args: ExperimentCreate) -> dict:
    """Store the configuration (unsaved draft) and open it in the window, without playing."""
    try:
        experiment = store.save_experiment(ctx.session, args.projectId, args.type, args.params, args.title,
                                           "mentor", saved=False)
    except store.StoreError as error:
        raise ToolError(str(error)) from error
    ctx.session.commit()
    delivery = _send(ctx, args.projectId, "experiment.open", {"experiment": experiment})
    return {"experiment": experiment, "persisted": True, **delivery}


def configure_experiment(ctx: ToolContext, args: ExperimentConfigure) -> dict:
    try:
        experiment = store.update_experiment(ctx.session, args.experimentId, args.params, None, None)
    except store.StoreError as error:
        raise ToolError(str(error)) from error
    ctx.session.commit()
    delivery = _send(ctx, args.projectId, "experiment.open", {"experiment": experiment})
    return {"experiment": experiment, **delivery}


def _experiment_command(action: str):
    def handler(ctx: ToolContext, args: ExperimentRef) -> dict:
        experiment = store.get_experiment(ctx.session, args.experimentId)
        if experiment["projectId"] != args.projectId:
            raise ToolError("Ese experimento es de otra canción.")
        return _send(ctx, args.projectId, action, {"experiment": experiment})
    return handler


def save_experiment(ctx: ToolContext, args: ExperimentSave) -> dict:
    experiment = store.get_experiment(ctx.session, args.experimentId)
    if not args.confirm:
        return {"saved": False, "preview": experiment, "warnings": ["Sin guardar. Pide permiso y repite con confirm=true."]}
    return {"saved": True, "experiment": store.update_experiment(ctx.session, args.experimentId, None, args.title,
                                                                 True)}


# --- 10.6 Learning --------------------------------------------------------------------------------


def start_learning_path(ctx: ToolContext, args: PathStart) -> dict:
    try:
        session = store.start_path(ctx.session, args.projectId, args.pathId, author="mentor")
    except Exception as error:  # AnalyzerError, NotFound: both carry a readable message
        raise ToolError(str(error)) from error
    ctx.session.commit()
    summary = {k: session[k] for k in ("id", "title", "objective", "current")}
    summary["steps"] = [{k: s[k] for k in ("index", "phase", "title", "prompt")} for s in session["steps"]]
    if not args.present:
        return {"session": summary, "presented": False}
    return {"session": summary, **_send(ctx, args.projectId, "learning.present", {"sessionId": session["id"],
                                                                                 "index": 0})}


def create_learning_session(ctx: ToolContext, args: SessionCreate) -> dict:
    return {"session": store.create_session(ctx.session, args.projectId, args.title, args.objective, "mentor")}


def _presentation(ctx: ToolContext, payload: dict) -> AnalysisPresentation:
    try:
        presentation, errors, _ = store.check_presentation(ctx.session, payload)
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()[:6])
        raise ToolError(f"Presentación no válida. {problems}") from error
    if errors:
        raise ToolError("Presentación no válida. " + "; ".join(errors))
    return presentation


def create_learning_step(ctx: ToolContext, args: StepCreate) -> dict:
    presentation = _presentation(ctx, args.presentation)
    try:
        session = store.add_step(ctx.session, args.sessionId, presentation, args.phase, args.prompt, args.completion)
    except store.StoreError as error:
        raise ToolError(str(error)) from error
    return {"sessionId": session["id"], "steps": len(session["steps"]), "index": len(session["steps"]) - 1}


def _present_step(ctx: ToolContext, session_id: str, index: int | None, delta: int) -> dict:
    try:
        session = store.move_step(ctx.session, session_id, index, delta)
    except store.StoreError as error:
        raise ToolError(str(error)) from error
    ctx.session.commit()
    step = session["steps"][session["current"]]
    delivery = _send(ctx, session["projectId"], "learning.present",
                     {"sessionId": session_id, "index": session["current"]})
    return {"current": session["current"], "title": step["title"], "prompt": step["prompt"], **delivery}


def present_learning_step(ctx: ToolContext, args: StepMove) -> dict:
    return _present_step(ctx, args.sessionId, args.index or 0, 0)


def next_learning_step(ctx: ToolContext, args: StepMove) -> dict:
    return _present_step(ctx, args.sessionId, None, 1)


def previous_learning_step(ctx: ToolContext, args: StepMove) -> dict:
    return _present_step(ctx, args.sessionId, None, -1)


def save_learning_finding(ctx: ToolContext, args: FindingSave) -> dict:
    data = args.model_dump(exclude={"projectId", "confirm", "evidenceIds", "sessionId"})
    data["evidence"] = {"ids": args.evidenceIds}
    data["learningSessionId"] = args.sessionId
    if not args.confirm:
        return {"saved": False, "preview": data, "warnings": ["Sin guardar. Pide permiso y repite con confirm=true."]}
    try:
        return {"saved": True, "finding": store.save_finding(ctx.session, args.projectId, data, "mentor")}
    except store.StoreError as error:
        raise ToolError(str(error)) from error


def finish_learning_session(ctx: ToolContext, args: SessionFinish) -> dict:
    return {"session": {k: v for k, v in store.finish_session(ctx.session, args.sessionId, args.summary).items()
                        if k != "steps"}}


# --- 11 Presentations -----------------------------------------------------------------------------


def validate_presentation(ctx: ToolContext, args: PresentationInput) -> dict:
    try:
        presentation, errors, warnings = store.check_presentation(ctx.session, args.presentation)
    except ValidationError as error:
        return {"valid": False, "errors": [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()[:10]]}
    return {"valid": not errors, "errors": errors, "warnings": warnings}


def preview_presentation(ctx: ToolContext, args: PresentationInput) -> dict:
    """What the scene would do, in plain terms, without touching the window."""
    presentation = _presentation(ctx, args.presentation)
    workspace = catalog.WORKSPACES.get(presentation.workspace or "", {})
    panes = [p.visualization for p in presentation.panes] or workspace.get("panes", [])
    return {
        "valid": True,
        "workspace": presentation.workspace,
        "panes": [catalog.VISUALIZATIONS[p]["title"] for p in panes],
        "region": presentation.region.model_dump() if presentation.region else None,
        "highlights": len(presentation.highlights),
        "listeningSteps": [s.label for s in presentation.sequence],
        "experiment": presentation.experiment.type if presentation.experiment else None,
        "questions": presentation.questions,
    }


def present_analysis(ctx: ToolContext, args: PresentationInput) -> dict:
    """Apply a whole scene in one call. It is stored first, so it can be restored even if the window is closed."""
    presentation = _presentation(ctx, args.presentation)
    stored = store.store_presentation(ctx.session, presentation, "mentor", saved=False)
    ctx.session.commit()
    delivery = _send(ctx, presentation.projectId, "scene.apply", {"presentation": stored["presentation"]})
    if delivery.get("presented"):
        store.mark_presented(ctx.session, stored["id"])
    return {"presentationId": stored["id"], "persisted": True, **delivery}


def save_presentation(ctx: ToolContext, args: PresentationSaveInput) -> dict:
    presentation = _presentation(ctx, args.presentation)
    if not args.confirm:
        return {"saved": False, "warnings": ["Sin guardar. Pide permiso y repite con confirm=true."]}
    return {"saved": True, **store.store_presentation(ctx.session, presentation, "mentor", saved=True)}


def restore_presentation(ctx: ToolContext, args: PresentationRef) -> dict:
    stored = store.get_presentation(ctx.session, args.presentationId)
    return {"presentationId": stored["id"],
            **_send(ctx, stored["projectId"], "scene.apply", {"presentation": stored["presentation"]})}


def get_workspace_state(ctx: ToolContext, _args: Empty) -> dict:
    state = ctx.get_ui_state(None)
    return {k: state.get(k) for k in ("available", "reason", "projectId", "workspace", "focus", "scene",
                                      "experiment", "learning", "selection", "research")}


def get_playback_state(ctx: ToolContext, _args: Empty) -> dict:
    state = ctx.get_ui_state(None)
    return {k: state.get(k) for k in ("available", "reason", "projectId", "position", "playback", "audio")}


UI = "ui"
DIRECTION_TOOLS = [
    Tool("open_workspace", "Switch the window to a workspace (layout preset) from the catalog.", WorkspaceInput,
         open_workspace, UI),
    Tool("open_visualization", "Open a visualization in the main or secondary pane, with mode and parameters.",
         VisualizationInput, open_visualization, UI),
    Tool("set_workspace_layout", "Single, horizontal or vertical split with one or two visualizations.", LayoutInput,
         set_workspace_layout, UI),
    Tool("focus_region", "Select and frame a time region in every view; optional loop. No playback.", FocusInput,
         focus_region, UI),
    Tool("select_tracks", "Select tracks (the inspector shows them).", TracksInput, select_tracks, UI),
    Tool("select_voices", "Select voices for Musical Weave and Voice Flow.", VoicesInput, select_voices, UI),
    Tool("select_motif", "Select a motif in Motif DNA.", MotifSelect, select_motif, UI),
    Tool("highlight_elements", "Highlight regions, tracks or voices; optionally dim the rest.", HighlightInput,
         highlight_elements, UI),
    Tool("annotate_region", "Show a note on a region for this scene (not saved).", AnnotateInput, annotate_region, UI),
    Tool("set_visualization_mode", "Change the representation mode of a visualization.", ModeInput,
         set_visualization_mode, UI),
    Tool("set_visualization_parameters", "Set declared parameters of a visualization.", ParamsInput,
         set_visualization_parameters, UI),
    Tool("show_comparison", "Open an A/B comparison of two regions.", ComparisonInput, show_comparison, UI),
    Tool("expand_anatomy", "Expand nodes of the Exploded View (or to a depth).", AnatomyInput, expand_anatomy, UI),
    Tool("collapse_anatomy", "Collapse nodes of the Exploded View.", AnatomyInput, collapse_anatomy, UI),
    Tool("reveal_elements", "Scroll to and briefly mark tracks, voices, a motif, chord, section or finding.",
         RevealInput, reveal_elements, UI),
    Tool("clear_highlights", "Remove highlights, dimming and scene annotations.", ProjectInput, clear_highlights, UI),
    Tool("restore_workspace", "Undo the last scene: workspace, selection and mix as they were before it.",
         ProjectInput, restore_workspace, UI),
    Tool("play_region", "Play a region (prepared only, unless the user allowed mentor playback).", PlayRegionInput,
         play_region, UI),
    Tool("pause_playback", "Pause playback.", ProjectInput, _simple("transport.pause", ProjectInput), UI),
    Tool("stop_playback", "Stop playback and any listening sequence.", ProjectInput,
         _simple("transport.stop", ProjectInput), UI),
    Tool("mute_tracks", "Mute tracks (empty list unmutes all).", TracksInput, mute_tracks, UI),
    Tool("set_track_gain", "Set the level of one track (0–1.5).", GainInput, set_track_gain, UI),
    Tool("set_playback_speed", "Slow down keeping the pitch (0.5–1).", SpeedInput,
         _simple("transport.rate", SpeedInput), UI),
    Tool("set_playback_source", "Listen to the original, the stems or the MIDI reconstruction.", SourceInput,
         _simple("mix.source", SourceInput), UI),
    Tool("play_notes", "Synthesize a few notes (approximate MIDI sound).", NotesInput,
         _simple("audition.notes", NotesInput), UI),
    Tool("play_chord", "Play a detected chord (by id) or explicit pitches with the synthesizer.", ChordInput,
         play_chord, UI),
    Tool("play_motif", "Prepare the motif and its occurrences one after another.", MotifPlayInput, play_motif, UI),
    Tool("play_voice", "Play one or more voices as MIDI reconstruction in a region.", VoicePlayInput, play_voice, UI),
    Tool("audition_frequency_band", "Listen to a frequency band of the mix or a stem in a region.", BandInput,
         audition_frequency_band, UI),
    Tool("play_comparison", "Prepare A then B for comparison.", ComparisonPlayInput, play_comparison, UI),
    Tool("play_layer_sequence", "Prepare a listening sequence the user can start, stop and repeat.", SequenceInput,
         play_layer_sequence, UI),
    Tool("restore_mix", "Clear solo, mute, gains, filters and go back to the original.", ProjectInput,
         _simple("mix.restore", ProjectInput), UI),
    Tool("cancel_sequence", "Cancel a running listening sequence.", CancelInput, cancel_sequence, UI),
    Tool("get_command_status", "Outcome of an interface command by id (applied, failed, expired…).", CommandInput,
         get_command_status, UI),
    Tool("get_workspace_state", "Workspace, panes, region, scene, experiment, learning step and research session on screen. For transport use get_playback_state; for the commented listening, get_listening_session_state.", Empty,
         get_workspace_state, UI),
    Tool("get_playback_state", "Position, source, solo, mute, loop and whether mentor playback is allowed.", Empty,
         get_playback_state, UI),
    Tool("create_experiment", "Create an experiment draft and open it in the window (no sound).", ExperimentCreate,
         create_experiment, UI),
    Tool("configure_experiment", "Change the parameters of an experiment.", ExperimentConfigure,
         configure_experiment, UI),
    Tool("preview_experiment", "Load the experiment in the window ready to listen (prepared, not played).",
         ExperimentRef, _experiment_command("experiment.preview"), UI),
    Tool("apply_experiment", "Make the experiment the active listening configuration.", ExperimentRef,
         _experiment_command("experiment.apply"), UI),
    Tool("compare_experiment", "Prepare an A/B between the original and the experiment.", ExperimentRef,
         _experiment_command("experiment.compare"), UI),
    Tool("reset_experiment", "Undo the experiment and return to the original mix.", ExperimentRef,
         _experiment_command("experiment.reset"), UI),
    Tool("save_experiment", "Keep the experiment as a snapshot. Needs confirm=true.", ExperimentSave, save_experiment,
         "write"),
    Tool("start_learning_path", "Start a predefined learning path and present its first step.", PathStart,
         start_learning_path, UI),
    Tool("create_learning_session", "Create an empty learning session to fill with your own steps.", SessionCreate,
         create_learning_session, "write"),
    Tool("create_learning_step", "Add a step (phase, prompt and a presentation) to a session.", StepCreate,
         create_learning_step, "write"),
    Tool("present_learning_step", "Present a step of a session in the window.", StepMove, present_learning_step, UI),
    Tool("next_learning_step", "Advance to and present the next step.", StepMove, next_learning_step, UI),
    Tool("previous_learning_step", "Go back to and present the previous step.", StepMove, previous_learning_step, UI),
    Tool("save_learning_finding", "Save a finding in the Learning Notebook. Needs confirm=true.", FindingSave,
         save_learning_finding, "write"),
    Tool("finish_learning_session", "Close a learning session with a summary.", SessionFinish,
         finish_learning_session, "write"),
    Tool("validate_presentation", "Check an AnalysisPresentation against the catalog and the song.",
         PresentationInput, validate_presentation),
    Tool("preview_presentation", "Describe what a presentation would show and play, without applying it.",
         PresentationInput, preview_presentation),
    Tool("present_analysis", "Apply a whole scene (layout, panes, region, highlights, mix, listening sequence, "
         "experiment, questions, explanations) in one call. It is stored for later restore.", PresentationInput,
         present_analysis, UI),
    Tool("save_presentation", "Save a scene to restore later. Needs confirm=true.", PresentationSaveInput,
         save_presentation, "write"),
    Tool("restore_presentation", "Apply a stored scene again.", PresentationRef, restore_presentation, UI),
]
