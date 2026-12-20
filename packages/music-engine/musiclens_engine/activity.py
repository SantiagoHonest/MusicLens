"""When each layer is playing: adaptive threshold with hysteresis, plus entry and exit events."""

from __future__ import annotations

import numpy as np

from .features import FRAME_SECONDS, mask_to_regions
from .types import Note

MIN_REGION = 0.35
MAX_GAP = 0.9
# A stem this far below the mix is most likely bleed from other sources.
RESIDUAL_DB = -32.0


def audio_activity(rms_db: np.ndarray, mix_rms_db: np.ndarray) -> dict:
    """Active regions of a stem. `presence` separates a real layer from separation residue."""
    loud = float(np.percentile(rms_db, 95))
    mix_loud = float(np.percentile(mix_rms_db, 95))
    relative = loud - mix_loud
    presence = "residual" if relative < RESIDUAL_DB else "present"
    if loud < -60:
        presence = "silent"
    floor = float(np.percentile(rms_db, 5))
    # On/off levels follow the layer's own dynamics, limited by the mix so bleed is not "activity".
    switch_on = max(loud - 22, mix_loud - 38, min(floor + 8, loud - 8))
    switch_off = switch_on - 6
    regions = [] if presence != "present" else _merge(_hysteresis(rms_db, switch_on, switch_off))
    return {
        "presence": presence,
        "regions": regions,
        "thresholdDb": round(switch_on, 1),
        "levelVsMixDb": round(relative, 1),
    }


def _hysteresis(values: np.ndarray, switch_on: float, switch_off: float) -> list[tuple[float, float]]:
    mask, active = np.zeros(len(values), dtype=bool), False
    for index, value in enumerate(values):
        active = value > (switch_off if active else switch_on)
        mask[index] = active
    return mask_to_regions(mask, FRAME_SECONDS)


def note_activity(notes: list[Note], max_gap: float = 2.5) -> dict:
    regions = [(note.start, note.end) for note in sorted(notes, key=lambda n: n.start)]
    return {
        "presence": "present" if notes else "silent",
        "regions": _merge(regions, max_gap),
        "thresholdDb": None,
        "levelVsMixDb": None,
    }


def _merge(regions: list[tuple[float, float]], max_gap: float = MAX_GAP) -> list[dict]:
    merged: list[list[float]] = []
    for start, end in regions:
        if merged and start - merged[-1][1] <= max_gap:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [{"start": round(s, 3), "end": round(e, 3)} for s, e in merged if e - s >= MIN_REGION]


def active_share(regions: list[dict], start: float, end: float) -> float:
    covered = sum(max(0.0, min(end, r["end"]) - max(start, r["start"])) for r in regions)
    return covered / max(end - start, 1e-6)
