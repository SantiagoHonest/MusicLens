"""Run the real pipeline on the generated fixtures and report measured accuracy and cost.

Usage: .venv/bin/python scripts/evaluate_models.py --profile standard --out docs/evaluation.json
"""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]

from musiclens_engine.adapters.registry import create_adapters  # noqa: E402
from musiclens_engine.evaluate import (  # noqa: E402
    compare_chords,
    compare_notes,
    compare_times,
    signal_to_distortion,
)
from musiclens_engine.fixtures import FIXTURES, write_fixture  # noqa: E402
from musiclens_engine.pipeline import Pipeline  # noqa: E402
from musiclens_engine.types import notes_from_dicts  # noqa: E402

# Fixture layers each Demucs stem should contain.
STEM_CONTENT = {"drums": ["drums"], "bass": ["bass"], "other": ["pad", "pluck", "piano"]}


class QuietSink:
    def __init__(self):
        self.messages = []

    def stage(self, name, status, progress=0.0, message=None):
        if message:
            self.messages.append(f"{name}: {message}")

    def result(self, name, payload):
        pass


def evaluate(name: str, folder: Path, profile: str, adapters: dict, cache: Path) -> dict:
    fixture = folder / name
    if not (fixture / "truth.json").exists():
        write_fixture(name, folder)
    truth = json.loads((fixture / "truth.json").read_text())
    sink = QuietSink()
    started = time.time()
    state = Pipeline(cache / name, adapters, profile, sink).run(fixture / "mix.wav")
    report = {
        "fixture": name,
        "audioSeconds": round(truth["duration"], 1),
        "totalSeconds": round(time.time() - started, 1),
        "models": [{k: m.get(k) for k in ("model", "device", "seconds", "peakRssMb")} for m in state.manifest],
        "pulseClear": state.beat_map["pulse"]["clear"],
        "key": state.key["label"],
        "expectedKey": truth.get("key"),
        "form": [s.label for s in state.sections],
        "messages": sink.messages,
    }
    if truth["beats"]:
        report["beats"] = compare_times(truth["beats"], [b.time for b in state.beats])
        report["downbeats"] = compare_times(truth["downbeats"], [b.time for b in state.beats if b.downbeat])
    if truth["chords"]:
        report["chordTriadShare"] = compare_chords(truth["chords"], state.chords)
        report["chordExactShare"] = compare_chords(truth["chords"], state.chords, simplify=False)
    if truth["sections"]:
        report["sectionBoundaries"] = compare_times(
            [s["start"] for s in truth["sections"][1:]], [s.start for s in state.sections[1:]], 1.0
        )
    report["notes"] = note_report(truth, state)
    report["stemsSdrDb"] = stem_report(fixture, state, cache / name)
    return report


def note_report(truth: dict, state) -> dict:
    layers = {key: notes_from_dicts(value["notes"]) for key, value in truth["tracks"].items()}
    pitched = [n for key, notes in layers.items() if key != "drums" for n in notes]
    rows = {}
    for key, track in state.tracks.items():
        stem = key.split(":")[-1]
        expected = (
            [n for layer in STEM_CONTENT.get(stem, []) for n in layers.get(layer, [])]
            if key.startswith("stem:")
            else pitched
        )
        for source, notes in (track.alternatives or ({track.source: track.notes} if track.notes else {})).items():
            if expected:
                rows[f"{key} · {source}"] = compare_notes(expected, notes)
    combined = [n for t in state.tracks.values() if t.source == "yourmt3" for n in t.notes]
    bass = state.tracks.get("stem:bass")
    if combined:
        combined += bass.alternatives.get("yourmt3", []) if bass else []
        rows["mezcla completa · yourmt3"] = compare_notes(pitched, combined)
    return rows


def stem_report(fixture: Path, state, cache: Path) -> dict:
    result = {}
    for stem, layers in STEM_CONTENT.items():
        track = state.tracks.get(f"stem:{stem}")
        references = [fixture / "stems" / f"{layer}.wav" for layer in layers]
        references = [path for path in references if path.exists()]
        if track and references:
            reference = sum(sf.read(str(path))[0][:, 0] for path in references)
            result[stem] = signal_to_distortion(reference, sf.read(str(cache / track.audio_path))[0][:, 0])
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="standard", choices=["light", "standard", "deep"])
    parser.add_argument("--models-dir", required=True)
    parser.add_argument("--fixtures", nargs="*", default=[n for n in FIXTURES if n != "impulses"])
    parser.add_argument("--out")
    parser.add_argument("--cache")
    args = parser.parse_args()
    adapters = create_adapters(ROOT / "packages" / "model-runners", Path(args.models_dir))
    with tempfile.TemporaryDirectory() as temporary:
        cache = Path(args.cache or temporary)
        reports = []
        for name in args.fixtures:
            reports.append(
                evaluate(name, ROOT / "fixtures" / "generated", args.profile, adapters, cache / args.profile)
            )
            print(json.dumps(reports[-1], ensure_ascii=False), flush=True)
    if args.out:
        Path(args.out).write_text(
            json.dumps({"profile": args.profile, "reports": reports}, ensure_ascii=False, indent=1)
        )


if __name__ == "__main__":
    sys.exit(main())
