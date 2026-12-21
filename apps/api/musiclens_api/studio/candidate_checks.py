"""Analyzers that put an explicit candidate (a tempo, a key) to the recording.

Each one always reports what the recording says on its own next to how the candidate fares, so a candidate that
came from outside the audio can be checked and contradicted but never silently adopted.
"""

from __future__ import annotations

import numpy as np
from musiclens_engine.features import FRAME_SECONDS
from musiclens_engine.harmony import _NAMES, MAJOR_PROFILE, MINOR_PROFILE, PITCH_CLASSES

from ..services.library import Song
from .analyzers import Analyzer, AnalyzerError, region, require_analysis

TEMPO_TOLERANCE = 0.04  # one analysis frame is ~2 % of a beat at 120 bpm
MIN_BPM, MAX_BPM = 40.0, 220.0
MIN_REGION_SECONDS = 4.0
RELATED_FACTORS = {"half": 0.5, "double": 2.0}


def _features(song: Song, start: float, end: float) -> tuple[np.ndarray, np.ndarray]:
    """Onset strength and chroma of the region, from the analysed audio."""
    features = song.features()
    if features is None or "onset" not in features or "chroma" not in features:
        raise AnalyzerError("Esta comprobación necesita las características de audio del análisis.")
    first = int(start / FRAME_SECONDS)
    last = max(first + 1, int(np.ceil(end / FRAME_SECONDS)))
    return features["onset"][first:last], features["chroma"][:, first:last]


# --- Tempo ----------------------------------------------------------------------------------------------------------


def _autocorrelation(onset: np.ndarray) -> np.ndarray:
    centred = onset - onset.mean()
    spectrum = np.fft.rfft(centred, n=2 * len(centred))
    correlation = np.fft.irfft(np.abs(spectrum) ** 2)[: len(centred)]
    return correlation / correlation[0] if correlation[0] > 0 else correlation


def _periodicity(correlation: np.ndarray, bpm: float) -> float | None:
    """Autocorrelation near the lag of a tempo (best value within the tolerance), or None if the region is shorter."""
    lag = 60.0 / bpm / FRAME_SECONDS
    low, high = int(np.floor(lag * (1 - TEMPO_TOLERANCE))), int(np.ceil(lag * (1 + TEMPO_TOLERANCE)))
    if high >= len(correlation) or low < 1:
        return None
    return round(float(correlation[low : high + 1].max()), 3)


def _dominant_bpm(correlation: np.ndarray) -> float | None:
    low, high = int(60.0 / MAX_BPM / FRAME_SECONDS), int(60.0 / MIN_BPM / FRAME_SECONDS)
    if high >= len(correlation):
        return None
    lag = low + int(np.argmax(correlation[low : high + 1]))
    return round(60.0 / (lag * FRAME_SECONDS), 1)


def _close(a: float | None, b: float | None) -> bool:
    return a is not None and b is not None and abs(a - b) <= b * TEMPO_TOLERANCE


def run_tempo_check(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    candidate = float(params["bpm"]) if params.get("bpm") else None
    if candidate is None or not MIN_BPM <= candidate <= MAX_BPM:
        raise AnalyzerError(f"Indica el tempo candidato (bpm) entre {MIN_BPM:.0f} y {MAX_BPM:.0f}.")
    onset, _ = _features(song, start, end)
    base = {"start": start, "end": end, "candidateBpm": candidate}
    tempo = song.beat_map().get("tempo")
    beat_tempo = round(tempo["median"], 1) if tempo and song.beat_map().get("pulse", {}).get("clear") else None
    if end - start < MIN_REGION_SECONDS or float(onset.std()) < 1e-3:
        return {**base, "verdict": "insufficient", "independent": {"beatMapBpm": beat_tempo},
                "limitations": ["Región demasiado corta o sin ataques para medir periodicidad."]}
    correlation = _autocorrelation(onset)
    dominant = _dominant_bpm(correlation)
    related = {name: {"bpm": round(candidate * factor, 1), "periodicity": _periodicity(correlation, candidate * factor)}
               for name, factor in RELATED_FACTORS.items() if MIN_BPM <= candidate * factor <= MAX_BPM}
    reference = [value for value in (dominant, beat_tempo) if value]
    if any(_close(candidate, value) for value in reference):
        verdict = "consistent"
    elif any(_close(candidate * factor, value) for value in reference for factor in RELATED_FACTORS.values()):
        verdict = "metric-level"  # the candidate is half or double of what the recording shows
    else:
        verdict = "not-supported"
    return {**base, "verdict": verdict, "candidate": {"periodicity": _periodicity(correlation, candidate)},
            "related": related, "independent": {"dominantPeriodicityBpm": dominant, "beatMapBpm": beat_tempo},
            "limitations": ["La periodicidad de los ataques no es el pulso percibido: media, doble o ternario son habituales.",
                            "«not-supported» significa que la grabación no muestra esa periodicidad, no que el dato externo sea falso."]}


# --- Key ------------------------------------------------------------------------------------------------------------

MODE_WORDS = {"mayor": "mayor", "major": "mayor", "maj": "mayor", "menor": "menor", "minor": "menor", "min": "menor",
              "m": "menor"}


def parse_key(text: str) -> tuple[int, str]:
    """'A menor', 'C# major', 'Bb min'… → (tonic pitch class, mode)."""
    parts = text.replace("♯", "#").replace("♭", "b").split()
    if len(parts) != 2 or parts[1].lower() not in MODE_WORDS:
        raise AnalyzerError("La tonalidad debe ser como «A menor» o «C mayor».")
    name = parts[0][0].upper() + parts[0][1:]
    if name not in _NAMES:
        raise AnalyzerError(f"Nota desconocida: «{name[:4]}».")
    return _NAMES[name], MODE_WORDS[parts[1].lower()]


def _key_scores(chroma_mean: np.ndarray) -> list[dict]:
    scores = []
    for tonic in range(12):
        for mode, profile in (("mayor", MAJOR_PROFILE), ("menor", MINOR_PROFILE)):
            score = float(np.corrcoef(chroma_mean, np.roll(profile, tonic))[0, 1])
            scores.append({"label": f"{PITCH_CLASSES[tonic]} {mode}", "tonic": tonic, "mode": mode,
                           "score": round(score, 3)})
    return sorted(scores, key=lambda s: -s["score"])


def run_key_check(song: Song, params: dict) -> dict:
    require_analysis(song)
    start, end = region(song, params)
    if not params.get("key"):
        raise AnalyzerError("Indica la tonalidad candidata, por ejemplo «A menor».")
    tonic, mode = parse_key(params["key"])
    _, chroma = _features(song, start, end)
    mean = chroma.mean(axis=1)
    base = {"start": start, "end": end, "candidate": f"{PITCH_CLASSES[tonic]} {mode}"}
    if end - start < MIN_REGION_SECONDS or np.std(mean) < 1e-6:
        return {**base, "verdict": "insufficient", "limitations": ["Región demasiado corta o sin contenido tonal."]}
    ranked = _key_scores(mean)
    rank = next(i for i, s in enumerate(ranked, 1) if s["tonic"] == tonic and s["mode"] == mode)
    best, own = ranked[0], ranked[rank - 1]
    verdict = "top-ranked" if rank == 1 else "close" if rank <= 3 or best["score"] - own["score"] < 0.07 else "not-supported"
    relative = (tonic + (3 if mode == "menor" else -3)) % 12
    relative_mode = "mayor" if mode == "menor" else "menor"
    relative_score = next(s["score"] for s in ranked if s["tonic"] == relative and s["mode"] == relative_mode)
    return {**base, "verdict": verdict, "candidateScore": own["score"], "candidateRank": rank,
            "independent": {"best": [{k: s[k] for k in ("label", "score")} for s in ranked[:3]],
                            "pipelineKey": (song.artifact("key", {}).get("global") or {}).get("label")},
            "relative": {"label": f"{PITCH_CLASSES[relative]} {relative_mode}", "score": relative_score},
            "limitations": ["La correlación de perfiles tonales describe el contenido de alturas, no la intención.",
                            "Una tonalidad y su relativa comparten notas: confirma escuchando dónde descansa la música."]}


CANDIDATE_ANALYZERS = (
    Analyzer(
        "tempo-check", "temporal", "¿Muestra la grabación la periodicidad de este tempo candidato?",
        ("features", "beats"), "Autocorrelación de la fuerza de ataques en la región, frente al tempo del mapa de pulsos",
        ("verdict", "independent", "related"), ("No mide el pulso percibido",), ("rhythm-grid",), "1",
        dependencies=("beats",), parameters={"start": "Inicio en segundos (opcional)", "end": "Fin (opcional)",
                                             "bpm": "Tempo candidato (obligatorio)"},
        run=run_tempo_check,
    ),
    Analyzer(
        "key-check", "harmony", "¿Qué posición ocupa esta tonalidad candidata entre las que sugiere el audio?",
        ("features",), "Correlación del chroma medio de la región con los perfiles tonales (24 tonalidades)",
        ("verdict", "independent", "relative"), ("Describe alturas, no intención",), ("harmony",), "1",
        parameters={"start": "Inicio en segundos (opcional)", "end": "Fin (opcional)",
                    "key": "Tonalidad candidata, p. ej. «A menor» (obligatorio)"},
        run=run_key_check,
    ),
)
