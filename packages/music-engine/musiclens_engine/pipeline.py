"""Analysis pipeline. Each stage reports progress, can be cached and publishes partial results."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import numpy as np

from . import ENGINE_VERSION, activity, audio, harmony, midi_io, motifs, rhythm, roles, structure
from .adapters.base import AdapterError, ModelAdapter
from .compare import spectral_changes
from .features import FRAME_SECONDS, detect_onsets, extract_features, find_silences, rms_curve
from .synth import SAMPLE_RATE as SYNTH_RATE
from .synth import mix, render_notes, timbre_for_program
from .transcription import clean_transcription
from .types import Beat, Event, Note, Section, TrackResult

log = logging.getLogger("musiclens.pipeline")

STAGES = ("decode", "features", "beats", "separation", "transcription", "harmony", "structure", "motifs", "summary")
PROFILES = {
    "light": {"separation": [], "transcribe_stems": False, "mix_model": "basic-pitch"},
    "standard": {"separation": ["demucs"], "transcribe_stems": True, "mix_model": "yourmt3"},
    "deep": {
        "separation": ["demucs", "demucs-6s"],
        "transcribe_stems": True,
        "mix_model": "yourmt3",
        "shifts": 2,
        "mix_alternative": "basic-pitch",
    },
}
STEM_LABELS = {
    "drums": "Batería",
    "bass": "Bajo",
    "vocals": "Voz",
    "other": "Otros",
    "guitar": "Guitarra (experimental)",
    "piano": "Piano (experimental)",
}
# Frequency limits keep Basic Pitch from reporting bleed outside each instrument's range.
STEM_TRANSCRIPTION = {
    "bass": {"minimumFrequency": 30, "maximumFrequency": 420},
    "other": {"minimumFrequency": 40},
    "vocals": {"minimumFrequency": 75, "maximumFrequency": 1200},
    "guitar": {"minimumFrequency": 75},
    "piano": {},
}
MIN_TRACK_NOTES = 4


class Sink(Protocol):
    """Receives progress and partial results. The API implements it on top of SQLite."""

    def stage(self, name: str, status: str, progress: float = 0.0, message: str | None = None) -> None: ...
    def result(self, name: str, payload: dict) -> None: ...


@dataclass
class State:
    duration: float = 0.0
    features: dict | None = None
    onsets: np.ndarray = field(default_factory=lambda: np.array([]))
    beats: list[Beat] = field(default_factory=list)
    beat_map: dict = field(default_factory=dict)
    tracks: dict[str, TrackResult] = field(default_factory=dict)
    activity: dict[str, dict] = field(default_factory=dict)
    chords: list = field(default_factory=list)
    sections: list = field(default_factory=list)
    motifs: list[dict] = field(default_factory=list)
    key: dict = field(default_factory=dict)
    manifest: list[dict] = field(default_factory=list)
    midi_beats: dict | None = None
    # Native projects: the instrument's own scenes as they were played (seconds), used instead of inferred sections.
    native_sections: list[dict] = field(default_factory=list)


class Pipeline:
    def __init__(
        self,
        cache_dir: Path,
        adapters: dict[str, ModelAdapter],
        profile: str,
        sink: Sink,
        recompute: set[str] | None = None,
        low_memory: bool = False,
    ):
        self.cache = cache_dir
        self.adapters = adapters
        self.profile = PROFILES[profile]
        self.sink = sink
        self.recompute = recompute or set()
        self.low_memory = low_memory
        self.state = State()
        self.cache.mkdir(parents=True, exist_ok=True)

    @property
    def work_wav(self) -> Path:
        return self.cache / "work.wav"

    def run(self, source: Path, is_midi: bool = False, kind: str | None = None) -> State:
        """`kind`: audio | midi | native (a `native.json` timeline built by `musiclens_engine.native`)."""
        kind = kind or ("midi" if is_midi else "audio")
        decoders = {"audio": self._decode, "midi": self._render_midi, "native": self._decode_native}
        symbolic = kind in ("midi", "native")
        stages = {
            "decode": lambda: decoders[kind](source),
            "features": self._features,
            "beats": self._beats,
            "separation": self._skip_native if kind == "native" else self._skip if symbolic else self._separation,
            "transcription": self._skip_native if kind == "native" else self._skip if symbolic else self._transcription,
            "harmony": self._harmony,
            "structure": self._structure,
            "motifs": self._motifs,
            "summary": self._summary,
        }
        for name in STAGES:
            self.sink.stage(name, "running")
            started = time.time()
            payload, warning = stages[name]()
            if payload is None:
                self.sink.stage(name, "skipped", 1.0, warning)
                continue
            self.sink.result(name, payload)
            self.sink.stage(name, "degraded" if warning else "succeeded", 1.0, warning)
            log.info("stage %s finished in %.1f s", name, time.time() - started)
        return self.state

    def _skip(self):
        return None, "No hace falta: las notas proceden del archivo MIDI."

    def _skip_native(self):
        return None, "No hace falta: SynthMate envía cada capa y sus notas reales."

    # --- Model execution with cache ---------------------------------------------------

    def _run_model(
        self, model_id: str, stage: str, request: dict, parameters: dict, output_dir: Path | None = None
    ) -> dict:
        """Run a model unless the same version and parameters already ran on this audio."""
        adapter = self.adapters[model_id]
        weights = adapter.info.weights
        identity = json.dumps(
            [model_id, adapter.info.version, weights.sha256 if weights else "", parameters], sort_keys=True
        )
        key = hashlib.sha256(identity.encode()).hexdigest()[:16]
        cached = self.cache / f"{model_id}-{key}.json"
        if cached.exists() and stage not in self.recompute:
            stored = json.loads(cached.read_text())
            self.state.manifest.append({**stored["manifest"], "cached": True})
            return stored["result"]
        result = adapter.run(request, lambda progress: self.sink.stage(stage, "running", progress))
        manifest = {
            **adapter.manifest(parameters),
            "stage": stage,
            "engine": ENGINE_VERSION,
            "warnings": result.get("warnings", []),
        }
        audio.write_json_atomic(cached, {"result": result, "manifest": manifest})
        self.state.manifest.append({**manifest, "cached": False})
        return result

    # --- Stages -----------------------------------------------------------------------

    def _decode(self, source: Path):
        info_path = self.cache / "decode.json"
        if self.work_wav.exists() and info_path.exists():
            info = json.loads(info_path.read_text())
        else:
            info = {"original": audio.probe(source), **audio.decode(source, self.work_wav)}
            audio.write_peaks(self.work_wav, self.cache / "original.peaks.json")
            audio.write_json_atomic(info_path, info)
        self.state.duration = info["duration"]
        self._add_track(TrackResult("original", "audio", "Original", "original", audio_path="work.wav"))
        return {"info": info, "tracks": [self.state.tracks["original"]]}, None

    def _render_midi(self, source: Path):
        """A MIDI project has exact notes; its audio is a clearly labelled local rendering."""
        data = midi_io.read_midi(source)
        self.state.duration = data["duration"] + 1.0
        self.state.midi_beats = data
        layers = []
        for item in data["tracks"]:
            timbre = timbre_for_program(item["program"], item["isDrum"])
            layers.append(render_notes(item["notes"], timbre, self.state.duration))
            self._add_track(
                TrackResult(
                    item["key"],
                    "midi",
                    item["name"],
                    "midi-file",
                    instrument=item["instrument"],
                    notes=item["notes"],
                    is_drum=item["isDrum"],
                )
            )
        signal, _ = mix(layers)
        import soundfile as sf

        sf.write(str(self.work_wav), np.column_stack([signal, signal]), SYNTH_RATE, subtype="PCM_16")
        audio.write_peaks(self.work_wav, self.cache / "original.peaks.json")
        warning = "Audio sintetizado a partir del MIDI. No es una grabación."
        self._add_track(
            TrackResult(
                "original", "audio", "Reconstrucción MIDI", "midi-file", audio_path="work.wav", warnings=[warning]
            )
        )
        info = {
            "duration": self.state.duration,
            "sampleRate": SYNTH_RATE,
            "channels": 2,
            "synthesised": True,
            "timeSignatures": data["timeSignatures"],
        }
        return {"info": info, "tracks": list(self.state.tracks.values())}, None

    def _decode_native(self, source: Path):
        """A native project: exact notes per layer, real audio when the instrument sent it, a labelled synth otherwise."""
        timeline = json.loads(source.read_text())
        self.state.duration = timeline["duration"]
        self.state.midi_beats = {"beats": timeline["beats"], "downbeats": timeline["downbeats"], "source": "synthmate"}
        self.state.native_sections = timeline["sections"]
        layers, warnings = [], list(timeline["assumptions"])
        for item in timeline["tracks"]:
            notes = [Note(n["start"], n["end"], n["pitch"], n.get("velocity")) for n in item["notes"]]
            stem = self._native_stem(item)
            if not stem and notes:
                layers.append(render_notes(notes, item["timbre"], self.state.duration))
            self._add_track(
                TrackResult(
                    item["key"], "hybrid" if stem and notes else "audio" if stem else "midi", item["name"], "synthmate",
                    instrument=item.get("preset") or item.get("instrumentId"), audio_path=stem, notes=notes,
                    is_drum=item["isDrum"],
                )
            )
        master = timeline.get("master")
        if master:
            info = {"original": audio.probe(Path(master["path"])), **audio.decode(Path(master["path"]), self.work_wav)}
            label, original_warnings = "Audio de SynthMate", []
        else:
            signal = mix(layers)[0] if layers else np.zeros(int(self.state.duration * SYNTH_RATE))
            import soundfile as sf

            sf.write(str(self.work_wav), np.column_stack([signal, signal]), SYNTH_RATE, subtype="PCM_16")
            info = {"duration": self.state.duration, "sampleRate": SYNTH_RATE, "channels": 2, "synthesised": True}
            label = "Síntesis de MusicLens"
            original_warnings = ["Audio sintetizado por MusicLens a partir de las notas de SynthMate: no es su sonido."]
        audio.write_peaks(self.work_wav, self.cache / "original.peaks.json")
        self._add_track(
            TrackResult("original", "audio", label, "synthmate", audio_path="work.wav", warnings=original_warnings)
        )
        info = {**info, "native": {"revision": timeline["revision"], "ppq": timeline["ppq"],
                                   "tempoChanges": timeline["tempoChanges"], "timeSignature": timeline["timeSignature"]}}
        return {"info": info, "tracks": list(self.state.tracks.values())}, "; ".join(warnings) or None

    def _native_stem(self, item: dict) -> str | None:
        """Decode the layer's own audio into the cache, where track audio is served from."""
        asset = item.get("audio")
        if not asset:
            return None
        name = f"sm-{hashlib.sha256(item['layerId'].encode()).hexdigest()[:12]}.wav"
        target = self.cache / name
        if not target.exists():
            audio.decode(Path(asset["path"]), target)
            audio.write_peaks(target, self.cache / f"{target.stem}.peaks.json")
        return name

    def _features(self):
        target = self.cache / "features.npz"
        if target.exists() and "features" not in self.recompute:
            with np.load(target) as stored:
                self.state.features = {name: stored[name] for name in stored.files}
        else:
            self.state.features = extract_features(audio.load_mono(self.work_wav))
            temporary = self.cache / "features.partial.npz"
            np.savez_compressed(temporary, **self.state.features)
            temporary.replace(target)
        self.state.onsets = detect_onsets(self.state.features["onset"])
        return {
            "silences": find_silences(self.state.features["rms_db"]),
            "onsets": self.state.onsets.round(3).tolist(),
            "featuresPath": target.name,
        }, None

    def _beats(self):
        warning = None
        if self.state.midi_beats:
            raw = {
                "beats": self.state.midi_beats["beats"],
                "downbeats": self.state.midi_beats["downbeats"],
                "scores": [],
            }
            source = self.state.midi_beats.get("source", "midi-file")
        else:
            try:
                raw, source = self._run_model("beat-this", "beats", {"audio": str(self.work_wav)}, {}), "beat-this"
            except AdapterError as error:
                raw, source = rhythm.track_beats_fallback(self.state.features["onset"]), "librosa"
                warning = f"{error} Se usó librosa: hay pulsos, pero no compases."
        beat_map = rhythm.build_beat_map(raw, self.state.features["onset"])
        if self.state.midi_beats:
            beat_map["pulse"] = {"clear": True, "reason": None, "steadyShare": None, "score": None}
            beat_map["meterRegions"] = rhythm.infer_meter_regions(beat_map["beats"])
            for region in beat_map["meterRegions"]:
                region["source"] = source
            beat_map["tempo"] = rhythm.tempo_summary(np.asarray(raw["beats"]))
        self.state.beat_map, self.state.beats = beat_map, beat_map["beats"]
        return {**beat_map, "source": source}, warning

    def _separation(self):
        if not self.profile["separation"]:
            return None, "El perfil ligero no separa stems."
        warnings, tracks, quality = [], [], {}
        mix_rms = self.state.features["rms_db"]
        for model_id in self.profile["separation"]:
            experimental = model_id == "demucs-6s"
            parameters = {"shifts": 0 if experimental else self.profile.get("shifts", 0)}
            folder = self.cache / f"stems-{model_id}-{parameters['shifts']}"
            try:
                result = self._run_model(
                    model_id,
                    "separation",
                    {
                        "audio": str(self.work_wav),
                        "outputDir": str(folder),
                        **parameters,
                    },
                    parameters,
                )
            except AdapterError as error:
                warnings.append(str(error))
                continue
            quality[model_id] = result["reconstructionResidualDb"]
            for name, filename in result["files"].items():
                # The six-stem model only contributes the two sources the main one lacks.
                if experimental and name not in ("guitar", "piano"):
                    continue
                tracks.append(self._stem_track(name, folder / filename, model_id, mix_rms))
        if not tracks:
            return None, " ".join(warnings)
        return {"tracks": tracks, "reconstructionResidualDb": quality, "activity": dict(self.state.activity)}, " ".join(
            warnings
        ) or None

    def _stem_track(self, name: str, path: Path, model_id: str, mix_rms: np.ndarray) -> TrackResult:
        key = f"stem:{name}"
        peaks = path.with_suffix(".peaks.json")
        if not peaks.exists():
            audio.write_peaks(path, peaks)
        levels = rms_curve(audio.load_mono(path))
        self.state.activity[key] = activity.audio_activity(levels, mix_rms)
        track = TrackResult(
            key,
            "audio",
            STEM_LABELS[name],
            model_id,
            audio_path=str(path.relative_to(self.cache)),
            is_drum=name == "drums",
        )
        if self.state.activity[key]["presence"] != "present":
            track.warnings.append("Nivel muy bajo: probablemente solo contiene restos de la separación.")
        if name == "other":
            track.warnings.append("Agrupa todo lo que no es batería, bajo ni voz. No es un instrumento individual.")
        self._add_track(track)
        return track

    def _transcription(self):
        warnings: list[str] = []
        if self.profile["transcribe_stems"]:
            self._transcribe_stems(warnings)
        if self.profile["mix_model"] == "yourmt3":
            self._transcribe_mix_multitrack(warnings)
        needs_mix = self.profile.get("mix_alternative") or self.profile["mix_model"] == "basic-pitch"
        if needs_mix or not any(track.notes for track in self.state.tracks.values()):
            self._transcribe_mix_single(warnings)
        changed = [track for track in self.state.tracks.values() if track.notes]
        if not changed:
            return None, " ".join(warnings) or "No se detectaron notas."
        return {"tracks": list(self.state.tracks.values())}, " ".join(warnings) or None

    def _transcribe_stems(self, warnings: list[str]) -> None:
        items = []
        for name, limits in STEM_TRANSCRIPTION.items():
            track = self.state.tracks.get(f"stem:{name}")
            if track and self.state.activity[track.key]["presence"] == "present":
                items.append({"id": track.key, "audio": str(self.cache / track.audio_path), **limits})
        if not items:
            return
        parameters = [
            {k: v for k, v in item.items() if k != "audio"} | {"stem": Path(item["audio"]).parent.name}
            for item in items
        ]
        try:
            result = self._run_model("basic-pitch", "transcription", {"items": items}, {"items": parameters})
        except AdapterError as error:
            warnings.append(str(error))
            return
        for key, found in result["notes"].items():
            self._set_notes(self.state.tracks[key], "basic-pitch", clean_transcription(found))

    def _transcribe_mix_multitrack(self, warnings: list[str]) -> None:
        midi_path = self.cache / "yourmt3.mid"
        try:
            self._run_model(
                "yourmt3",
                "transcription",
                {
                    "audio": str(self.work_wav),
                    "midiPath": str(midi_path),
                    "batchSize": 1 if self.low_memory else 4,
                },
                {},
            )
            tracks = midi_io.read_midi(midi_path)["tracks"]
        except AdapterError as error:
            warnings.append(str(error))
            return
        except ValueError:
            warnings.append("YourMT3+ no detectó notas en la mezcla.")
            return
        for item in tracks:
            # The model gives no per-note confidence and a constant velocity, so neither is kept.
            notes = [Note(n.start, n.end, n.pitch) for n in item["notes"] if n.start < self.state.duration]
            stem = self._matching_stem(item)
            if stem:
                self._set_notes(stem, "yourmt3", notes)
            elif len(notes) >= MIN_TRACK_NOTES:
                self._add_track(
                    TrackResult(
                        f"mix:yourmt3:{item['program']}",
                        "midi",
                        f"{item['instrument']} (candidato)",
                        "yourmt3",
                        instrument=item["instrument"],
                        notes=notes,
                        warnings=[
                            "Transcripción de la mezcla: la etiqueta de instrumento es solo una candidata y no hay audio aislado."
                        ],
                    )
                )

    def _matching_stem(self, item: dict) -> TrackResult | None:
        """Drums and bass name one source in both models; any other label has no reliable stem."""
        name = "drums" if item["isDrum"] else "bass" if 32 <= item["program"] < 40 else None
        track = self.state.tracks.get(f"stem:{name}")
        return track if track and self.state.activity[track.key]["presence"] == "present" else None

    def _transcribe_mix_single(self, warnings: list[str]) -> None:
        items = [{"id": "mix", "audio": str(self.work_wav)}]
        try:
            result = self._run_model("basic-pitch", "transcription", {"items": items}, {"items": ["mix"]})
        except AdapterError as error:
            warnings.append(str(error))
            return
        self._add_track(
            TrackResult(
                "mix:basic-pitch",
                "midi",
                "Notas de la mezcla",
                "basic-pitch",
                notes=clean_transcription(result["notes"]["mix"]),
                warnings=["Basic Pitch está pensado para un instrumento: en una mezcla densa habrá errores."],
            )
        )

    def _set_notes(self, track: TrackResult, source: str, notes: list[Note]) -> None:
        """Keep every transcription; the first one becomes active and the user can switch."""
        if not notes:
            return
        track.alternatives[source] = notes
        if not track.notes:
            track.notes, track.kind = notes, "hybrid"

    def _add_track(self, track: TrackResult) -> None:
        self.state.tracks[track.key] = track
        if track.notes and track.key not in self.state.activity:
            self.state.activity[track.key] = activity.note_activity(track.notes)

    def _harmony(self):
        notes, bass_notes = harmony_notes(self.state.tracks)
        windows = harmony_windows(self.state.beats, self.state.beat_map["pulse"]["clear"], self.state.duration)
        features = self.state.features
        self.state.chords = harmony.detect_chords(windows, features["chroma"], features["rms_db"], notes, bass_notes)
        self.state.key = self._global_key()
        numerals = harmony.roman_numerals(self.state.chords, self.state.key["label"])
        return {
            "chords": self.state.chords,
            "numerals": numerals,
            "key": self.state.key,
            "localKeys": harmony.estimate_local_keys(self.state.chords, self.state.duration),
        }, None

    def _global_key(self) -> dict:
        labels = [chord.label for chord in self.state.chords if chord.label != harmony.NO_CHORD]
        profile = harmony.chord_profile(self.state.chords, 0, self.state.duration)
        return harmony.estimate_key(profile, *((labels[0], labels[-1]) if labels else ()))

    def _structure(self):
        beats = self.state.beats if self.state.beat_map["pulse"]["clear"] else []
        windows = structure.bar_windows(beats, self.state.duration)
        layers = {key: item["regions"] for key, item in self.state.activity.items() if item["presence"] == "present"}
        self.state.sections = structure.find_sections(windows, self.state.features, self.state.onsets, layers)
        if self.state.native_sections:
            self.state.sections = [
                Section(item["start"], item["end"], item["label"], "Escena de SynthMate tal como sonó")
                for item in self.state.native_sections
            ]
        return {"sections": self.state.sections, "events": self._events(), "activity": self.state.activity}, None

    def _events(self) -> list[Event]:
        events = []
        for key, item in self.state.activity.items():
            track = self.state.tracks[key]
            if item["presence"] != "present":
                continue
            evidence = {
                "trackKey": key,
                "algorithm": "hysteresis" if track.audio_path else "note-gaps",
                "thresholdDb": item["thresholdDb"],
            }
            for region in item["regions"]:
                # A layer already sounding at the start did not "enter".
                if region["start"] > 1.0:
                    events.append(Event(region["start"], "entry", f"Entra {track.label}", None, [key], evidence))
                if region["end"] < self.state.duration - 2.5:
                    events.append(Event(region["end"], "exit", f"Sale {track.label}", None, [key], evidence))
        for before, after in zip(self.state.sections[:-1], self.state.sections[1:], strict=True):
            events.append(
                Event(
                    after.start,
                    "section",
                    f"Cambio de sección: {before.label} → {after.label}",
                    None,
                    [],
                    {"algorithm": "novelty"},
                )
            )
        names = {"rms_db": "nivel", "centroid": "centroide espectral (brillo)", "band_low": "graves"}
        for change in spectral_changes(self.state.features, self.state.duration):
            direction = "Sube" if change["after"] > change["before"] else "Baja"
            events.append(
                Event(
                    change["time"],
                    "spectral",
                    f"{direction} {names[change['feature']]}: {change['before']} → {change['after']} {change['unit']}",
                    None,
                    [],
                    {"algorithm": "window-mean", **{k: change[k] for k in ("feature", "windowSec")}},
                )
            )
        return sorted(events, key=lambda event: event.time)

    def _motifs(self):
        found, track_roles = [], {}
        for key, track in self.state.tracks.items():
            if not track.notes and not track.is_drum:
                continue
            regions = self.state.activity.get(key, {}).get("regions", [])
            seconds = sum(r["end"] - r["start"] for r in regions) or self.state.duration
            track_roles[key] = roles.estimate_roles(track.notes, seconds, track.is_drum, key.split(":")[-1])
            if not track.is_drum:
                found += motifs.find_motifs(key, track.notes)
        self.state.motifs = found
        return {"motifs": found, "roles": track_roles}, None

    def _summary(self):
        state = self.state
        summary = {
            "duration": round(state.duration, 2),
            "tempo": {k: v for k, v in state.beat_map["tempo"].items() if k != "curve"}
            if state.beat_map.get("tempo")
            else None,
            "pulse": state.beat_map["pulse"],
            "meter": state.beat_map["meterRegions"],
            "key": state.key,
            "form": " ".join(section.label for section in state.sections),
            "trackCount": len(state.tracks),
            "noteCount": sum(len(track.notes) for track in state.tracks.values()),
            "motifCount": len(state.motifs),
            "frameSeconds": FRAME_SECONDS,
        }
        return {"summary": summary, "manifest": state.manifest}, None


def harmony_notes(tracks: dict[str, TrackResult]) -> tuple[list[Note], list[Note]]:
    """Choose one transcription family so the same note is never counted twice."""
    pitched = [track for track in tracks.values() if track.notes and not track.is_drum]
    from_file = [t for t in pitched if t.source in ("midi-file", "synthmate")]
    multitrack = [t for t in pitched if t.source == "yourmt3"]
    stems = [t for t in pitched if t.key in ("stem:bass", "stem:other", "stem:vocals")]
    bass = [note for t in stems if t.key == "stem:bass" for note in t.notes]
    if multitrack:
        return [note for t in multitrack for note in t.notes] + bass, bass
    chosen = from_file or stems or pitched
    return [note for t in chosen for note in t.notes], bass


def harmony_windows(beats: list[Beat], pulse_clear: bool, duration: float) -> list[tuple[float, float]]:
    """One window per beat, or one-second blocks when there is no reliable pulse."""
    if pulse_clear and len(beats) > 4:
        edges = [beat.time for beat in beats]
        if edges[0] > 0.5:
            edges.insert(0, 0.0)
        edges.append(min(duration, 2 * edges[-1] - edges[-2]))
    else:
        edges = [*np.arange(0, duration, 1.0).tolist(), duration]
    return [(a, b) for a, b in zip(edges[:-1], edges[1:], strict=True) if b - a > 0.05]
