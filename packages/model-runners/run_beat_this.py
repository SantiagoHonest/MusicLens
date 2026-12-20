"""Beat and downbeat tracking with Beat This! (ISMIR 2024)."""

from common import conv_smoke_test, main, pick_device, report


def run(request):
    import numpy as np
    import soundfile as sf
    import torch
    from beat_this.inference import Audio2Frames
    from beat_this.model.postprocessor import Postprocessor

    device, warning = pick_device(request.get("device", "auto"), conv_smoke_test)
    audio, sample_rate = sf.read(request["audio"], dtype="float32", always_2d=True)
    report(progress=0.2)
    tracker = Audio2Frames(checkpoint_path=request["weights"], device=device)
    beat_logits, downbeat_logits = tracker(audio, sample_rate)
    beats, downbeats = Postprocessor(type="minimal")(beat_logits, downbeat_logits)
    activation = torch.sigmoid(beat_logits).cpu().numpy()
    frames = np.clip(np.round(np.asarray(beats) * 50).astype(int), 0, len(activation) - 1)
    return {
        "beats": np.asarray(beats).round(4).tolist(),
        "downbeats": np.asarray(downbeats).round(4).tolist(),
        # Network activation at each beat: a heuristic score, not a calibrated probability.
        "scores": activation[frames].round(3).tolist(),
        "device": device,
        "warnings": [warning] if warning else [],
        "torch": torch.__version__,
    }


if __name__ == "__main__":
    main(run)
