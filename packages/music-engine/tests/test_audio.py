import json

import numpy as np
import pytest
import soundfile as sf
from musiclens_engine import audio, fixtures


@pytest.fixture(scope="module")
def impulses(tmp_path_factory):
    return fixtures.write_fixture("impulses", tmp_path_factory.mktemp("fx")) / "mix.wav"


def test_probe_and_decode_keep_duration_and_original(impulses, tmp_path):
    before = audio.sha256_file(impulses)
    info = audio.probe(impulses)
    assert (info["sampleRate"], info["channels"]) == (44100, 2)
    decoded = audio.decode(impulses, tmp_path / "work.wav")
    assert decoded["duration"] == pytest.approx(12.0)
    assert audio.sha256_file(impulses) == before


@pytest.mark.parametrize("extension", ["mp3", "flac", "m4a"])
def test_decoded_formats_stay_aligned_with_the_original(impulses, tmp_path, extension):
    """Encoder padding must not shift the time axis."""
    import subprocess

    encoded = tmp_path / f"song.{extension}"
    subprocess.run([audio.ffmpeg_path(), "-v", "error", "-i", str(impulses), str(encoded)], check=True)
    audio.decode(encoded, tmp_path / "work.wav")
    signal = sf.read(str(tmp_path / "work.wav"))[0][:, 0]
    for second in range(1, 12):
        window = np.abs(signal[second * 44100 - 4410 : second * 44100 + 4410])
        assert abs(int(window.argmax()) - 4410) / 44100 < 0.03


@pytest.mark.parametrize("content", [b"", b"not audio at all" * 100, b"RIFF\x00\x00\x00\x00WAVEfmt "])
def test_corrupt_files_raise_a_readable_error(tmp_path, content):
    path = tmp_path / "broken.wav"
    path.write_bytes(content)
    with pytest.raises(audio.AudioError):
        audio.probe(path)
        audio.decode(path, tmp_path / "work.wav")


def test_peaks_have_every_level_and_the_right_length(impulses, tmp_path):
    audio.write_peaks(impulses, tmp_path / "peaks.json")
    peaks = json.loads((tmp_path / "peaks.json").read_text())
    for level in peaks["levels"]:
        expected = int(np.ceil(12 * 44100 / level["samplesPerPeak"]))
        assert abs(len(level["data"]) / 2 - expected) <= 1
        assert max(level["data"]) > 100


@pytest.mark.parametrize("rate", [0.5, 0.75])
def test_slow_version_keeps_events_in_place(impulses, tmp_path, rate):
    target = tmp_path / "slow.wav"
    audio.render_tempo_variant(impulses, target, rate)
    signal = np.abs(sf.read(str(target))[0][:, 0])
    assert len(signal) / 44100 * rate == pytest.approx(12.0, abs=0.1)
    for second in range(1, 12):
        centre = int(second / rate * 44100)
        window = signal[centre - 6000 : centre + 6000]
        assert abs(int(window.argmax()) - 6000) / 44100 * rate < 0.06
