"""Analysis results, audio and user corrections of one project."""

from __future__ import annotations

import threading

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from musiclens_engine import audio, midi_io
from musiclens_engine.evaluate import compare_notes
from musiclens_engine.types import Note
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_session
from ..models import Correction, Track
from ..schemas import (
    CORRECTION_MODELS,
    BeatMapOut,
    CompareOut,
    CompareRequest,
    CorrectionRequest,
    CorrectionState,
    EventOut,
    FeaturesOut,
    HarmonyOut,
    MotifOut,
    NoteOut,
    RegionFactsOut,
    RhythmOut,
    SectionOut,
    TrackOut,
)
from ..services import analysis, storage
from ..services.library import Song

router = APIRouter(tags=["results"])
RATES = (0.5, 0.6, 0.75, 0.9)
MAX_NOTES = 20000
_render_lock = threading.Lock()


def get_song(project_id: str, session: Session = Depends(get_session)) -> Song:
    return Song(session, project_id)


@router.get("/projects/{project_id}/manifest")
def get_manifest(song: Song = Depends(get_song)) -> dict:
    run = song.run
    if run is None:
        return {"run": None}
    return {
        "run": {
            "id": run.id,
            "profile": run.profile,
            "status": run.status,
            "createdAt": run.created_at,
            "finishedAt": run.finished_at,
        },
        "stages": run.stages,
        "models": run.manifest.get("models", []),
        "audio": song.artifact("audio"),
        "summary": song.artifact("summary"),
        "separation": song.artifact("separation"),
    }


@router.get("/projects/{project_id}/tracks")
def get_tracks(song: Song = Depends(get_song)) -> list[TrackOut]:
    return song.tracks()


@router.get("/projects/{project_id}/notes")
def get_notes(
    track: str = Query(max_length=80),
    start: float = Query(0, ge=0),
    end: float | None = Query(None, gt=0),
    source: str | None = Query(None, max_length=40),
    song: Song = Depends(get_song),
) -> list[NoteOut]:
    if end is not None and end <= start:
        raise HTTPException(422, "El final del rango debe ser posterior al inicio.")
    return song.notes(song.track(track), start, end, source)[:MAX_NOTES]


@router.get("/projects/{project_id}/beats")
def get_beats(song: Song = Depends(get_song)) -> BeatMapOut:
    return {"beats": song.beats(), **song.beat_map()}


@router.get("/projects/{project_id}/chords")
def get_chords(song: Song = Depends(get_song)) -> HarmonyOut:
    key = song.artifact("key", {})
    return {"chords": analysis.chords_with_motion(song), "key": key.get("global"), "localKeys": key.get("local", [])}


@router.get("/projects/{project_id}/sections")
def get_sections(song: Song = Depends(get_song)) -> list[SectionOut]:
    return analysis.section_profile(song)


@router.get("/projects/{project_id}/events")
def get_events(song: Song = Depends(get_song)) -> list[EventOut]:
    return song.events()


@router.get("/projects/{project_id}/motifs")
def get_motifs(song: Song = Depends(get_song)) -> list[MotifOut]:
    return song.motifs()


@router.get("/projects/{project_id}/features")
def get_features(
    start: float = Query(0, ge=0),
    end: float | None = Query(None, gt=0),
    points: int = Query(400, ge=10, le=2000),
    song: Song = Depends(get_song),
) -> FeaturesOut:
    limit = min(end or song.project.duration or 0, song.project.duration or 0)
    if limit <= start:
        raise HTTPException(422, "El rango está fuera de la canción.")
    return analysis.feature_series(song, start, limit, points)


@router.get("/projects/{project_id}/rhythm")
def get_rhythm(start: float = Query(0, ge=0), end: float = Query(gt=0), song: Song = Depends(get_song)) -> RhythmOut:
    if end <= start:
        raise HTTPException(422, "El final del rango debe ser posterior al inicio.")
    return analysis.rhythm_reading(song, start, end)


@router.get("/projects/{project_id}/questions")
def get_questions(song: Song = Depends(get_song)) -> list[str]:
    return analysis.suggested_questions(song)


@router.get("/projects/{project_id}/region")
def get_region(start: float = Query(ge=0), end: float = Query(gt=0), song: Song = Depends(get_song)) -> RegionFactsOut:
    """Measured description of a range: progression, layers, texture and motifs."""
    if end <= start:
        raise HTTPException(422, "El final del rango debe ser posterior al inicio.")
    return analysis.describe_region(song, start, end)


@router.post("/compare")
def compare(request: CompareRequest, session: Session = Depends(get_session)) -> CompareOut:
    song = Song(session, request.projectId)
    return analysis.compare_ranges(song, (request.a.start, request.a.end), (request.b.start, request.b.end))


# --- Audio ------------------------------------------------------------------------------


def _stored_track(song: Song, key: str) -> Track:
    track = song.session.scalar(select(Track).where(Track.run_id == song.run_id, Track.key == key))
    if track is None or track.audio_path is None:
        raise HTTPException(404, "Esta pista no tiene audio aislado.")
    return track


@router.get("/projects/{project_id}/audio/{track_key}")
def get_audio(track_key: str, rate: float = Query(1.0), song: Song = Depends(get_song)) -> FileResponse:
    """PCM WAV with HTTP Range. `rate` serves a slower copy that keeps the pitch."""
    path = storage.audio_path(song.project, _stored_track(song, track_key).audio_path)
    if rate != 1.0:
        if rate not in RATES:
            raise HTTPException(422, f"Velocidades disponibles: {', '.join(map(str, RATES))}.")
        variant = path.with_name(f"{path.stem}.x{int(rate * 100)}.wav")
        with _render_lock:
            if not variant.exists():
                audio.render_tempo_variant(path, variant, rate)
        path = variant
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, max-age=0"})


@router.get("/projects/{project_id}/peaks/{track_key}")
def get_peaks(track_key: str, song: Song = Depends(get_song)) -> FileResponse:
    path = storage.audio_path(song.project, _stored_track(song, track_key).audio_path)
    peaks = path.with_name("original.peaks.json") if track_key == "original" else path.with_suffix(".peaks.json")
    if not peaks.is_file():
        raise HTTPException(404, "La forma de onda todavía no está lista.")
    return FileResponse(peaks, media_type="application/json")


# --- Corrections ------------------------------------------------------------------------


def _correction_state(session: Session, project_id: str) -> CorrectionState:
    rows = list(session.scalars(select(Correction.undone).where(Correction.project_id == project_id)))
    return CorrectionState(active=rows.count(False), canUndo=False in rows, canRedo=True in rows)


@router.get("/projects/{project_id}/corrections")
def get_corrections(song: Song = Depends(get_song)) -> CorrectionState:
    return _correction_state(song.session, song.project.id)


@router.post("/projects/{project_id}/corrections", status_code=201)
def add_correction(request: CorrectionRequest, song: Song = Depends(get_song)) -> CorrectionState:
    model = CORRECTION_MODELS.get(request.kind)
    if model is None:
        raise HTTPException(422, "Tipo de corrección desconocido.")
    try:
        payload = model.model_validate(request.payload).model_dump(exclude_none=True)
    except ValidationError as error:
        raise HTTPException(422, "; ".join(e["msg"] for e in error.errors())) from error
    if "trackKey" in payload:
        song.track(payload["trackKey"])
    session, project_id = song.session, song.project.id
    # A new edit after undoing starts a new branch, as in any editor.
    for undone in session.scalars(
        select(Correction).where(Correction.project_id == project_id, Correction.undone.is_(True))
    ):
        session.delete(undone)
    session.add(Correction(project_id=project_id, kind=request.kind, payload=payload))
    session.flush()
    return _correction_state(session, project_id)


@router.post("/projects/{project_id}/corrections/{direction}")
def move_in_history(direction: str, song: Song = Depends(get_song)) -> CorrectionState:
    if direction not in ("undo", "redo"):
        raise HTTPException(404, "Acción desconocida.")
    undoing = direction == "undo"
    query = select(Correction).where(Correction.project_id == song.project.id, Correction.undone.is_(not undoing))
    target = song.session.scalar(query.order_by(Correction.id.desc() if undoing else Correction.id).limit(1))
    if target is None:
        raise HTTPException(409, "No hay nada que deshacer." if undoing else "No hay nada que rehacer.")
    target.undone = undoing
    song.session.flush()
    return _correction_state(song.session, song.project.id)


# --- Reference MIDI ---------------------------------------------------------------------


@router.put("/projects/{project_id}/reference", status_code=201)
def upload_reference(file: UploadFile = File(), song: Song = Depends(get_song)) -> dict:
    """Store a reference MIDI used only to check the transcription."""
    content = file.file.read(5_000_001)
    if len(content) > 5_000_000:
        raise HTTPException(413, "El MIDI de referencia supera los 5 MB.")
    target = storage.project_folder(song.project.id) / "reference.mid"
    partial = target.with_suffix(".partial.mid")
    partial.write_bytes(content)
    try:
        data = midi_io.read_midi(partial)
    except ValueError as error:
        partial.unlink()
        raise HTTPException(422, str(error)) from error
    partial.replace(target)
    return {"tracks": _reference_tracks(data)}


def _reference_tracks(data: dict) -> list[dict]:
    return [
        {"key": t["key"], "name": t["name"], "notes": len(t["notes"]), "isDrum": t["isDrum"]} for t in data["tracks"]
    ]


@router.get("/projects/{project_id}/reference/evaluation")
def evaluate_reference(
    track: str = Query(max_length=80),
    reference: str = Query("all", max_length=40),
    toleranceMs: int = Query(50, ge=10, le=500),
    offsetSec: float = Query(0, ge=-60, le=60),
    song: Song = Depends(get_song),
) -> dict:
    """Precision, recall and F1 of each stored transcription of a track against the reference."""
    path = storage.project_folder(song.project.id) / "reference.mid"
    if not path.exists():
        raise HTTPException(404, "Esta canción no tiene MIDI de referencia.")
    data = midi_io.read_midi(path)
    chosen = [t for t in data["tracks"] if (reference == "all" and not t["isDrum"]) or t["key"] == reference]
    expected = [Note(n.start + offsetSec, n.end + offsetSec, n.pitch) for t in chosen for n in t["notes"]]
    if not expected:
        raise HTTPException(422, "La pista de referencia elegida no tiene notas.")
    found = song.track(track)
    results = {}
    for source in found["noteSources"]:
        estimated = [Note(n["start"], n["end"], n["pitch"]) for n in song.notes(found, source=source)]
        results[source] = compare_notes(expected, estimated, toleranceMs / 1000)
    return {"referenceTracks": _reference_tracks(data), "track": track, "results": results}
