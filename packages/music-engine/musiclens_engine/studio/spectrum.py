"""Audio measurements on demand: octave-band energy over time, and sonority descriptors of a region.

Files are read in blocks with soundfile, so a whole stem is never held in memory. Everything here is a measurement
of the signal; hypotheses (reverberation, modulation) are labelled as such by the caller.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile

# Octave bands centred from 31.5 Hz to 16 kHz.
BAND_CENTERS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
FRAME_SECONDS = 0.5
FFT_SIZE = 4096
FLOOR_DB = -90.0


def band_edges() -> list[tuple[float, float]]:
    return [(c / np.sqrt(2), c * np.sqrt(2)) for c in BAND_CENTERS]


def _mono(block: np.ndarray) -> np.ndarray:
    return block.mean(axis=1) if block.ndim == 2 else block


def band_energy_over_time(path: Path) -> dict:
    """Energy per octave band (dB) every half second. About 10 values per frame: tiny to cache."""
    info = soundfile.info(str(path))
    rate = info.samplerate
    hop = int(rate * FRAME_SECONDS)
    freqs = np.fft.rfftfreq(FFT_SIZE, 1 / rate)
    masks = [(freqs >= low) & (freqs < high) for low, high in band_edges()]
    window = np.hanning(FFT_SIZE)
    frames = []
    for block in soundfile.blocks(str(path), blocksize=hop, overlap=0, dtype="float32", always_2d=True):
        mono = _mono(block)
        # Average every FFT window inside the half second, so short events are not missed.
        mono = np.pad(mono, (0, -len(mono) % FFT_SIZE)).reshape(-1, FFT_SIZE)
        power = (np.abs(np.fft.rfft(mono * window, axis=1)) ** 2).mean(axis=0) / FFT_SIZE
        frames.append([10 * np.log10(power[m].sum() + 1e-12) for m in masks])
    values = np.maximum(np.array(frames, dtype=np.float32), FLOOR_DB) if frames else np.zeros((0, len(masks)))
    return {"frameSeconds": FRAME_SECONDS, "centers": BAND_CENTERS, "db": values}


def read_region(path: Path, start: float, end: float) -> tuple[np.ndarray, int]:
    """Stereo (frames, 2) float32 for a region. Mono files are duplicated."""
    info = soundfile.info(str(path))
    rate = info.samplerate
    first, last = int(start * rate), int(min(end, info.duration) * rate)
    data, _ = soundfile.read(str(path), start=first, stop=max(last, first + 1), dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    return data[:, :2], rate


def spectrogram(mono: np.ndarray, rate: int, bins: int = 96, max_frames: int = 480) -> dict:
    """Log-frequency magnitude (dB) for display: `bins` rows from 30 Hz to Nyquist, at most `max_frames` columns."""
    size = 2048
    hop = max(256, len(mono) // max_frames)
    if len(mono) < size:
        mono = np.pad(mono, (0, size - len(mono)))
    count = 1 + (len(mono) - size) // hop
    window = np.hanning(size)
    freqs = np.fft.rfftfreq(size, 1 / rate)
    edges = np.geomspace(30, rate / 2, bins + 1)
    index = np.clip(np.searchsorted(edges, freqs) - 1, -1, bins - 1)
    image = np.full((bins, count), FLOOR_DB, dtype=np.float32)
    for column in range(count):
        frame = mono[column * hop : column * hop + size] * window
        power = np.abs(np.fft.rfft(frame)) ** 2
        summed = np.bincount(index[index >= 0], weights=power[index >= 0], minlength=bins)
        image[:, column] = 10 * np.log10(summed + 1e-10)
    image = np.maximum(image, image.max() - 80)
    return {
        "bins": bins,
        "frames": count,
        "hopSeconds": hop / rate,
        "minHz": 30,
        "maxHz": rate / 2,
        "minDb": float(image.min()),
        "maxDb": float(image.max()),
        # Quantised to 0..255 for a compact JSON payload.
        "data": np.round((image - image.min()) / max(float(np.ptp(image)), 1e-6) * 255).astype(int).tolist(),
    }


def envelope(mono: np.ndarray, rate: int, step: float = 0.01) -> np.ndarray:
    hop = max(1, int(rate * step))
    frames = len(mono) // hop
    if frames == 0:
        return np.array([FLOOR_DB])
    trimmed = mono[: frames * hop].reshape(frames, hop)
    return 20 * np.log10(np.sqrt((trimmed**2).mean(axis=1)) + 1e-6)


def attack_and_decay(env_db: np.ndarray, step: float = 0.01) -> dict:
    """Median rise time (from 10 % to 90 % of each peak) and fall time to 20 dB below the peak."""
    linear = 10 ** (env_db / 20)
    peaks = [i for i in range(1, len(linear) - 1)
             if linear[i] >= linear[i - 1] and linear[i] > linear[i + 1] and env_db[i] > env_db.max() - 30]
    attacks, decays = [], []
    for peak in peaks[:200]:
        start = peak
        while start > 0 and linear[start - 1] < linear[start] and linear[start] > 0.1 * linear[peak]:
            start -= 1
        rise = (peak - start) * step
        if rise > 0:
            attacks.append(rise * 0.8)
        end = peak
        while end < len(env_db) - 1 and env_db[end] > env_db[peak] - 20 and end - peak < 800:
            end += 1
        decays.append((end - peak) * step)
    return {
        "attackSeconds": round(float(np.median(attacks)), 3) if attacks else None,
        "decaySeconds": round(float(np.median(decays)), 3) if decays else None,
        "peaks": len(peaks),
    }


def modulation(env_db: np.ndarray, step: float = 0.01) -> dict | None:
    """Strongest periodicity of the level between 0.5 and 12 Hz: a tremolo or LFO candidate."""
    if len(env_db) < 300:
        return None
    centred = env_db - env_db.mean()
    spectrum = np.abs(np.fft.rfft(centred * np.hanning(len(centred))))
    freqs = np.fft.rfftfreq(len(centred), step)
    band = (freqs >= 0.5) & (freqs <= 12)
    if not band.any():
        return None
    peak = int(np.argmax(np.where(band, spectrum, 0)))
    strength = float(spectrum[peak] / (np.median(spectrum[band]) + 1e-9))
    return {"rateHz": round(float(freqs[peak]), 2), "prominence": round(strength, 1)} if strength > 6 else None


def resonances(spectrum_db: np.ndarray, freqs: np.ndarray, limit: int = 6) -> list[dict]:
    """Narrow peaks well above the smoothed spectrum: resonant frequencies candidates."""
    kernel = np.ones(31) / 31
    smooth = np.convolve(spectrum_db, kernel, mode="same")
    excess = spectrum_db - smooth
    found = []
    for i in np.argsort(-excess):
        if excess[i] < 8 or freqs[i] < 40:
            break
        if all(abs(freqs[i] - f["hz"]) / f["hz"] > 0.1 for f in found):
            found.append({"hz": round(float(freqs[i]), 1), "excessDb": round(float(excess[i]), 1)})
        if len(found) >= limit:
            break
    return found


MAX_WINDOWS = 48
MIN_WINDOW_SECONDS = 2.0
SAMPLE_SECONDS = 4.0


def evolution_windows(start: float, end: float) -> list[tuple[float, float]]:
    """Consecutive windows covering the whole region: 2 s or longer, at most MAX_WINDOWS (multi-resolution)."""
    length = max(end - start, 1e-3)
    size = max(MIN_WINDOW_SECONDS, length / MAX_WINDOWS)
    count = max(1, int(np.ceil(length / size - 1e-6)))
    return [(start + i * size, min(end, start + (i + 1) * size)) for i in range(count)]


def _window_measures(mono: np.ndarray, rate: int) -> dict:
    size = 2048
    if len(mono) < size:
        mono = np.pad(mono, (0, size - len(mono)))
    window = np.hanning(size)
    frames = np.array([mono[i : i + size] * window for i in range(0, len(mono) - size + 1, size)])
    power = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    freqs = np.fft.rfftfreq(size, 1 / rate)
    totals = power.sum(axis=1) + 1e-12
    loud = 10 * np.log10(totals / size) > 10 * np.log10(totals.max() / size) - 40
    centroid = (power * freqs).sum(axis=1) / totals
    flatness = np.exp(np.mean(np.log(power + 1e-12), axis=1)) / (np.mean(power, axis=1) + 1e-12)
    rms = float(np.sqrt(np.mean(mono**2)))
    bands = []
    for low, high in band_edges():
        mask = (freqs >= low) & (freqs < high)
        bands.append(round(float(10 * np.log10(power[:, mask].sum(axis=1).mean() + 1e-12)), 1))
    return {
        "centroidHz": round(float(np.median(centroid[loud]))) if loud.any() else None,
        "flatness": round(float(np.median(flatness[loud])), 3) if loud.any() else None,
        "rmsDb": round(20 * np.log10(rms + 1e-9), 1),
        "bandsDb": bands,
    }


def sonority_evolution(path: Path, start: float, end: float) -> dict:
    """Spectral descriptors per window over the whole region. Each window is measured on a centred sample of at
    most SAMPLE_SECONDS, so the cost is bounded; the real coverage is reported, never implied."""
    windows = evolution_windows(start, end)
    readings, sampled = [], 0.0
    for a, b in windows:
        length = min(SAMPLE_SECONDS, b - a)
        middle = (a + b) / 2
        stereo, rate = read_region(path, middle - length / 2, middle + length / 2)
        sampled += len(stereo) / rate
        readings.append({"start": round(a, 3), "end": round(b, 3), **_window_measures(stereo.mean(axis=1), rate)})
    region = max(end - start, 1e-6)
    return {
        "windows": readings,
        "bandsHz": BAND_CENTERS,
        "coverage": {
            "regionSeconds": round(region, 2),
            "windowSeconds": round(windows[0][1] - windows[0][0], 2) if windows else 0,
            "sampledSeconds": round(sampled, 2),
            "share": round(min(1.0, sampled / region), 3),
        },
    }


def describe_sonority(stereo: np.ndarray, rate: int) -> dict:
    mono = stereo.mean(axis=1)
    size = 4096
    window = np.hanning(size)
    hop = size
    frames = [mono[i : i + size] * window for i in range(0, max(len(mono) - size, 1), hop)] or [
        np.pad(mono, (0, max(0, size - len(mono))))[:size] * window
    ]
    power = np.array([np.abs(np.fft.rfft(f)) ** 2 for f in frames])
    freqs = np.fft.rfftfreq(size, 1 / rate)
    totals = power.sum(axis=1) + 1e-12
    centroid = (power * freqs).sum(axis=1) / totals
    bandwidth = np.sqrt((power * (freqs[None, :] - centroid[:, None]) ** 2).sum(axis=1) / totals)
    flatness = np.exp(np.mean(np.log(power + 1e-12), axis=1)) / (np.mean(power, axis=1) + 1e-12)
    normalised = power / totals[:, None]
    flux = np.sqrt((np.diff(normalised, axis=0).clip(min=0) ** 2).sum(axis=1)) if len(power) > 1 else np.array([0])
    mean_spectrum = 10 * np.log10(power.mean(axis=0) + 1e-12)
    left, right = stereo[:, 0], stereo[:, 1]
    mid, side = (left + right) / 2, (left - right) / 2
    correlation = float(np.corrcoef(left, right)[0, 1]) if np.std(left) > 1e-6 and np.std(right) > 1e-6 else 1.0
    env = envelope(mono, rate)
    rms = env[env > env.max() - 60]
    timing = attack_and_decay(env)
    edges = band_edges()
    bands = []
    for (low, high), center in zip(edges, BAND_CENTERS, strict=True):
        mask = (freqs >= low) & (freqs < high)
        bands.append({"hz": center, "db": round(float(10 * np.log10(power[:, mask].sum(axis=1).mean() + 1e-12)), 1)})
    return {
        "measurements": {
            "centroidHz": round(float(np.median(centroid))),
            "bandwidthHz": round(float(np.median(bandwidth))),
            "flatness": round(float(np.median(flatness)), 3),
            "fluxMean": round(float(np.mean(flux)), 4),
            "rmsDb": round(float(np.mean(rms)), 1) if rms.size else None,
            "crestDb": round(float(20 * np.log10((np.abs(mono).max() + 1e-9) / (np.sqrt(np.mean(mono**2)) + 1e-9))), 1),
            "dynamicRangeDb": round(float(np.percentile(rms, 95) - np.percentile(rms, 10)), 1) if rms.size else None,
            "stereoCorrelation": round(correlation, 2),
            "sideToMidDb": round(float(10 * np.log10((side**2).mean() + 1e-12) - 10 * np.log10((mid**2).mean() + 1e-12)), 1),
            "balanceDb": round(float(10 * np.log10((left**2).mean() + 1e-12) - 10 * np.log10((right**2).mean() + 1e-12)), 1),
            **timing,
        },
        "bands": bands,
        "spectrum": {
            "hz": [round(float(f), 1) for f in freqs[1::8]],
            "db": [round(float(v), 1) for v in mean_spectrum[1::8]],
        },
        "envelope": {"stepSeconds": 0.01, "db": [round(float(v), 1) for v in env[:: max(1, len(env) // 1200)]]},
        "hypotheses": _hypotheses(timing, flatness, modulation(env), resonances(mean_spectrum, freqs), correlation),
    }


def _hypotheses(timing: dict, flatness: np.ndarray, mod: dict | None, peaks: list[dict], correlation: float) -> list:
    """Sound-design readings. They are hypotheses about how it might be made, never recovered settings."""
    items = []
    decay = timing.get("decaySeconds")
    if decay and decay > 1.2:
        items.append({"id": "reverb", "text": f"Colas largas (~{decay:.1f} s hasta -20 dB): posible reverberación o "
                      "notas muy sostenidas.", "confidence": "baja"})
    attack = timing.get("attackSeconds")
    if attack is not None:
        kind = "percusivo" if attack < 0.02 else "suave" if attack > 0.12 else "intermedio"
        items.append({"id": "attack", "text": f"Ataque {kind} (subida mediana {attack * 1000:.0f} ms).",
                      "confidence": "media"})
    if float(np.median(flatness)) > 0.25:
        items.append({"id": "noise", "text": "Mucho contenido ruidoso frente al armónico.", "confidence": "media"})
    if mod:
        items.append({"id": "modulation", "text": f"Modulación periódica del nivel a {mod['rateHz']} Hz: posible "
                      "trémolo, LFO o patrón rítmico.", "confidence": "baja"})
    if peaks:
        items.append({"id": "resonance", "text": "Resonancias marcadas cerca de "
                      + ", ".join(f"{p['hz']:.0f} Hz" for p in peaks[:3]) + ".", "confidence": "baja"})
    if correlation < 0.5:
        items.append({"id": "width", "text": "Imagen estéreo ancha: los canales se parecen poco.", "confidence": "media"})
    return items
