"""MIDI, JSON, Markdown and ZIP exports. No absolute paths, and audio only when asked."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from musiclens_engine import SCHEMA_VERSION
from musiclens_engine.midi_io import write_midi
from musiclens_engine.types import Note
from sqlalchemy import select

from ..models import Annotation, Exercise, now
from . import storage
from .analysis import audible_tracks, format_time, section_profile
from .library import ROLE_LABELS, Song

GM_BY_STEM = {"stem:bass": 33, "stem:vocals": 54, "stem:other": 4, "stem:guitar": 27, "stem:piano": 0}


def file_stem(title: str) -> str:
    return re.sub(r"[^\w\- ]+", "", title).strip()[:80] or "musiclens"


def export_midi(song: Song, target: Path, track_keys: list[str] | None = None) -> dict:
    """Write the active transcription of each track, unquantised."""
    tracks = []
    for track in song.tracks():
        if not track["activeSource"] or (track_keys and track["key"] not in track_keys):
            continue
        notes = [Note(n["start"], n["end"], n["pitch"], n["velocity"]) for n in song.notes(track)]
        program = int(track["key"].split(":")[-1]) if track["source"] == "yourmt3" else GM_BY_STEM.get(track["key"], 0)
        tracks.append((track["label"], program, track["isDrum"], notes))
    if not tracks:
        raise ValueError("No hay notas que exportar.")
    beat_map = song.beat_map()
    reliable = bool(beat_map["pulse"] and beat_map["pulse"]["clear"])
    beats = [beat["time"] for beat in song.beats()] if reliable else []
    return {"tempoMap": write_midi(target, tracks, beats), "tracks": len(tracks)}


def export_json(song: Song) -> dict:
    project, run = song.project, song.run
    annotations = song.session.scalars(select(Annotation).where(Annotation.project_id == project.id))
    return {
        "schema": "MusicLensProject",
        "schemaVersion": SCHEMA_VERSION,
        "exportedAt": now(),
        "timeUnit": "seconds",
        "project": {
            "id": project.id,
            "title": project.title,
            "artist": project.artist,
            "tags": project.tags,
            "duration": project.duration,
            "sourceType": project.source_type,
            "audioSha256": project.audio_sha256,
        },
        "run": {"id": run.id, "profile": run.profile, "stages": run.stages, "manifest": run.manifest} if run else None,
        "beatMap": song.beat_map(),
        "beats": song.beats(),
        "key": song.artifact("key"),
        "chords": song.chords(),
        "sections": song.sections(),
        "events": song.events(),
        "motifs": song.motifs(),
        "tracks": [{**track, "notes": song.notes(track) if track["activeSource"] else []} for track in song.tracks()],
        "annotations": [
            {"id": a.id, "start": a.start, "end": a.end, "trackKey": a.track_key, "body": a.body, "author": a.author}
            for a in annotations
        ],
        "corrections": [{"kind": c.kind, "payload": c.payload, "createdAt": c.created_at} for c in song.corrections],
    }


def export_markdown(song: Song) -> str:
    project, beat_map, key = song.project, song.beat_map(), song.artifact("key", {}).get("global") or {}
    tempo, pulse = beat_map["tempo"], beat_map["pulse"] or {}
    lines = [
        f"# {project.title}",
        "",
        f"{project.artist or 'Artista sin indicar'} · {format_time(project.duration or 0)}",
        "",
        "> Los tiempos se miden sobre el audio original. Las notas y los acordes son inferencias de modelos, no la partitura.",
        "",
        "## Mapa general",
        "",
    ]
    if tempo and pulse.get("clear"):
        steady = "estable" if tempo["stable"] else f"variable, {tempo['min']}–{tempo['max']}"
        lines.append(f"- Tempo: {tempo['median']} pulsos por minuto ({steady}).")
    else:
        lines.append(f"- Tempo: sin pulso fiable. {pulse.get('reason') or ''}".rstrip())
    for region in beat_map["meterRegions"]:
        lines.append(f"- Compás desde {format_time(region['start'])}: {region['numerator']} pulsos por compás.")
    if key.get("label"):
        others = ", ".join(c["label"] for c in key["candidates"][1:])
        lines.append(
            f"- Centro tonal candidato: {key['label']}{' (ambiguo)' if key['ambiguous'] else ''}. Alternativas: {others}."
        )
    lines += ["", "## Secciones", "", "| Sección | Rango | Compases | Capas activas | Nivel |", "|---|---|---|---|---|"]
    for section in section_profile(song):
        bars = f"{section['bars']['from']}–{section['bars']['to']}" if section["bars"] else "—"
        layers = ", ".join(t["label"] for t in section["activeTracks"]) or "—"
        note = f" ({section['interpretation']})" if section.get("interpretation") else ""
        lines.append(
            f"| {section['label']}{note} | {format_time(section['start'])}–{format_time(section['end'])} | {bars} | {layers} | {section['loudnessDb']} dB |"
        )
    lines += ["", "## Acordes", "", "| Inicio | Acorde | Grado | Alternativas |", "|---|---|---|---|"]
    for chord in song.chords():
        alternatives = ", ".join(a["label"] for a in chord["alternatives"])
        mark = " (corregido)" if chord.get("corrected") else ""
        lines.append(
            f"| {format_time(chord['start'])} | {chord['label']}{mark} | {chord.get('numeral') or '—'} | {alternatives or '—'} |"
        )
    lines += ["", "## Capas", ""]
    for track in audible_tracks(song):
        roles = ", ".join(ROLE_LABELS.get(r["role"], r["role"]) for r in track["roles"]) or "función sin determinar"
        lines.append(f"- **{track['label']}** ({track['source']}): {roles}.")
        lines += [f"  - {warning}" for warning in track["warnings"]]
    lines += ["", "## Eventos", ""]
    lines += [f"- {format_time(e['time'])} · {e['description']} · `{e['id']}`" for e in song.events()]
    annotations = list(
        song.session.scalars(select(Annotation).where(Annotation.project_id == project.id).order_by(Annotation.start))
    )
    if annotations:
        lines += ["", "## Notas propias", ""]
        lines += [f"- {format_time(a.start)} · {a.body}" for a in annotations]
    lines += ["", "## Procedencia y limitaciones", ""]
    for model in song.run.manifest.get("models", []) if song.run else []:
        lines.append(
            f"- {model['name']} {model['version']} ({model['stage']}, {model.get('device', '—')}, {model.get('seconds', '—')} s)"
        )
        lines += [f"  - {limitation}" for limitation in model["limitations"]]
    return "\n".join(lines) + "\n"


def export_zip(song: Song, target: Path, include_audio: bool) -> None:
    """Portable copy of the project. Audio is left out unless the user includes it."""
    folder = storage.project_folder(song.project.id)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("project.json", json.dumps(export_json(song), ensure_ascii=False, indent=1))
        archive.writestr("informe.md", export_markdown(song))
        if any(track["activeSource"] for track in song.tracks()):
            midi = target.with_suffix(".mid")
            export_midi(song, midi)
            archive.write(midi, "transcripcion.mid")
            midi.unlink()
        for exercise in song.session.scalars(select(Exercise).where(Exercise.project_id == song.project.id)):
            archive.writestr(f"ejercicios/{exercise.id}.json", json.dumps(exercise.spec, ensure_ascii=False, indent=1))
        if include_audio:
            archive.write(folder / song.project.original_file, f"audio/{song.project.original_file}")
            for track in song.session.scalars(_audio_tracks(song)):
                archive.write(storage.audio_path(song.project, track.audio_path), f"audio/{file_stem(track.label)}.wav")


def _audio_tracks(song: Song):
    from ..models import Track

    return select(Track).where(Track.run_id == song.run_id, Track.audio_path.is_not(None), Track.key != "original")
