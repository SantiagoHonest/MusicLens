"""Polyphonic transcription of one or several files with Basic Pitch (ONNX, CPU)."""

from common import main, report


def run(request):
    import logging
    import os

    # onnxruntime 1.32 enables telemetry on macOS unless this is set before import.
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"

    logging.disable(logging.WARNING)
    import onnxruntime

    onnxruntime.disable_telemetry_events()
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import Model, predict

    model_path = ICASSP_2022_MODEL_PATH.with_name("nmp.onnx")
    model = Model(model_path)
    outputs = {}
    for number, item in enumerate(request["items"]):
        _, _, events = predict(
            item["audio"],
            model,
            onset_threshold=item.get("onsetThreshold", 0.6),
            frame_threshold=item.get("frameThreshold", 0.4),
            minimum_note_length=item.get("minimumNoteMs", 100),
            minimum_frequency=item.get("minimumFrequency"),
            maximum_frequency=item.get("maximumFrequency"),
        )
        outputs[item["id"]] = [
            {
                "start": round(float(start), 4),
                "end": round(float(end), 4),
                "pitch": int(pitch),
                "velocity": max(1, min(127, int(round(float(amplitude) * 127)))),
                "confidence": round(float(amplitude), 3),
            }
            for start, end, pitch, amplitude, _ in sorted(events, key=lambda event: (event[0], event[2]))
        ]
        report(progress=(number + 1) / len(request["items"]) * 0.95)
    return {"notes": outputs, "device": "cpu", "warnings": []}


if __name__ == "__main__":
    main(run)
