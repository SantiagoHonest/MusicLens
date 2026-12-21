"""Analyzers for native projects. They read the snapshot of the revision the active analysis describes, so what
they say about the instrument and what the audio/notes analysis says are about the same moment."""

from __future__ import annotations

import json

from musiclens_engine import native_analysis
from sqlalchemy import select

from ..connect import ingest
from ..models import NativeEvent, NativeProject, NativeRevision
from ..services import storage
from ..services.library import Song
from .analyzers import Analyzer, AnalyzerError, require_analysis, track_inputs

NATIVE_ONLY = "Este análisis necesita un proyecto conectado desde SynthMate."
HISTORY_LIMIT = 60


def native_context(song: Song) -> dict:
    """Timeline, snapshot and manifest of the analysed revision (the latest one if it is not stored)."""
    if song.project.source_type != "synthmate":
        raise AnalyzerError(NATIVE_ONLY)
    require_analysis(song)
    item = song.session.scalar(select(NativeProject).where(NativeProject.project_id == song.project.id))
    frozen = storage.cache_folder(song.project.audio_sha256) / "native.json"
    if item is None or not frozen.is_file():
        raise AnalyzerError("Falta la línea temporal nativa de este análisis. Vuelve a analizar el proyecto.")
    timeline = json.loads(frozen.read_text())
    snapshot = ingest.revision_snapshot(song.session, item.id, timeline["revision"])
    if snapshot is None:
        raise AnalyzerError("La revisión analizada ya no está en el historial. Vuelve a analizar el proyecto.")
    return {"item": item, "timeline": timeline, "snapshot": snapshot, "manifest": ingest.latest_manifest(song.session)}


def run_layer_ecology(song: Song, params: dict) -> dict:
    context = native_context(song)
    estimated = {track["key"]: track["functions"] for track in song.tracks()}
    return native_analysis.layer_ecology(context["snapshot"], context["timeline"], estimated)


def run_loop_evolution(song: Song, params: dict) -> dict:
    context = native_context(song)
    rows = song.session.scalars(
        select(NativeEvent.payload).where(NativeEvent.kind == "loop").order_by(NativeEvent.id.desc()).limit(2000))
    return native_analysis.loop_evolution(context["snapshot"], list(rows))


def run_scene_architecture(song: Song, params: dict) -> dict:
    context = native_context(song)
    return native_analysis.scene_architecture(context["snapshot"], context["timeline"])


def run_synth_anatomy(song: Song, params: dict) -> dict:
    context = native_context(song)
    layer_id = params.get("layerId") or _first_layer_with_sound(context["snapshot"])
    try:
        return native_analysis.synth_anatomy(context["snapshot"], layer_id.removeprefix("sm:"), context["manifest"])
    except ValueError as error:
        raise AnalyzerError(str(error)) from error


def _first_layer_with_sound(snapshot: dict) -> str:
    for layer in snapshot.get("layers") or []:
        if layer.get("instrumentId"):
            return layer["id"]
    raise AnalyzerError("Ninguna capa tiene un instrumento con parámetros.")


def run_composition_history(song: Song, params: dict) -> dict:
    context = native_context(song)
    rows = song.session.scalars(
        select(NativeRevision.snapshot).where(NativeRevision.native_project_row == context["item"].id,
                                              NativeRevision.scope["kind"].as_string() == "project")
        .order_by(NativeRevision.revision.desc()).limit(HISTORY_LIMIT))
    summaries = [native_analysis.revision_summary(snapshot) for snapshot in rows]
    history = native_analysis.composition_history(summaries)
    if len(summaries) < 2:
        # One revision is a real state, not a failure: an empty history with the reason shown.
        history["limitations"] = ["Hace falta más de una revisión para ver la historia. Sigue componiendo con la sesión abierta."]
    return history


def song_outline(song: Song) -> dict:
    """The same measurements for any analysed song, native or audio."""
    require_analysis(song)
    tracks = []
    total_notes = 0
    for track in track_inputs(song):
        pitches = [note["pitch"] for note in track["notes"]]
        total_notes += len(pitches)
        tracks.append({"family": track["family"], "pitchRange": [min(pitches), max(pitches)] if pitches else None})
    tempo = (song.beat_map().get("tempo") or {}).get("median")
    duration = song.project.duration or 1
    return {"tempo": tempo, "key": (song.artifact("key", {}).get("global") or {}).get("label"), "tracks": tracks,
            "sections": song.sections(), "notesPerSecond": round(total_notes / duration, 2)}


def run_reference_bridge(song: Song, params: dict) -> dict:
    if song.project.source_type != "synthmate":
        raise AnalyzerError(NATIVE_ONLY)
    reference_id = params.get("referenceId")
    if not reference_id:
        raise AnalyzerError("Elige una canción de referencia ya analizada (referenceId).")
    reference = Song(song.session, reference_id)
    if reference.project is None:
        raise AnalyzerError("La canción de referencia no existe.")
    result = native_analysis.reference_bridge(song_outline(song), song_outline(reference))
    result["referenceTitle"] = reference.project.title
    return result


NATIVE = ("snapshot", "native-timeline")
LIMIT_SNAPSHOT = "Solo lo que SynthMate envía: lo no exportado aparece en «unsupported»."

NATIVE_ANALYZERS = (
    Analyzer("layer-ecology", "native", "¿Qué nicho ocupa cada capa y con quién lo comparte?",
             (*NATIVE, "functions"), "Función configurada frente a la estimada, registro tocado (p5–p95), presencia "
             "y solapes de registro y tiempo", ("layers", "findings"), (LIMIT_SNAPSHOT,), ("layer-ecology",), "1",
             dependencies=("transcription",), actions=("solo", "audition_layer"), run=run_layer_ecology),
    Analyzer("loop-evolution", "native", "¿Cómo cambió cada loop desde que se grabó?", (*NATIVE, "events"),
             "Contenido original frente al efectivo, overdubs, transformaciones y apariciones",
             ("loops", "findings"), ("El snapshot solo guarda la versión actual de cada variación",),
             ("loop-evolution",), "1", actions=("audition_loop",), run=run_loop_evolution),
    Analyzer("scene-architecture", "native", "¿Cómo se organizan las escenas y cuáles sonaron?", NATIVE,
             "Orden de escenas, capas que entran y salen y escenas presentes en las instancias tocadas",
             ("scenes", "played", "findings"), (LIMIT_SNAPSHOT,), ("scene-architecture", "composition-blueprint"),
             "1", actions=("audition_scene",), run=run_scene_architecture),
    Analyzer("synth-anatomy", "native", "¿Cómo está construido el sonido de una capa?", (*NATIVE, "manifest"),
             "Parámetros del instrumento agrupados y explicados con el manifiesto de SynthMate",
             ("groups", "blocks", "effects", "findings"), ("La frecuencia de los operadores FM no se exporta",),
             ("synth-anatomy",), "1", parameters={"layerId": "Capa (id de SynthMate o clave sm:…)"},
             actions=("audition_patch",), run=run_synth_anatomy),
    Analyzer("composition-history", "native", "¿Qué camino siguió la composición?", ("revisions",),
             "Diferencias entre revisiones consecutivas del proyecto", ("revisions", "steps", "findings"),
             ("Solo las revisiones guardadas (las últimas 60)",), ("composition-history",), "1", cacheable=False,
             run=run_composition_history),
    Analyzer("reference-bridge", "native", "¿En qué se parece y en qué no a una referencia?",
             ("analysis", "reference-analysis"), "Mismas medidas en las dos piezas: familias, registros, tempo y forma",
             ("families", "findings"), ("La referencia se analiza desde audio",), ("reference-bridge",), "1",
             parameters={"referenceId": "Proyecto de referencia"}, cacheable=False, run=run_reference_bridge),
)
