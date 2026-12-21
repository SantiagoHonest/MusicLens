"""Energy landscape and tension factors per window.

Tension is not one objective magnitude: each factor is reported on its own, normalised to 0–1 within the song.
The composite curve is an explicit weighted mean whose weights travel with the result and can be changed.
"""

from __future__ import annotations

import numpy as np

from ..features import mean_between
from .harmony_lab import chord_pitch_classes

DEFAULT_WEIGHTS = {
    "intensity": 0.25,
    "density": 0.15,
    "rhythmicActivity": 0.15,
    "harmonicInstability": 0.15,
    "roughness": 0.1,
    "registerSpan": 0.05,
    "novelty": 0.1,
    "expectation": 0.05,
}

FACTORS = {
    "intensity": ("Intensidad", "measurement", "Nivel RMS de la mezcla (dB)."),
    "density": ("Densidad de capas", "detection", "Número de capas activas."),
    "rhythmicActivity": ("Actividad rítmica", "measurement", "Ataques por segundo en la mezcla."),
    "harmonicInstability": (
        "Inestabilidad armónica", "inference",
        "Notas del acorde fuera de la escala candidata y baja puntuación del acorde.",
    ),
    "roughness": ("Rugosidad estimada", "inference", "Modelo de Plomp-Levelt sobre las notas transcritas simultáneas."),
    "registerSpan": ("Amplitud de registro", "detection", "Distancia entre la nota más grave y la más aguda."),
    "novelty": ("Novedad", "detection", "Cambio respecto a las ventanas vecinas (núcleo de tablero de ajedrez)."),
    "expectation": (
        "Expectativa estructural", "interpretation",
        "Proximidad creciente a un cambio de sección detectado.",
    ),
}


def _normalise(values: list[float | None]) -> list[float | None]:
    known = [v for v in values if v is not None and np.isfinite(v)]
    if not known:
        return [None] * len(values)
    low, high = min(known), max(known)
    span = high - low
    return [None if v is None or not np.isfinite(v) else round((v - low) / span, 3) if span > 1e-9 else 0.0
            for v in values]


def _pair_roughness(f1: float, f2: float) -> float:
    """Sethares' fit of the Plomp-Levelt curve for two pure tones of equal amplitude."""
    low, high = min(f1, f2), max(f1, f2)
    s = 0.24 / (0.021 * low + 19)
    d = high - low
    return float(np.exp(-3.5 * s * d) - np.exp(-5.75 * s * d))


def roughness(pitches: list[int]) -> float:
    """Sum over pairs of the first three harmonics. Grows with clusters of close notes."""
    freqs = []
    for pitch in pitches[:12]:
        f0 = 440.0 * 2 ** ((pitch - 69) / 12)
        freqs.extend((f0 * h, 1 / h) for h in (1, 2, 3))
    total = 0.0
    for i in range(len(freqs)):
        for j in range(i + 1, len(freqs)):
            total += freqs[i][1] * freqs[j][1] * _pair_roughness(freqs[i][0], freqs[j][0])
    return total


def novelty(vectors: np.ndarray, width: int = 2) -> np.ndarray:
    """Foote novelty on a cosine self-similarity matrix of window descriptors."""
    count = len(vectors)
    if count < 2 * width + 1:
        return np.zeros(count)
    normed = vectors / (np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-9)
    similarity = normed @ normed.T
    sign = np.sign(np.arange(-width, width) + 0.5)
    kernel = np.outer(sign, sign)
    values = np.zeros(count)
    for center in range(width, count - width):
        block = similarity[center - width : center + width, center - width : center + width]
        values[center] = float(np.sum(block * kernel))
    return np.maximum(values, 0)


def _sounding(notes: list[dict], time: float) -> list[int]:
    return [n["pitch"] for n in notes if n["start"] <= time < n["end"]]


def analyze_energy(*, windows: list[tuple[float, float]], features: dict | None, onsets: np.ndarray,
                   active_layers: list[int], notes: list[dict], chords: list[dict], scale: set[int] | None,
                   boundaries: list[float], weights: dict | None = None) -> dict:
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    raw: dict[str, list[float | None]] = {key: [] for key in FACTORS}
    descriptors = []
    for (a, b), layers in zip(windows, active_layers, strict=True):
        seconds = max(b - a, 1e-6)
        if features is not None:
            raw["intensity"].append(float(mean_between(features["rms_db"], a, b)))
            chroma = np.asarray(mean_between(features["chroma"], a, b)).ravel()
            bands = [float(mean_between(features[f"band_{n}"], a, b)) for n in ("low", "mid", "high")]
            descriptors.append(np.concatenate([np.nan_to_num(chroma), np.nan_to_num(bands) / 60]))
        else:
            raw["intensity"].append(None)
        raw["density"].append(float(layers))
        raw["rhythmicActivity"].append(float(((onsets >= a) & (onsets < b)).sum()) / seconds)
        raw["harmonicInstability"].append(_instability(chords, scale, a, b))
        probe = [a + seconds * k / 4 for k in range(4)]
        sounding = [_sounding(notes, t) for t in probe]
        raw["roughness"].append(float(np.mean([roughness(s) for s in sounding])) if notes else None)
        spans = [max(s) - min(s) for s in sounding if len(s) > 1]
        raw["registerSpan"].append(float(np.mean(spans)) if spans else (0.0 if notes else None))
        raw["expectation"].append(_expectation(a, b, boundaries))
    raw["novelty"] = novelty(np.array(descriptors)).tolist() if descriptors else [None] * len(windows)
    normalised = {key: _normalise(values) for key, values in raw.items()}
    composite = []
    for index in range(len(windows)):
        parts = {k: normalised[k][index] for k in FACTORS if normalised[k][index] is not None}
        total = sum(weights[k] for k in parts)
        composite.append(round(sum(weights[k] * v for k, v in parts.items()) / total, 3) if total else None)
    return {
        "windows": [[round(a, 3), round(b, 3)] for a, b in windows],
        "factors": [
            {
                "id": key,
                "label": label,
                "kind": kind,
                "method": method,
                "raw": [None if v is None else round(float(v), 3) for v in raw[key]],
                "normalised": normalised[key],
            }
            for key, (label, kind, method) in FACTORS.items()
        ],
        "composite": {"values": composite, "weights": weights,
                      "note": "Media ponderada de factores normalizados. No es una medida objetiva de la tensión."},
        "peaks": _peaks(composite, windows),
        "limitations": [
            "Cada factor se normaliza dentro de la canción: no es comparable entre canciones.",
            "La rugosidad usa las notas transcritas, no el espectro real.",
            "La loudness integrada (LUFS) no se calcula; se usa RMS.",
        ],
    }


def _instability(chords: list[dict], scale: set[int] | None, a: float, b: float) -> float | None:
    inside = [c for c in chords if c["end"] > a and c["start"] < b and c["label"] != "N"]
    if not inside:
        return None
    values = []
    for chord in inside:
        classes = chord_pitch_classes(chord["label"])
        outside = len(classes - scale) / max(len(classes), 1) if scale else 0.0
        values.append(0.6 * outside + 0.4 * (1 - float(chord.get("score") or 0)))
    return float(np.mean(values))


def _expectation(a: float, b: float, boundaries: list[float], horizon: float = 8.0) -> float:
    """Rises from 0 to 1 over the `horizon` seconds that precede the next section boundary."""
    middle = (a + b) / 2
    ahead = [x - middle for x in boundaries if x > middle]
    if not ahead or ahead[0] > horizon:
        return 0.0
    return 1 - ahead[0] / horizon


def _peaks(values: list[float | None], windows: list) -> list[dict]:
    peaks = []
    clean = [v if v is not None else -1 for v in values]
    for i in range(1, len(clean) - 1):
        if clean[i] >= 0.7 and clean[i] >= clean[i - 1] and clean[i] >= clean[i + 1]:
            peaks.append({"start": windows[i][0], "end": windows[i][1], "value": clean[i]})
    return sorted(peaks, key=lambda p: -p["value"])[:8]
