"""Source separation with Demucs v4. Stems keep the exact length and start of the input."""

from pathlib import Path

from common import conv_smoke_test, main, pick_device, report


def run(request):
    import soundfile as sf
    import torch
    from demucs.apply import apply_model
    from demucs.states import load_model

    device, warning = pick_device(request.get("device", "auto"), conv_smoke_test)
    torch.manual_seed(0)
    model = load_model(request["weights"])
    model.eval()
    audio, sample_rate = sf.read(request["audio"], dtype="float32", always_2d=True)
    if sample_rate != model.samplerate:
        raise ValueError(f"Expected {model.samplerate} Hz, got {sample_rate}")
    mixture = torch.from_numpy(audio.T.copy())
    reference = mixture.mean(0)
    center, scale = reference.mean(), reference.std() + 1e-8
    total = mixture.shape[-1]

    def on_chunk(info):
        if info.get("state") == "end":
            report(progress=min(0.95, 0.05 + 0.9 * info["segment_offset"] / total))

    report(progress=0.05)
    with torch.inference_mode():
        stems = apply_model(
            model,
            ((mixture - center) / scale)[None],
            device=device,
            shifts=request.get("shifts", 0),
            split=True,
            overlap=0.25,
            callback=on_chunk,
        )[0]
    # The removed mean is shared out so the stems add up to the original.
    stems = stems.cpu() * scale + center / len(model.sources)

    folder = Path(request["outputDir"])
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, stem in zip(model.sources, stems, strict=True):
        path = folder / f"{name}.wav"
        sf.write(str(path), stem.clamp(-1, 1).numpy().T, sample_rate, subtype="PCM_16")
        files[name] = path.name
    residual = mixture - stems.sum(0)
    energy = float(mixture.pow(2).mean())
    residual_db = 10 * float(torch.log10(residual.pow(2).mean() / max(energy, 1e-12) + 1e-12))
    return {
        "files": files,
        "device": device,
        "warnings": [warning] if warning else [],
        "reconstructionResidualDb": round(residual_db, 1),
        "torch": torch.__version__,
    }


if __name__ == "__main__":
    main(run)
