"""Analyzer registry: every musical dimension declares what it answers, what it needs and how it is computed.

Pipeline analyzers (beats, separation, transcription, chords, structure, motifs) run in the worker. Studio
analyzers run on demand over stored data. Their results are cached by run, analyzer version, parameters and the
active user corrections, so a correction invalidates exactly the readings that depend on it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from musiclens_engine.features import find_silences
from musiclens_engine.structure import bar_windows
from musiclens_engine.studio import (
    anatomy,
    development,
    energy,
    harmony_lab,
    layers,
    motifs_lab,
    negative_space,
    register,
    rhythm_lab,
    spectrum,
    transitions,
    voices,
)
from musiclens_engine.studio.harmony_lab import SCALES
from musiclens_engine.types import Beat
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..models import DerivedResult, now
from ..services import analysis, storage
from ..services.library import Song

MAX_REGION_SECONDS = 1800
SONORITY_MAX_SECONDS = 45
CACHE_LIMIT_PER_RUN = 120


class AnalyzerError(Exception):
    """Readable reason why an analysis cannot run with the available data."""


@dataclass(frozen=True)
class Analyzer:
    id: str
    dimension: str
    question: str
    inputs: tuple[str, ...]
    algorithm: str
    outputs: tuple[str, ...]
    limitations: tuple[str, ...]
    visualizations: tuple[str, ...]
    version: str
    kind: str = "studio"  # studio (on demand) | pipeline (worker stage)
    dependencies: tuple[str, ...] = ()
    parameters: dict = field(default_factory=dict)  # name -> description
    actions: tuple[str, ...] = ()
    experiments: tuple[str, ...] = ()
    cacheable: bool = True
    run: Callable[[Song, dict], dict] | None = None

    def describe(self) -> dict:
        return {
            "id": self.id,
            "dimension": self.dimension,
            "question": self.question,
            "kind": self.kind,
            "inputs": list(self.inputs),
            "dependencies": list(self.dependencies),
            "algorithm": self.algorithm,
            "parameters": self.parameters,
            "outputs": list(self.outputs),
            "limitations": list(self.limitations),
            "visualizations": list(self.visualizations),
            "actions": list(self.actions),
            "experiments": list(self.experiments),
            "version": self.version,
        }


# --- Shared inputs --------------------------------------------------------------------------


def region(song: Song, params: dict) -> tuple[float, float]:
    duration = song.project.duration or 0
    start = float(params.get("start") or 0)
    end = float(params.get("end") or duration)
    start, end = max(0.0, min(start, duration)), max(0.0, min(end, duration))
    if end - start <= 0.05:
        raise AnalyzerError("La región está vacía o fuera de la canción.")
    if end - start > MAX_REGION_SECONDS:
        raise AnalyzerError(f"La región máxima es de {MAX_REGION_SECONDS} segundos.")
    return start, end


def windows(song: Song, start: float = 0.0, end: float | None = None) -> list[tuple[float, float]]:
    """Bars when the metre is reliable, otherwise two-second windows."""
    duration = song.project.duration or 0
    end = duration if end is None else end
    bars = []
    if song.beat_map()["meterRegions"]:
        beats = [Beat(b["time"], b["index"], b["downbeat"], b["confidence"]) for b in song.beats()]
        bars = [(a, b) for a, b in bar_windows(beats, duration) if b > start and a < end]
    if not bars:
        edges = np.arange(start, end, 2.0)
        bars = [(float(a), float(min(a + 2.0, end))) for a in edges]
    return bars


def track_inputs(song: Song, start: float = 0.0, end: float | None = None) -> list[dict]:
    """Audible layers with their notes, regions, family and functions."""
    result = []
    for track in analysis.audible_tracks(song):
        notes = song.notes(track, start, end) if track["activeSource"] else []
        result.append({
            "key": track["key"],
            "label": track["label"],
            "family": track["family"],
            "functions": track["functions"],
            "regions": track["activity"].get("regions", []),
            "levelVsMixDb": track["activity"].get("levelVsMixDb"),
            "hasAudio": track["hasAudio"],
            "isDrum": track["isDrum"],
            "source": track["source"],
            "instrument": track["instrument"],
            "warnings": track["warnings"],
            "notes": notes,
            "melodic": track["family"] in ("melody", "counterpoint", "voice"),
        })
    return result


def require_analysis(song: Song) -> None:
    if song.run is None:
        raise AnalyzerError("La canción todavía no tiene análisis.")


def key_scale(song: Song) -> set[int] | None:
    label = (song.artifact("key", {}).get("global") or {}).get("label")
    if not label:
        return None
    from musiclens_engine.harmony import _NAMES

    tonic, mode = label.split()
    degrees = SCALES["jónico (mayor)" if mode == "mayor" else "eólico (menor natural)"]
    return {(_NAMES[tonic] + d) % 12 for d in degrees}


def beat_seconds(song: Song) -> float | None:
    times = np.array([b["time"] for b in song.beats()])
    return float(np.median(np.diff(times))) if len(times) > 2 else None


# --- Studio analyzers -----------------------------------------------------------------------


def run_voices(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    wanted = set(params.get("trackKeys") or [])
    found = []
    for track in track_inputs(song):
        if track["isDrum"] or not track["notes"] or (wanted and track["key"] not in wanted):
            continue
        for voice in voices.separate_voices(track["key"], track["notes"]):
            voice["family"] = track["family"]
            voice["trackLabel"] = track["label"]
            voice["notes"] = [n for n in voice["notes"] if n["end"] > start and n["start"] < end]
            found.append(voice)
    pairs = []
    by_id = {v["id"]: v for v in found}
    requested = params.get("pairs") or []
    if not requested:
        # The most populated voices, two by two: a manageable default.
        top = sorted(found, key=lambda v: -len(v["notes"]))[:6]
        requested = [[a["id"], b["id"]] for i, a in enumerate(top) for b in top[i + 1 :]]
    for a, b in requested[:15]:
        if a in by_id and b in by_id:
            relation = voices.relationship(by_id[a], by_id[b], start, end)
            relation["sentences"] = voices.describe_relationship(relation)
            pairs.append(relation)
    return {
        "start": start,
        "end": end,
        "voices": found,
        "relationships": pairs,
        "limitations": [
            "Las voces se separan por continuidad de altura sobre la transcripción, no sobre la partitura.",
            "Las relaciones se calculan entre ataques: un error de transcripción cambia el tipo de movimiento.",
        ],
    }


def run_anatomy(song: Song, params: dict) -> dict:
    require_analysis(song)
    tracks = track_inputs(song)
    voice_result = run_cached(song, "voices", {})
    by_track: dict[str, list[dict]] = {}
    for voice in voice_result["data"]["voices"]:
        by_track.setdefault(voice["trackKey"], []).append(voice)
    return anatomy.build_anatomy(tracks, by_track, song.motifs(), song.project.duration or 0)


def run_layers(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    tracks = track_inputs(song, start, end)
    return {**layers.analyze_layers(tracks, windows(song, start, end)), "start": start, "end": end}


def run_harmony(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    tracks = track_inputs(song, start, end)
    pitched = [n for t in tracks if not t["isDrum"] for n in t["notes"]]
    bass = [n for t in tracks if t["family"] == "bass" for n in t["notes"]]
    if not bass and pitched:
        bass = [n for n in pitched if n["pitch"] < 52]
    melody_track = next((t for t in tracks if t["family"] == "melody" and t["notes"]), None)
    melody = sorted(melody_track["notes"], key=lambda n: n["start"]) if melody_track else []
    chords = [c for c in song.chords() if c["end"] > start and c["start"] < end]
    result = harmony_lab.analyze_harmony(chords, song.artifact("key", {}), song.beats(), pitched, bass, melody)
    result["chords"] = chords
    result["localKeys"] = song.artifact("key", {}).get("local", [])
    return {**result, "start": start, "end": end}


def run_rhythm(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    layer_inputs = [
        {
            "key": "original",
            "label": "Mezcla",
            "family": "unclassified",
            "onsets": [{"time": float(t)} for t in song.onsets() if start <= t < end],
        }
    ]
    for track in track_inputs(song, start, end):
        if not track["notes"]:
            continue
        onsets, last = [], -1.0
        for note in sorted(track["notes"], key=lambda n: n["start"]):
            if note["start"] >= start and note["start"] - last > 0.03:
                onsets.append({"time": note["start"], "velocity": note.get("velocity")})
                last = note["start"]
        layer_inputs.append({"key": track["key"], "label": track["label"], "family": track["family"], "onsets": onsets})
    result = rhythm_lab.analyze_rhythm(layer_inputs, song.beats(), start, end)
    result["pulse"] = song.beat_map()["pulse"]
    return result


def run_motifs(song: Song, params: dict) -> dict:
    require_analysis(song)
    motifs = song.motifs()
    if params.get("motifId"):
        motifs = [m for m in motifs if m["id"] == params["motifId"]]
        if not motifs:
            raise AnalyzerError("No existe ese motivo en el análisis activo.")
    from musiclens_engine.motifs import melodic_line
    from musiclens_engine.types import Note

    readings = []
    lines: dict[str, list[dict]] = {}
    for motif in motifs[:12]:
        if motif["trackKey"] not in lines:
            track = song.track(motif["trackKey"])
            notes = [Note(n["start"], n["end"], n["pitch"]) for n in song.notes(track)]
            lines[motif["trackKey"]] = [
                {"start": n.start, "end": n.end, "pitch": n.pitch} for n in melodic_line(notes)
            ]
        readings.append(motifs_lab.analyze_motif(motif, lines[motif["trackKey"]], song.project.duration or 0))
    return {"motifs": readings}


def _audio_track(song: Song, key: str) -> dict:
    track = song.track(key)
    if not track["hasAudio"]:
        raise AnalyzerError("Esta pista no tiene audio: solo existe como transcripción.")
    return track


def _audio_file(song: Song, track: dict):
    from ..models import Track

    row = song.session.get(Track, track["id"])
    return storage.audio_path(song.project, row.audio_path)


def run_sonority(song: Song, params: dict) -> dict:
    """Evolution over the whole region by windows, plus a detailed reading of at most SONORITY_MAX_SECONDS that
    starts at `time` (or at the start of the region): the user can move the detail along the evolution."""
    require_analysis(song)
    start, end = region(song, params)
    track = _audio_track(song, params.get("trackKey") or "original")
    path = _audio_file(song, track)
    detail_start = min(max(float(params.get("time") or start), start), max(start, end - 1))
    detail_end = min(end, detail_start + SONORITY_MAX_SECONDS)
    stereo, rate = spectrum.read_region(path, detail_start, detail_end)
    description = spectrum.describe_sonority(stereo, rate)
    evolution = spectrum.sonority_evolution(path, start, end)
    coverage = evolution["coverage"]
    limitations = [
        "Son medidas de la señal. Las hipótesis de diseño sonoro no recuperan el preset original.",
        "El centroide espectral se relaciona con el brillo, pero no es el brillo percibido.",
        f"La evolución cubre toda la región en ventanas de {coverage['windowSeconds']:.1f} s; cada ventana se mide "
        f"sobre una muestra central ({coverage['share'] * 100:.0f} % del audio de la región).",
    ]
    if end - start > SONORITY_MAX_SECONDS:
        limitations.append(f"El detalle (espectrograma, envolvente, estéreo) cubre {SONORITY_MAX_SECONDS} s a partir de "
                           f"{detail_start:.1f} s: elige otra ventana de la evolución para moverlo.")
    return {
        "start": start,
        "end": end,
        "detail": {"start": detail_start, "end": detail_end},
        "trackKey": track["key"],
        "label": track["label"],
        "spectrogram": spectrum.spectrogram(stereo.mean(axis=1), rate),
        **description,
        "evolution": evolution,
        "limitations": limitations,
    }


def band_spectra(song: Song) -> dict[str, np.ndarray]:
    """Octave-band energy over time for every audio track, cached next to the stems."""
    folder = storage.cache_folder(song.project.audio_sha256) / "spectra"
    folder.mkdir(exist_ok=True)
    result = {}
    for track in song.tracks():
        if not track["hasAudio"] or track["activity"].get("presence", "present") != "present":
            continue
        target = folder / f"{hashlib.sha1(track['key'].encode()).hexdigest()[:16]}-v1.npy"
        if target.exists():
            result[track["key"]] = np.load(target)
            continue
        values = spectrum.band_energy_over_time(_audio_file(song, track))["db"]
        np.save(target, values)
        result[track["key"]] = values
    return result


def run_register(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    every_track = track_inputs(song, start, end)
    tracks = [t for t in every_track if not t["isDrum"]]  # drums have no pitch register, only a spectrum
    labels = {t["key"]: t["label"] for t in every_track}
    return {
        **register.analyze_register(tracks, band_spectra(song), spectrum.FRAME_SECONDS, start, end, labels),
        "start": start,
        "end": end,
    }


def run_energy(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    spans = windows(song, start, end)
    tracks = track_inputs(song, start, end)
    active = layers.activity_matrix(tracks, spans) >= layers.ACTIVE if tracks else np.zeros((0, len(spans)))
    weights = {k: float(v) for k, v in (params.get("weights") or {}).items() if k in energy.DEFAULT_WEIGHTS}
    return {
        **energy.analyze_energy(
            windows=spans,
            features=song.features(),
            onsets=song.onsets(),
            active_layers=active.sum(axis=0).astype(int).tolist() if tracks else [0] * len(spans),
            notes=[n for t in tracks if not t["isDrum"] for n in t["notes"]],
            chords=song.chords(),
            scale=key_scale(song),
            boundaries=[s["start"] for s in song.sections()[1:]],
            weights=weights,
        ),
        "start": start,
        "end": end,
    }


def run_transitions(song: Song, params: dict) -> dict:
    require_analysis(song)
    duration = song.project.duration or 0
    tracks = track_inputs(song)
    features = song.features()
    silences = find_silences(features["rms_db"]) if features is not None else []
    if params.get("time") is not None:
        candidates = [(float(params["time"]), "Momento elegido")]
    else:
        candidates = transitions.transition_candidates(song.sections(), song.events())
    described = [
        transitions.describe_transition(
            time, tracks=tracks, features=features, onsets=song.onsets(), chords=song.chords(),
            silences=silences, duration=duration, label=label,
        )
        for time, label in candidates[:40]
    ]
    return {"transitions": described, "limitations": ["Se observan 4 s antes y después de cada cambio."]}


def run_negative_space(song: Song, params: dict) -> dict:
    require_analysis(song)
    duration = song.project.duration or 0
    features = song.features()
    tracks = track_inputs(song)
    spans = windows(song)
    density = (layers.activity_matrix(tracks, spans) >= layers.ACTIVE).sum(axis=0).astype(int).tolist() if tracks else []
    return negative_space.analyze_negative_space(
        silences=find_silences(features["rms_db"]) if features is not None else [],
        tracks=tracks,
        windows=spans,
        density=density or [0] * len(spans),
        sections=song.sections(),
        duration=duration,
        beat=beat_seconds(song),
    )


def run_development(song: Song, params: dict) -> dict:
    require_analysis(song)
    spans = params.get("regions")
    if not spans:
        spans = [[s["start"], s["end"]] for s in song.sections()]
    if len(spans) < 2:
        raise AnalyzerError("Hacen falta al menos dos regiones para comparar.")
    described = [analysis.describe_region(song, float(a), float(b)) for a, b in spans[:8]]
    tracks = track_inputs(song)
    return analysis_labels(
        development.analyze_development(
            described,
            {t["key"]: t["notes"] for t in tracks if t["notes"]},
            {t["key"] for t in tracks if t["isDrum"]},
            {t["key"]: t["label"] for t in tracks},
        ),
        song,
    )


def analysis_labels(result: dict, song: Song) -> dict:
    labels = {t["key"]: t["label"] for t in song.tracks()}
    result["labels"] = labels
    return result


# --- Registry ---------------------------------------------------------------------------------

REGION = {"start": "Inicio en segundos (opcional)", "end": "Fin en segundos (opcional)"}

ANALYZERS: dict[str, Analyzer] = {
    a.id: a
    for a in (
        Analyzer("beats", "temporal", "¿Dónde están los pulsos y los compases?", ("audio",), "Beat This! o librosa",
                 ("beats", "meterRegions", "tempo"), ("Sin pulso claro se muestran segundos",), ("x-ray", "rhythm"),
                 "pipeline", kind="pipeline"),
        Analyzer("separation", "anatomy", "¿Qué fuentes pueden escucharse por separado?", ("audio",), "Demucs",
                 ("stems",), ("Un stem «other» puede mezclar varios instrumentos",), ("exploded",), "pipeline",
                 kind="pipeline"),
        Analyzer("transcription", "anatomy", "¿Qué notas suenan en cada capa?", ("stems", "audio"),
                 "Basic Pitch y YourMT3+", ("notes",), ("Notas inferidas, no partitura",), ("harmony", "weave"),
                 "pipeline", kind="pipeline"),
        Analyzer("chords", "harmony", "¿Qué acordes y centros tonales son candidatos?", ("chroma", "notes"),
                 "Plantillas sobre chroma CQT, Viterbi y Krumhansl", ("chords", "key"),
                 ("La relativa se confunde a veces",), ("harmony", "x-ray"), "pipeline", kind="pipeline"),
        Analyzer("structure", "temporal", "¿Cómo se divide la pieza en el tiempo?", ("features", "beats"),
                 "Novedad y recurrencia por compases", ("sections",), ("No impone forma pop",), ("x-ray",),
                 "pipeline", kind="pipeline"),
        Analyzer("motifs", "motifs", "¿Qué ideas melódicas se repiten y cómo cambian?", ("notes",),
                 "Células de contorno e intervalo con similitud 60/40", ("motifs",), ("Línea más aguda",),
                 ("motif-dna",), "pipeline", kind="pipeline"),
        Analyzer(
            "anatomy", "anatomy", "¿De qué piezas está hecha la composición y qué hace cada una?",
            ("tracks", "notes", "motifs", "activity"), "Jerarquía familia → pista → voz → patrón",
            ("hierarchy", "separability", "energyShare"),
            ("La energía solo se mide en stems reales", "Las funciones son estimaciones"),
            ("exploded",), "1", dependencies=("transcription", "separation", "voices"),
            actions=("solo", "mute", "play_voice"), experiments=("remove_layer", "add_layers"), run=run_anatomy,
        ),
        Analyzer(
            "layers", "layers", "¿Cómo entran, conviven y se turnan las capas?",
            ("tracks", "activity", "beats"), "Actividad por compás, solapamiento y alternancia por pares",
            ("matrix", "density", "pairs", "hierarchy"), ("La jerarquía perceptiva es una estimación",),
            ("x-ray", "weave", "negative-space"), "1", dependencies=("separation", "transcription"),
            parameters=REGION, actions=("solo", "play_layer_sequence"),
            experiments=("remove_layer", "add_layers", "reorder_entries"), run=run_layers,
        ),
        Analyzer(
            "voices", "voices", "¿Cómo se mueven y conviven las voces?", ("notes",),
            "Separación por continuidad de altura; movimiento paralelo, directo, contrario y oblicuo",
            ("voices", "relationships"), ("Depende de la transcripción",), ("weave", "voice-flow"), "1",
            dependencies=("transcription",), parameters={**REGION, "trackKeys": "Pistas", "pairs": "Pares de voces"},
            actions=("play_voice",), experiments=("isolate_voices", "shift_register"), run=run_voices,
        ),
        Analyzer(
            "harmony", "harmony", "¿Qué sostiene la armonía y cómo se mueve?", ("chords", "notes", "key"),
            "Notas comunes, pedales, ritmo armónico, modos candidatos por cobertura",
            ("scales", "commonTones", "pedals", "rhythm", "ambiguous", "passingTones"),
            ("No reduce la música modal a funciones tonales",), ("harmony",), "1",
            dependencies=("chords", "transcription"), parameters=REGION, actions=("play_chord",),
            experiments=("compare_voicings", "keep_pulse_change_harmony"), run=run_harmony,
        ),
        Analyzer(
            "rhythm", "rhythm", "¿Cómo está organizado el ritmo y qué lo hace respirar?", ("notes", "beats", "onsets"),
            "Patrones plegados en semicorcheas, microtiming y coincidencia bajo-percusión",
            ("patterns", "microtiming", "bassDrums", "polyrhythm"), ("Depende de la rejilla detectada",),
            ("rhythm",), "2", dependencies=("beats", "transcription"), parameters=REGION,
            actions=("loop_region", "set_playback_speed"), experiments=("simplify_pattern", "change_subdivision"),
            run=run_rhythm,
        ),
        Analyzer(
            "motif-transformations", "motifs", "¿Cómo se transforma una idea pequeña?", ("motifs", "notes"),
            "Clasificación de diferencias medidas: transposición, variación rítmica o interválica, expansión",
            ("occurrences", "transformations"), ("Línea más aguda",), ("motif-dna",), "1",
            dependencies=("motifs",), parameters={"motifId": "Motivo"}, actions=("play_motif",), run=run_motifs,
        ),
        Analyzer(
            "sonority", "sonority", "¿Cómo está construido este sonido?", ("audio",),
            "STFT por ventanas en toda la región (evolución) y detalle: centroide, ancho de banda, planitud, "
            "envolvente, estéreo y resonancias",
            ("measurements", "spectrogram", "spectrum", "envelope", "hypotheses", "evolution", "detail"),
            ("No recupera parámetros de síntesis",), ("sound-lab",), "1", dependencies=("separation",),
            parameters={**REGION, "trackKey": "Pista con audio", "time": "Inicio del detalle en segundos (opcional)"},
            actions=("audition_frequency_band",), experiments=("brightness_filter",), cacheable=False, run=run_sonority,
        ),
        Analyzer(
            "register", "register", "¿Qué espacio ocupa cada instrumento?", ("notes", "stems"),
            "Histograma de alturas y energía por bandas de octava por stem", ("pitch", "spectral", "masking"),
            ("Registro musical y contenido espectral son lecturas distintas",), ("frequency-habitat",), "1",
            dependencies=("separation", "transcription"), parameters=REGION,
            actions=("audition_frequency_band",), experiments=("shift_register",), run=run_register,
        ),
        Analyzer(
            "energy", "dynamics", "¿Cómo evolucionan la energía y la tensión?",
            ("features", "notes", "chords", "sections"),
            "Factores normalizados (RMS, densidad, ataques, inestabilidad, rugosidad, novedad) y media ponderada",
            ("factors", "composite", "peaks"), ("La tensión no es una magnitud única",),
            ("energy", "x-ray"), "1", dependencies=("chords", "structure", "transcription"),
            parameters={**REGION, "weights": "Pesos de los factores"}, actions=("play_region",), run=run_energy,
        ),
        Analyzer(
            "transitions", "transitions", "¿Cómo se pasa de una idea a otra?", ("sections", "events", "features"),
            "Antes, durante y después de cada cambio: capas, acorde, nivel, brillo, silencio, anticipación",
            ("transitions",), ("Ventana fija de 4 s",), ("transition",), "1",
            dependencies=("structure", "separation"), parameters={"time": "Instante concreto (opcional)"},
            actions=("play_comparison",), experiments=("transition_without",), run=run_transitions,
        ),
        Analyzer(
            "negative-space", "negative_space", "¿Dónde respira la música?", ("features", "activity", "notes"),
            "Silencios de la mezcla, huecos por capa, valles de densidad y respiraciones melódicas",
            ("silences", "layerGaps", "densityValleys", "melodicRests"), ("Silencio por debajo de -55 dB",),
            ("negative-space",), "1", dependencies=("separation", "transcription"), run=run_negative_space,
        ),
        Analyzer(
            "development", "development", "¿Qué permanece, aparece, desaparece o se transforma?",
            ("sections", "notes", "features", "chords", "motifs"),
            "Comparación de regiones consecutivas por capas, armonía, registro, ritmo, dinámica, sonoridad y función",
            ("steps",), ("Las funciones por región se estiman localmente",), ("evolution",), "1",
            dependencies=("layers", "harmony"), parameters={"regions": "Lista de [inicio, fin]"},
            actions=("play_comparison",), experiments=("reduce_density",), run=run_development,
        ),
    )
}

def _register_native() -> None:
    """Native analyzers import helpers from this module, hence the late import."""
    from .native_analyzers import NATIVE_ANALYZERS

    for analyzer in NATIVE_ANALYZERS:
        ANALYZERS[analyzer.id] = analyzer


_register_native()


def _register_pedagogy() -> None:
    """Composition Insights, Story and Relationships read other analyzers, hence the late import."""
    from .insights import run_insights
    from .story import run_relationships, run_story

    for analyzer in (
        Analyzer(
            "insights", "insights", "¿Qué decisiones compositivas muestran los datos de esta pieza?",
            ("layers", "harmony", "motifs", "features", "sections"),
            "Detectores por técnica del registro versionado (techniques.py) con condiciones explícitas",
            ("insights", "skipped", "notFound"),
            ("Solo se emiten insights con evidencia; si falta, se plantea una pregunta o no se dice nada",),
            ("insights", "composition-story"), "1",
            dependencies=("layers", "energy", "harmony", "voices", "register", "motif-transformations",
                          "transitions", "negative-space", "development"),
            run=run_insights,
        ),
        Analyzer(
            "story", "development", "¿Cómo se cuenta la pieza en el tiempo?",
            ("sections", "events", "motifs", "features"),
            "Acontecimientos a escala macro, media y micro, y mapa por secciones de lo que permanece y cambia",
            ("events", "sections", "answers"), ("Mezcla medidas e interpretaciones, cada una etiquetada",),
            ("composition-story",), "2", dependencies=("layers", "development", "energy", "negative-space", "insights"),
            run=run_story,
        ),
        Analyzer(
            "relationships", "layers", "¿Cómo conviven estas capas?", ("notes", "activity"),
            "Por pares: actividad, registro, coincidencia de ataques y función, con ejemplos localizados",
            ("tracks", "pairs"), ("No es un diagnóstico: describe y propone escuchar",), ("relationships",), "1",
            dependencies=("layers",), parameters={**REGION, "trackKeys": "Pistas (dos o más)"},
            actions=("solo", "mute", "play_layer_sequence"), experiments=("remove_layer", "shift_register"),
            run=run_relationships,
        ),
    ):
        ANALYZERS[analyzer.id] = analyzer


_register_pedagogy()


def _register_candidate_checks() -> None:
    """Checks that put a candidate to the audio import this module for `region`, hence the late import."""
    from .candidate_checks import CANDIDATE_ANALYZERS

    for analyzer in CANDIDATE_ANALYZERS:
        ANALYZERS[analyzer.id] = analyzer


_register_candidate_checks()

def _register_composition() -> None:
    """The semantic reading for the main views. It reads other analyzers, hence the late import."""
    from .composition import (
        run_composition,
        run_composition_compare,
        run_composition_language,
        run_composition_sound,
        run_composition_vertical,
    )

    ANALYZERS["composition"] = Analyzer(
        "composition", "development", "¿Cómo está construida la pieza: qué elementos, ideas y regiones la forman?",
        ("tracks", "notes", "activity", "sections", "motifs", "beats", "features"),
        "Agrupación conservadora de representaciones en elementos, regiones por idea y capas, ideas sin duplicados "
        "técnicos y acontecimientos filtrados",
        ("elements", "relations", "regions", "ideas", "events", "meter"),
        ("Los elementos son una lectura: tus correcciones la ajustan sin tocar el análisis original",),
        ("composition-map",), "4", dependencies=("energy",), run=run_composition,
    )
    ANALYZERS["composition-compare"] = Analyzer(
        "composition-compare", "development", "¿Qué permanece, aparece, desaparece, regresa o cambia entre dos regiones?",
        ("notes", "activity"),
        "Presencia por elemento en cada región y, si suena en ambas, densidad, registro central y alturas medidos "
        "sobre sus propias notas",
        ("elements", "energy"),
        ("Sin cambio medible no significa sin transformación: el sonido y la articulación no se miden aquí",),
        ("composition-compare",), "1", dependencies=("composition",),
        parameters={"aStart": "Inicio de A (s)", "aEnd": "Fin de A (s)", "bStart": "Inicio de B (s)",
                    "bEnd": "Fin de B (s)"},
        run=run_composition_compare,
    )
    ANALYZERS["composition-vertical"] = Analyzer(
        "composition-vertical", "voices", "¿Cómo conviven los elementos: registro, turnos, movimiento y figura?",
        ("notes", "activity"),
        "Registro y densidad por elemento, celdas de actividad de un segundo para coincidencia y turnos, "
        "solapamiento de registros y tipos de movimiento entre ataques",
        ("elements", "pairs", "figure"),
        ("Figura y fondo son una interpretación con sus motivos",),
        ("composition-voices",), "1", dependencies=("composition",), parameters=REGION,
        run=run_composition_vertical,
    )
    ANALYZERS["composition-sound"] = Analyzer(
        "composition-sound", "sonority", "¿Cambia el sonido entre dos momentos, y de qué fuente hablamos?",
        ("audio",),
        "Descriptores de señal (centroide, nivel, anchura estéreo, planitud y bandas) en dos tramos de la misma fuente: "
        "pista nativa o stem del elemento, o la mezcla si no tiene audio propio",
        ("changes", "verdict", "measurements"),
        ("Sin cambio medible no significa sin transformación",),
        ("composition-sound",), "1", dependencies=("composition",),
        parameters={"aStart": "Inicio de A (s)", "aEnd": "Fin de A (s)", "bStart": "Inicio de B (s)",
                    "bEnd": "Fin de B (s)", "element": "Elemento (opcional; sin él, la mezcla)"},
        run=run_composition_sound,
    )
    ANALYZERS["composition-language"] = Analyzer(
        "composition-language", "harmony", "¿Con qué material está hecha: alturas, tonalidad, armonía e ideas?",
        ("notes", "chords", "motifs"),
        "Clases de altura por número, duración, acento y final de frase; tonalidad por región (Krumhansl); bloques "
        "armónicos sin cruzar huecos N; apariciones de cada idea con sus notas reales",
        ("territory", "regionKeys", "harmony", "ideas"),
        ("Las alturas son transcripciones", "Una nota frecuente no es necesariamente importante"),
        ("composition-language",), "1", dependencies=("composition",),
        parameters={**REGION, "element": "Elemento (opcional)"}, run=run_composition_language,
    )


_register_composition()

# Dimensions named in the specification that are served by an analyzer with another id.
DIMENSION_ALIASES = {"tension": "energy", "density": "layers", "sound": "sonority", "anatomy": "anatomy"}


def catalog() -> list[dict]:
    return [a.describe() for a in ANALYZERS.values()]


def resolve(analyzer_id: str) -> Analyzer:
    analyzer = ANALYZERS.get(DIMENSION_ALIASES.get(analyzer_id, analyzer_id))
    if analyzer is None:
        raise AnalyzerError(f"No existe el analizador «{analyzer_id[:40]}».")
    return analyzer


def corrections_fingerprint(song: Song) -> str:
    return getattr(song, "layer_spec", "") + "|" + ",".join(str(c.id) for c in song.corrections)


def cache_key(song: Song, analyzer: Analyzer, params: dict) -> str:
    material = json.dumps(
        [song.run_id, song.run.finished_at if song.run else None, analyzer.id, analyzer.version, params, corrections_fingerprint(song)], sort_keys=True, default=str
    )
    return hashlib.sha256(material.encode()).hexdigest()


def _normalise_findings(analyzer: Analyzer, data: dict) -> list[dict]:
    findings = []
    for index, item in enumerate(data.pop("findings", []) if isinstance(data, dict) else []):
        findings.append({
            "id": f"{analyzer.id}:{index}",
            "source": analyzer.id,
            "method": analyzer.algorithm,
            "version": analyzer.version,
            "elements": [],
            "limitations": list(analyzer.limitations),
            **item,
        })
    return findings


def run_cached(song: Song, analyzer_id: str, params: dict) -> dict:
    """Run an analyzer, or return its cached result. The envelope says which and why it can be trusted."""
    analyzer = resolve(analyzer_id)
    if analyzer.kind == "pipeline":
        stage = (song.run.stages if song.run else {}).get(analyzer.id, {})
        return {"analyzer": analyzer.id, "kind": "pipeline", "status": stage.get("status", "unknown"),
                "message": stage.get("message"), "version": analyzer.version}
    params = {k: v for k, v in params.items() if v is not None and k in {*analyzer.parameters, "start", "end"}}
    # The worker publishes the run id before it writes tracks, features and sections.
    # A provisional reading must never become the cached result of the completed run.
    cacheable = analyzer.cacheable and song.run is not None and song.run.finished_at is not None
    if cacheable:
        key = cache_key(song, analyzer, params)
        stored = song.session.get(DerivedResult, key)
        if stored is not None:
            return {**stored.payload, "cached": True}
    data = analyzer.run(song, params)
    findings = _normalise_findings(analyzer, data)
    envelope = {
        "analyzer": analyzer.id,
        "dimension": analyzer.dimension,
        "question": analyzer.question,
        "version": analyzer.version,
        "params": params,
        "runId": song.run_id,
        "computedAt": now(),
        "data": data,
        "findings": findings,
        "limitations": sorted({*analyzer.limitations, *data.get("limitations", [])}),
        "cached": False,
    }
    if getattr(song, "operations", None):
        envelope["layerSpec"] = song.layer_spec
        envelope["limitations"].append("Lectura con capas. El audio, la energía y las estimaciones del pipeline conservan su procedencia original.")
    if cacheable:
        _store(song, key, analyzer, envelope)
    return envelope


def _store(song: Song, key: str, analyzer: Analyzer, envelope: dict) -> None:
    try:
        # Two views may compute the same result at once; the key is deterministic, so the first stored one stands.
        with song.session.begin_nested():
            song.session.add(
                DerivedResult(key=key, run_id=song.run_id, analyzer=analyzer.id, version=analyzer.version, payload=envelope)
            )
    except IntegrityError:
        return
    # Keep the cache bounded: drop the oldest results of this run.
    rows = list(
        song.session.scalars(
            select(DerivedResult).where(DerivedResult.run_id == song.run_id).order_by(DerivedResult.created_at.desc())
        )
    )
    for row in rows[CACHE_LIMIT_PER_RUN:]:
        song.session.delete(row)
