"""Multi-instrument transcription of the full mix with YourMT3+ (YPTF.MoE+Multi, via mt3-infer)."""

import contextlib
import sys

from common import conv_smoke_test, main, pick_device, report


def run(request):
    import soundfile as sf
    import torch

    device, warning = pick_device(request.get("device", "auto"), conv_smoke_test)
    # The library prints to stdout, which is reserved for progress messages.
    with contextlib.redirect_stdout(sys.stderr):
        from mt3_infer.adapters.yourmt3 import YourMT3Adapter

        adapter = YourMT3Adapter(model_key="yptf_moe_nops")
        adapter.load_model(request["weights"], device=device)
        audio, sample_rate = sf.read(request["audio"], dtype="float32", always_2d=True)
        segments = adapter.preprocess(audio.mean(axis=1), sample_rate)
    report(progress=0.1)
    tokens = []
    batch = request.get("batchSize", 4)
    for start in range(0, len(segments), batch):
        with contextlib.redirect_stdout(sys.stderr):
            tokens += adapter.forward(segments[start : start + batch])
        report(progress=0.1 + 0.85 * min(1, (start + batch) / len(segments)))
    with contextlib.redirect_stdout(sys.stderr):
        midi = adapter.decode(tokens)
    midi.save(request["midiPath"])
    return {
        "device": device,
        "warnings": [warning] if warning else [],
        "torch": torch.__version__,
        "segments": len(segments),
    }


if __name__ == "__main__":
    main(run)
