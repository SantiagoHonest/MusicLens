"""Decoding, probing and waveform peaks. The original file is only ever read."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

WORK_SAMPLE_RATE = 44100
SUPPORTED_AUDIO = {".mp3", ".wav", ".flac", ".m4a", ".webm", ".ogg"}
SUPPORTED_MIDI = {".mid", ".midi"}
PEAK_LEVELS = (256, 1024, 4096, 16384)


class AudioError(Exception):
    """The file cannot be used. The message is safe to show to the user."""


def ffmpeg_path() -> str:
    """Prefer the system FFmpeg; otherwise use the arm64 binary shipped with imageio-ffmpeg."""
    system = shutil.which("ffmpeg")
    if system:
        return system
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(path: Path) -> dict:
    """Read duration, codec, sample rate and channels from FFmpeg's own report."""
    result = subprocess.run(
        [ffmpeg_path(), "-hide_banner", "-nostdin", "-i", str(path)],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=60,
    )
    report = result.stderr
    stream = re.search(r"Audio: (\w+).*?, (\d+) Hz, ([^,\n]+)", report)
    if not stream:
        raise AudioError("El archivo no contiene una pista de audio legible o está dañado.")
    duration = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", report)
    layout = stream.group(3).strip()
    channels = {"mono": 1, "stereo": 2}.get(layout.split("(")[0])
    return {
        "codec": stream.group(1),
        "sampleRate": int(stream.group(2)),
        "channels": channels,
        "channelLayout": layout,
        "duration": _clock_to_seconds(duration.groups()) if duration else None,
    }


def _clock_to_seconds(parts: tuple[str, ...]) -> float:
    hours, minutes, seconds = parts
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def decode(source: Path, target: Path) -> dict:
    """Decode to 44.1 kHz stereo PCM16, the time base every later result refers to."""
    temporary = target.with_suffix(".partial.wav")
    result = subprocess.run(
        [
            ffmpeg_path(),
            "-hide_banner",
            "-nostdin",
            "-y",
            "-v",
            "error",
            "-i",
            str(source),
            "-vn",
            "-map",
            "0:a:0",
            "-ac",
            "2",
            "-ar",
            str(WORK_SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            "-map_metadata",
            "-1",
            "-fflags",
            "+bitexact",
            str(temporary),
        ],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if result.returncode != 0 or not temporary.exists():
        temporary.unlink(missing_ok=True)
        raise AudioError("No se pudo decodificar el archivo. Puede estar dañado o protegido.")
    info = sf.info(str(temporary))
    if info.frames < WORK_SAMPLE_RATE // 10:
        temporary.unlink(missing_ok=True)
        raise AudioError("El archivo no contiene audio suficiente para analizar.")
    temporary.replace(target)
    return {
        "sampleRate": info.samplerate,
        "channels": info.channels,
        "frames": info.frames,
        "duration": info.frames / info.samplerate,
        "decodeWarnings": [line for line in result.stderr.splitlines() if line.strip()][:10],
    }


def load_mono(path: Path, sample_rate: int = 22050) -> np.ndarray:
    import librosa

    signal, _ = librosa.load(str(path), sr=sample_rate, mono=True)
    return signal


def write_peaks(wav_path: Path, target: Path) -> dict:
    """Store min/max pairs at several resolutions. Reads in blocks so long files stay cheap."""
    base = PEAK_LEVELS[0]
    lows, highs = [], []
    with sf.SoundFile(str(wav_path)) as handle:
        for block in handle.blocks(blocksize=base * 1024, dtype="float32", always_2d=True):
            mono = block.mean(axis=1)
            padded = np.pad(mono, (0, -len(mono) % base)).reshape(-1, base)
            lows.append(padded.min(axis=1))
            highs.append(padded.max(axis=1))
        sample_rate = handle.samplerate
    low, high = np.concatenate(lows), np.concatenate(highs)
    levels = []
    for samples_per_peak in PEAK_LEVELS:
        factor = samples_per_peak // base
        pad = -len(low) % factor
        level_low = np.pad(low, (0, pad)).reshape(-1, factor).min(axis=1)
        level_high = np.pad(high, (0, pad)).reshape(-1, factor).max(axis=1)
        interleaved = np.stack([level_low, level_high], axis=1).ravel()
        levels.append(
            {
                "samplesPerPeak": samples_per_peak,
                "data": np.round(interleaved * 127).astype(int).tolist(),
            }
        )
    payload = {"sampleRate": sample_rate, "levels": levels}
    write_json_atomic(target, payload)
    return payload


def render_tempo_variant(source: Path, target: Path, rate: float) -> None:
    """Pitch-preserving time-stretch (FFmpeg atempo, WSOLA) used for slow listening."""
    temporary = target.with_suffix(".partial.wav")
    result = subprocess.run(
        [
            ffmpeg_path(),
            "-hide_banner",
            "-nostdin",
            "-y",
            "-v",
            "error",
            "-i",
            str(source),
            "-af",
            f"atempo={rate}",
            "-c:a",
            "pcm_s16le",
            "-map_metadata",
            "-1",
            "-fflags",
            "+bitexact",
            str(temporary),
        ],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if result.returncode != 0:
        temporary.unlink(missing_ok=True)
        raise AudioError("No se pudo generar la versión a otra velocidad.")
    temporary.replace(target)


def write_json_atomic(target: Path, payload) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".partial")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary.replace(target)
