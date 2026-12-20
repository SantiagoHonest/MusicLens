"""Frame-level measurements. These are facts about the signal, not interpretations."""

from __future__ import annotations

import numpy as np

SAMPLE_RATE = 22050
HOP = 512
FRAME_SECONDS = HOP / SAMPLE_RATE
BANDS = {"low": (20, 250), "mid": (250, 2000), "high": (2000, 11025)}
SILENCE_DB = -55.0


def extract_features(signal: np.ndarray) -> dict[str, np.ndarray]:
    import librosa

    magnitude = np.abs(librosa.stft(signal, n_fft=2048, hop_length=HOP)).astype(np.float32)
    power = magnitude**2
    frequencies = librosa.fft_frequencies(sr=SAMPLE_RATE, n_fft=2048)
    rms = librosa.feature.rms(S=magnitude, frame_length=2048)[0]
    total = power.sum(axis=0) + 1e-12
    bands = {
        name: (10 * np.log10(power[(frequencies >= low) & (frequencies < high)].sum(axis=0) / total + 1e-6))
        for name, (low, high) in BANDS.items()
    }
    normalised = magnitude / (magnitude.sum(axis=0, keepdims=True) + 1e-9)
    flux = np.concatenate([[0], np.maximum(0, np.diff(normalised, axis=1)).sum(axis=0)])
    features = {
        "rms_db": to_db(rms),
        "onset": librosa.onset.onset_strength(
            S=librosa.power_to_db(librosa.feature.melspectrogram(S=power, sr=SAMPLE_RATE)), sr=SAMPLE_RATE
        ),
        "centroid": librosa.feature.spectral_centroid(S=magnitude, sr=SAMPLE_RATE)[0],
        "flux": flux,
        "chroma": librosa.feature.chroma_cqt(y=signal, sr=SAMPLE_RATE, hop_length=HOP, bins_per_octave=36),
        **{f"band_{name}": values for name, values in bands.items()},
    }
    frames = min(value.shape[-1] for value in features.values())
    features = {name: value[..., :frames].astype(np.float32) for name, value in features.items()}
    # Centroid is meaningless in silence, so it is masked instead of reported as a jump.
    features["centroid"][features["rms_db"] < SILENCE_DB] = np.nan
    return features


def to_db(amplitude: np.ndarray) -> np.ndarray:
    return 20 * np.log10(np.maximum(amplitude, 1e-5))


def rms_curve(signal: np.ndarray) -> np.ndarray:
    import librosa

    return to_db(librosa.feature.rms(y=signal, frame_length=2048, hop_length=HOP)[0]).astype(np.float32)


def detect_onsets(onset_strength: np.ndarray) -> np.ndarray:
    import librosa

    # With no variation there is nothing to detect; librosa would normalise noise into onsets.
    if onset_strength.size == 0 or onset_strength.max() < 1.0:
        return np.array([])
    frames = librosa.onset.onset_detect(onset_envelope=onset_strength, sr=SAMPLE_RATE, hop_length=HOP)
    return frames * FRAME_SECONDS


def find_silences(rms_db: np.ndarray, minimum_seconds: float = 0.4) -> list[dict]:
    return [
        {"start": start, "end": end}
        for start, end in mask_to_regions(rms_db < SILENCE_DB, FRAME_SECONDS)
        if end - start >= minimum_seconds
    ]


def mask_to_regions(mask: np.ndarray, frame_seconds: float) -> list[tuple[float, float]]:
    edges = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return [
        (round(float(s * frame_seconds), 3), round(float(e * frame_seconds), 3))
        for s, e in zip(starts, ends, strict=True)
    ]


def downsample(values: np.ndarray, factor: int) -> np.ndarray:
    """Average groups of frames, ignoring masked values."""
    padded = np.pad(values.astype(float), (0, -len(values) % factor), constant_values=np.nan).reshape(-1, factor)
    valid = np.isfinite(padded)
    counts = valid.sum(axis=1)
    sums = np.where(valid, padded, 0).sum(axis=1)
    return np.where(counts > 0, sums / np.maximum(counts, 1), np.nan)


def mean_between(values: np.ndarray, start: float, end: float) -> np.ndarray | float:
    """Mean over a time range for 1-D or (bins, frames) arrays."""
    first = int(start / FRAME_SECONDS)
    last = max(first + 1, int(np.ceil(end / FRAME_SECONDS)))
    window = values[..., first:last]
    if window.shape[-1] == 0:
        return np.zeros(values.shape[0]) if values.ndim == 2 else float("nan")
    finite = np.where(np.isfinite(window), window, 0).sum(axis=-1)
    return finite / np.maximum(np.isfinite(window).sum(axis=-1), 1)
