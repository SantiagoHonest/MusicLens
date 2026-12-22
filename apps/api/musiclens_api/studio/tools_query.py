"""MCP tools for observation, query and analysis (families 10.1 and 10.2). They read the database only."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..services import analysis, identity
from ..services.library import Song
from ..tools import (
    UNTRUSTED,
    Empty,
    EventsInput,
    MotifInput,
    Paged,
    ProjectInput,
    RangeInput,
    Seconds,
    Tool,
    ToolContext,
    ToolError,
    detect_motifs,
    get_arrangement_events,
    get_chord_progression,
    paginate,
    respond,
)
from . import analyzers, catalog, learning, store

Depth = Literal["summary", "standard", "detailed"]


class OptionalRange(ProjectInput):
    start: Seconds | None = None
    end: Seconds | None = None


class DimensionInput(OptionalRange):
    dimension: str = Field(max_length=40, description="Analyzer id or dimension (see get_analysis_catalog)")
    depth: Depth = "standard"
    trackKeys: list[str] = Field([], max_length=12)
    params: dict = Field({}, description="Extra analyzer parameters declared in the catalog")


class RegionAnalysisInput(RangeInput):
    dimensions: list[str] = Field(["layers", "harmony", "rhythm", "energy"], max_length=8)
    depth: Depth = "summary"


class VoicePairsInput(OptionalRange):
    voiceIds: list[str] = Field([], max_length=6, description="Voice ids from get_musical_voices; empty = main ones")
    trackKeys: list[str] = Field([], max_length=8)


class SonorityInput(RangeInput):
    trackKey: str = Field("original", max_length=80)


class TransitionsInput(ProjectInput):
    time: Seconds | None = Field(None, description="A specific moment; omit to list the detected transitions")


class RegionsInput(ProjectInput):
    regions: list[tuple[Seconds, Seconds]] = Field([], max_length=8, description="[[start, end], ...]; empty = sections")


class CompareRegionsInput(ProjectInput):
    a: tuple[Seconds, Seconds]
    b: tuple[Seconds, Seconds]


class CompareTracksInput(OptionalRange):
    trackA: str = Field(max_length=80)
    trackB: str = Field(max_length=80)


class SimilarInput(ProjectInput):
    motifId: str | None = Field(None, max_length=120)
    trackKey: str | None = Field(None, max_length=80)


class EventsQuery(OptionalRange):
    types: list[Literal["entry", "exit", "section", "spectral", "transition", "silence", "peak"]] = Field(
        [], max_length=7
    )


class SessionInput(BaseModel):
    sessionId: str = Field(pattern=r"^[0-9a-f-]{36}$")


class EvidenceQuery(ProjectInput):
    evidenceId: str = Field(max_length=120, description="Id of a chord, event, section, motif or analyzer finding")


def _song(ctx: ToolContext, project_id: str) -> Song:
    return Song(ctx.session, project_id)


def _analyze(ctx: ToolContext, project_id: str, analyzer: str, params: dict) -> dict:
    try:
        return analyzers.run_cached(_song(ctx, project_id), analyzer, params)
    except analyzers.AnalyzerError as error:
        raise ToolError(str(error)) from error


def trim_result(result: dict, depth: str) -> dict:
    """Large readings are summarised unless the client asks for detail: tokens are not free."""
    if depth == "detailed":
        return result
    data = dict(result.get("data", {}))
    for heavy in ("spectrogram", "notes", "onsets", "patterns", "envelope", "spectrum"):
        data.pop(heavy, None)
    if "voices" in data:
        data["voices"] = [{k: v for k, v in voice.items() if k != "notes"} for voice in data["voices"]]
    if "layers" in data and isinstance(data["layers"], list) and depth == "summary":
        data["layers"] = [{k: v for k, v in layer.items() if k not in ("activity", "onsetsPerSecond", "register",
                                                                        "pattern")} for layer in data["layers"]]
    return {**result, "data": data, "trimmed": True}


_trim = trim_result


def wrap(ctx: ToolContext, project_id: str, result: dict) -> dict:
    song = _song(ctx, project_id)
    return respond(song, result, result.get("limitations"), [f["id"] for f in result.get("findings", [])])


# --- 10.1 Query -----------------------------------------------------------------------------


def get_project_context(ctx: ToolContext, args: ProjectInput) -> dict:
    song = _song(ctx, args.projectId)
    stages = song.run.stages if song.run else {}
    return respond(song, {
        "title": song.project.title,
        "artist": song.project.artist,
        "identity": identity.compact(ctx.session, song.project),
        "duration": song.project.duration,
        "sourceType": song.project.source_type,
        "analysis": {name: stage.get("status") for name, stage in stages.items()},
        "counts": {"tracks": len(song.tracks()), "sections": len(song.sections()), "chords": len(song.chords()),
                   "motifs": len(song.motifs())},
        "findings": len(store.list_findings(ctx.session, song.project.id)),
        "learningSessions": [{k: s[k] for k in ("id", "title", "status", "current")}
                             for s in store.list_sessions(ctx.session, song.project.id)[:5]],
        "savedPresentations": [{k: p[k] for k in ("id", "title", "createdAt")}
                               for p in store.list_presentations(ctx.session, song.project.id, True)[:10]],
    }, [UNTRUSTED])


def get_available_analyses(ctx: ToolContext, args: ProjectInput) -> dict:
    song = _song(ctx, args.projectId)
    stages = song.run.stages if song.run else {}
    return respond(song, {"analyses": [
        {"id": a.id, "dimension": a.dimension, "question": a.question, "kind": a.kind,
         "status": stages.get(a.id, {}).get("status") if a.kind == "pipeline" else ("available" if song.run else
                                                                                   "unavailable")}
        for a in analyzers.ANALYZERS.values()
    ]})


def get_analysis_catalog(_ctx: ToolContext, _args: Empty) -> dict:
    return {"analyzers": analyzers.catalog(), "aliases": analyzers.DIMENSION_ALIASES}


def get_stems(ctx: ToolContext, args: ProjectInput) -> dict:
    song = _song(ctx, args.projectId)
    stems = [{"key": t["key"], "label": t["label"], "source": t["source"], "presence": t["activity"].get("presence"),
              "levelVsMixDb": t["activity"].get("levelVsMixDb"), "warnings": t["warnings"]}
             for t in song.tracks() if t["hasAudio"] and t["key"] != "original"]
    warnings = [] if stems else ["No hay stems separados: solo el audio original y transcripciones."]
    return respond(song, {"stems": stems}, warnings)


def get_musical_voices(ctx: ToolContext, args: VoicePairsInput) -> dict:
    result = _analyze(ctx, args.projectId, "voices",
                      {"start": args.start, "end": args.end, "trackKeys": args.trackKeys or None})
    data = result["data"]
    voices = [{k: v[k] for k in ("id", "trackKey", "trackLabel", "label", "noteCount", "register", "contour",
                                 "family")} for v in data["voices"]]
    return wrap(ctx, args.projectId, {"voices": voices, "limitations": result["limitations"]})


def get_musical_roles(ctx: ToolContext, args: ProjectInput) -> dict:
    song = _song(ctx, args.projectId)
    tracks = [{"key": t["key"], "label": t["label"], "family": t["family"], "functions": t["functions"]}
              for t in song.tracks() if t["key"] != "original"]
    from musiclens_engine.taxonomy import catalog as taxonomy

    return respond(song, {"tracks": tracks, "taxonomy": taxonomy()},
                   ["Funciones estimadas con reglas; «basis: user» indica corrección manual."])


def get_sections(ctx: ToolContext, args: ProjectInput) -> dict:
    song = _song(ctx, args.projectId)
    return respond(song, {"sections": analysis.section_profile(song)},
                   ["Las letras indican similitud, no intención."], [s["id"] for s in song.sections()])


def get_patterns(ctx: ToolContext, args: RangeInput) -> dict:
    result = _analyze(ctx, args.projectId, "rhythm", {"start": args.start, "end": args.end})
    layers = [{"key": r["key"], "label": r["label"], "onsetsPerSecond": r["onsetsPerSecond"],
               "polyrhythm": r["polyrhythm"],
               "pattern": None if not r["pattern"] else {k: r["pattern"][k] for k in (
                   "beatsPerBar", "subdivisions", "strength", "mostCommonPattern", "patternRepetition",
                   "variations", "microtimingMs")}}
              for r in result["data"]["layers"]]
    return wrap(ctx, args.projectId, {"patterns": layers, "bassDrums": result["data"]["bassDrums"],
                                      "limitations": result["limitations"]})


def get_audio_features(ctx: ToolContext, args: RangeInput) -> dict:
    song = _song(ctx, args.projectId)
    series = analysis.feature_series(song, args.start, args.end, points=120)
    if not series["series"]:
        raise ToolError("Todavía no hay medidas de audio de esta canción.")
    return respond(song, series, ["Medias por ventana: describen la señal, no cómo se produjo."])


def get_learning_session(ctx: ToolContext, args: SessionInput) -> dict:
    data = store.get_session(ctx.session, args.sessionId)
    steps = [{k: s[k] for k in ("index", "phase", "title", "prompt", "done", "answer")} for s in data["steps"]]
    return {**data, "steps": steps}


def get_analysis_evidence(ctx: ToolContext, args: EvidenceQuery) -> dict:
    song = _song(ctx, args.projectId)
    for kind, items in (("chord", song.chords()), ("event", song.events()), ("section", song.sections()),
                        ("motif", song.motifs())):
        found = next((item for item in items if item["id"] == args.evidenceId), None)
        if found:
            return respond(song, {"kind": kind, "evidence": found}, evidence=[args.evidenceId])
    if ":" in args.evidenceId:
        analyzer_id = args.evidenceId.split(":")[0]
        try:
            result = analyzers.run_cached(song, analyzer_id, {})
        except analyzers.AnalyzerError as error:
            raise ToolError(str(error)) from error
        finding = next((f for f in result.get("findings", []) if f["id"] == args.evidenceId), None)
        if finding:
            return respond(song, {"kind": "finding", "evidence": finding, "analyzerVersion": result["version"]},
                           evidence=[args.evidenceId])
    raise ToolError("No existe esa evidencia en el análisis activo.")


# --- 10.2 Analysis ----------------------------------------------------------------------------


def analyze_dimension(ctx: ToolContext, args: DimensionInput) -> dict:
    params = {"start": args.start, "end": args.end, **args.params}
    if args.trackKeys:
        params["trackKeys"] = args.trackKeys
    return wrap(ctx, args.projectId, _trim(_analyze(ctx, args.projectId, args.dimension, params), args.depth))


def analyze_region(ctx: ToolContext, args: RegionAnalysisInput) -> dict:
    readings = {}
    for dimension in args.dimensions:
        try:
            readings[dimension] = _trim(
                _analyze(ctx, args.projectId, dimension, {"start": args.start, "end": args.end}), args.depth
            )
        except ToolError as error:
            readings[dimension] = {"error": str(error)}
    description = analysis.describe_region(_song(ctx, args.projectId), args.start, args.end)
    return wrap(ctx, args.projectId, {"region": [args.start, args.end], "description": description,
                                      "readings": readings})


def _region_tool(analyzer: str, depth: str = "standard"):
    def handler(ctx: ToolContext, args: OptionalRange) -> dict:
        return wrap(ctx, args.projectId, _trim(_analyze(ctx, args.projectId, analyzer,
                                                        {"start": args.start, "end": args.end}), depth))
    return handler


def analyze_voice_relationships(ctx: ToolContext, args: VoicePairsInput) -> dict:
    pairs = [[a, b] for i, a in enumerate(args.voiceIds) for b in args.voiceIds[i + 1:]] if args.voiceIds else None
    result = _analyze(ctx, args.projectId, "voices", {"start": args.start, "end": args.end, "pairs": pairs,
                                                     "trackKeys": args.trackKeys or None})
    return wrap(ctx, args.projectId, {"relationships": result["data"]["relationships"],
                                      "limitations": result["limitations"]})


def analyze_sonority(ctx: ToolContext, args: SonorityInput) -> dict:
    result = _analyze(ctx, args.projectId, "sonority", {"start": args.start, "end": args.end,
                                                       "trackKey": args.trackKey})
    return wrap(ctx, args.projectId, _trim(result, "standard"))


def analyze_transitions(ctx: ToolContext, args: TransitionsInput) -> dict:
    return wrap(ctx, args.projectId, _analyze(ctx, args.projectId, "transitions", {"time": args.time}))


def analyze_development(ctx: ToolContext, args: RegionsInput) -> dict:
    regions = [list(r) for r in args.regions] or None
    return wrap(ctx, args.projectId, _analyze(ctx, args.projectId, "development", {"regions": regions}))


def compare_regions(ctx: ToolContext, args: CompareRegionsInput) -> dict:
    song = _song(ctx, args.projectId)
    base = analysis.compare_ranges(song, tuple(args.a), tuple(args.b))
    development = _analyze(ctx, args.projectId, "development", {"regions": [list(args.a), list(args.b)]})
    # Element by element (stays, transforms, appears, returns, disappears, undetermined), as the interface shows it.
    by_element = _analyze(ctx, args.projectId, "composition-compare", {
        "aStart": args.a[0], "aEnd": args.a[1], "bStart": args.b[0], "bEnd": args.b[1]})
    return wrap(ctx, args.projectId, {**base, "changes": development["data"]["steps"][0]["changes"],
                                      "elements": by_element["data"]["elements"],
                                      "limitations": [*development["limitations"], *by_element["limitations"]]})


def compare_tracks(ctx: ToolContext, args: CompareTracksInput) -> dict:
    song = _song(ctx, args.projectId)
    a, b = song.track(args.trackA), song.track(args.trackB)
    params = {"start": args.start, "end": args.end}
    layers = _analyze(ctx, args.projectId, "layers", params)["data"]
    pair = next((p for p in layers["pairs"] if set(p["tracks"]) == {a["key"], b["key"]}), None)
    register = _analyze(ctx, args.projectId, "register", params)["data"]
    masking = [m for m in register["spectral"]["masking"] if set(m["tracks"]) == {a["key"], b["key"]}]
    voices = _analyze(ctx, args.projectId, "voices", {**params, "trackKeys": [a["key"], b["key"]]})["data"]
    first = {v["trackKey"]: v["id"] for v in reversed(voices["voices"])}
    relation = None
    if a["key"] in first and b["key"] in first:
        relation = _analyze(ctx, args.projectId, "voices", {**params, "pairs": [[first[a["key"]], first[b["key"]]]]})[
            "data"]["relationships"]
    return wrap(ctx, args.projectId, {
        "tracks": [{"key": t["key"], "label": t["label"], "family": t["family"],
                    "functions": [f["function"] for f in t["functions"]]} for t in (a, b)],
        "activity": pair,
        "pitchRegister": {k: register["pitch"]["tracks"].get(k) for k in (a["key"], b["key"])},
        "spectralMasking": masking,
        "voiceRelationship": relation[0] if relation else None,
    })


def find_similar_patterns(ctx: ToolContext, args: SimilarInput) -> dict:
    song = _song(ctx, args.projectId)
    motifs = [m for m in song.motifs() if not args.trackKey or m["trackKey"] == args.trackKey]
    if args.motifId:
        motifs = [m for m in motifs if m["id"] == args.motifId]
    result = _analyze(ctx, args.projectId, "motif-transformations", {"motifId": args.motifId})["data"]["motifs"]
    items = [{"id": m["id"], "trackKey": m["trackKey"], "occurrences": [
        {k: o[k] for k in ("start", "end", "transposition", "similarity", "transformations")}
        for o in m["occurrences"]]} for m in result if any(x["id"] == m["id"] for x in motifs)]
    return respond(song, {"motifs": items}, ["La similitud combina contorno (60 %) y ritmo (40 %)."],
                   [m["id"] for m in items])


def find_musical_events(ctx: ToolContext, args: EventsQuery) -> dict:
    song = _song(ctx, args.projectId)
    start, end = args.start or 0, args.end or (song.project.duration or 0)
    wanted = set(args.types)
    events = [{"id": e["id"], "time": e["time"], "type": e["type"], "description": e["description"]}
              for e in song.events() if (not wanted or e["type"] in wanted) and start <= e["time"] <= end]
    if not wanted or "transition" in wanted:
        for t in _analyze(ctx, args.projectId, "transitions", {})["data"]["transitions"]:
            if start <= t["time"] <= end:
                events.append({"id": f"transition@{t['time']}", "time": t["time"], "type": "transition",
                               "description": "; ".join(t["devices"])})
    if not wanted or "silence" in wanted:
        for s in _analyze(ctx, args.projectId, "negative-space", {})["data"]["silences"]:
            if start <= s["start"] <= end:
                events.append({"id": f"silence@{s['start']}", "time": s["start"], "type": "silence",
                               "description": f"Silencio de {s['end'] - s['start']:.1f} s"})
    if not wanted or "peak" in wanted:
        for p in _analyze(ctx, args.projectId, "energy", {})["data"]["peaks"]:
            if start <= p["start"] <= end:
                events.append({"id": f"peak@{p['start']}", "time": p["start"], "type": "peak",
                               "description": f"Pico de la curva compuesta ({p['value']:.2f})"})
    events.sort(key=lambda e: e["time"])
    return respond(song, paginate(events, 0, 200))


def identify_learning_opportunities(ctx: ToolContext, args: ProjectInput) -> dict:
    """Deterministic suggestions: which learning paths have material in this song, and where."""
    song = _song(ctx, args.projectId)
    opportunities = []
    layers = _analyze(ctx, args.projectId, "layers", {})
    if len(layers["data"]["layers"]) >= 3:
        opportunities.append({"path": "weaving", "why": f"{len(layers['data']['layers'])} capas que se superponen",
                              "evidence": [f["id"] for f in layers["findings"]]})
    if song.motifs():
        motif = song.motifs()[0]
        opportunities.append({"path": "motif", "why": f"Un motivo aparece {len(motif['occurrences'])} veces",
                              "evidence": [motif["id"]]})
    voices = _analyze(ctx, args.projectId, "voices", {})["data"]
    if len(voices["voices"]) >= 2:
        opportunities.append({"path": "voices", "why": f"{len(voices['voices'])} voces separables"})
    transitions = _analyze(ctx, args.projectId, "transitions", {})["data"]["transitions"]
    if transitions:
        opportunities.append({"path": "transitions", "why": f"{len(transitions)} transiciones detectadas",
                              "time": transitions[0]["time"]})
    if len(song.sections()) >= 2:
        opportunities.append({"path": "loop-to-song", "why": f"{len(song.sections())} secciones para comparar"})
    if any(t["hasAudio"] for t in song.tracks()):
        opportunities.append({"path": "sonority", "why": "Hay audio para medir el timbre"})
    opportunities.append({"path": "anatomy", "why": "Punto de partida para cualquier canción"})
    titles = {p["id"]: p["title"] for p in learning.list_paths()}
    for item in opportunities:
        item["title"] = titles[item["path"]]
    return respond(song, {"opportunities": opportunities})


def get_motifs(ctx: ToolContext, args: Paged) -> dict:
    return detect_motifs(ctx, MotifInput(projectId=args.projectId, offset=args.offset, limit=args.limit))


def get_events(ctx: ToolContext, args: Paged) -> dict:
    return get_arrangement_events(ctx, EventsInput(projectId=args.projectId, offset=args.offset, limit=args.limit))


def analyze_motifs(ctx: ToolContext, args: SimilarInput) -> dict:
    result = _analyze(ctx, args.projectId, "motif-transformations", {"motifId": args.motifId})
    return wrap(ctx, args.projectId, _trim(result, "standard"))


def list_experiment_types(_ctx: ToolContext, _args: Empty) -> dict:
    return {"experiments": [{"id": k, **v} for k, v in catalog.EXPERIMENT_TYPES.items()],
            "sources": catalog.PLAYBACK["sources"]}


def list_learning_paths(_ctx: ToolContext, _args: Empty) -> dict:
    return {"paths": learning.list_paths(), "phases": learning.PHASES}


QUERY_TOOLS = [
    Tool("get_project_context", "Song identity (work title, artist, composer… with what is unconfirmed), analysis status, findings, learning sessions and saved scenes. Start here.",
         ProjectInput, get_project_context),
    Tool("get_available_analyses", "Which analyses exist for this song and their status.", ProjectInput,
         get_available_analyses),
    Tool("get_analysis_catalog", "Every analyzer: question, inputs, dependencies, algorithm, limits, visualizations.",
         Empty, get_analysis_catalog),
    Tool("get_stems", "Separated audio stems with level and warnings.", ProjectInput, get_stems),
    Tool("get_musical_voices", "Voices inside each track (separated by pitch continuity).", VoicePairsInput,
         get_musical_voices),
    Tool("get_musical_roles", "Estimated musical function and colour family of each track, plus the taxonomy.",
         ProjectInput, get_musical_roles),
    Tool("get_sections", "Sections with bars, level and active layers.", ProjectInput, get_sections),
    Tool("get_chords", "Chord candidates with degree, inversion and alternatives.", Paged, get_chord_progression),
    Tool("get_patterns", "Rhythmic patterns per layer in a range: grid, repetition, microtiming.", RangeInput,
         get_patterns),
    Tool("get_motifs", "Recurring motifs and their occurrences.", Paged, get_motifs),
    Tool("get_events", "Entries, exits, section and texture changes.", Paged, get_events),
    Tool("get_audio_features", "Level, brightness and band curves in a range (≤120 points).", RangeInput,
         get_audio_features),
    Tool("get_learning_session", "Steps, progress and answers of a learning session.", SessionInput,
         get_learning_session),
    Tool("get_analysis_evidence", "Full record behind an evidence id (chord, event, section, motif or finding).",
         EvidenceQuery, get_analysis_evidence),
    Tool("analyze_dimension", "Run one analyzer (see get_analysis_catalog) on a region, at a chosen depth.",
         DimensionInput, analyze_dimension),
    Tool("analyze_region", "Several dimensions of one region at once.", RegionAnalysisInput, analyze_region),
    Tool("analyze_layer_relationships", "Overlap, alternation, complementarity and prominence of layers.",
         OptionalRange, _region_tool("layers")),
    Tool("analyze_voice_relationships", "Parallel, similar, contrary and oblique motion, crossings and independence.",
         VoicePairsInput, analyze_voice_relationships),
    Tool("analyze_harmony", "Common tones, pedals, harmonic rhythm, candidate modes and ambiguity.", OptionalRange,
         _region_tool("harmony")),
    Tool("analyze_rhythm", "Patterns, accents, microtiming, bass–drums interaction and cross-rhythms.",
         OptionalRange, _region_tool("rhythm", "summary")),
    Tool("analyze_motifs", "Motif occurrences and how each one is transformed.", SimilarInput, analyze_motifs),
    Tool("analyze_sonority", "Spectral, envelope and stereo measurements of a sound, plus labelled hypotheses.",
         SonorityInput, analyze_sonority),
    Tool("analyze_register", "Pitch register per track and spectral occupation per stem, with masking candidates.",
         OptionalRange, _region_tool("register")),
    Tool("analyze_density", "Active layers per bar and density valleys.", OptionalRange, _region_tool("layers",
                                                                                                       "summary")),
    Tool("analyze_transitions", "Before, during and after each change of idea.", TransitionsInput,
         analyze_transitions),
    Tool("analyze_development", "What stays, appears, disappears or transforms between regions.", RegionsInput,
         analyze_development),
    Tool("compare_regions", "Compare two regions across layers, harmony, register, rhythm, dynamics and sonority.",
         CompareRegionsInput, compare_regions),
    Tool("compare_tracks", "How two tracks share time, register, spectrum and motion.", CompareTracksInput,
         compare_tracks),
    Tool("find_similar_patterns", "Occurrences of a motif and their transformations.", SimilarInput,
         find_similar_patterns),
    Tool("find_musical_events", "Events, transitions, silences and energy peaks in a range.", EventsQuery,
         find_musical_events),
    Tool("identify_learning_opportunities", "Which learning paths have material in this song and why.",
         ProjectInput, identify_learning_opportunities),
    Tool("list_experiment_types", "Experiment types, their parameters and playback sources.", Empty,
         list_experiment_types),
    Tool("list_learning_paths", "Predefined learning paths A–J with their steps.", Empty, list_learning_paths),
]
