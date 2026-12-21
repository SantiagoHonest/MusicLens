"""Compare two regions: what stays, what is new, what goes and what changes."""

from __future__ import annotations

import numpy as np

from .activity import active_share
from .features import mean_between

ACTIVE = 0.25


def describe_region(
    start: float,
    end: float,
    *,
    features: dict | None,
    onsets: np.ndarray,
    chords: list[dict],
    tracks: list[dict],
    motifs: list[dict],
) -> dict:
    """`tracks` items need: key, label, regions and notes (dicts with start, end, pitch)."""
    seconds = max(end - start, 1e-6)
    layers = {}
    for track in tracks:
        share = active_share(track["regions"], start, end)
        notes = [n for n in track["notes"] if start <= n["start"] < end]
        layers[track["key"]] = {
            "label": track["label"],
            "activeShare": round(share, 2),
            "notesPerSecond": round(len(notes) / seconds, 2) if track["notes"] else None,
            "medianPitch": float(np.median([n["pitch"] for n in notes])) if notes else None,
        }
    progression = []
    for chord in chords:
        if min(end, chord["end"]) - max(start, chord["start"]) > 0.2 and (
            not progression or progression[-1] != chord["label"]
        ):
            progression.append(chord["label"])
    measures = {"onsetsPerSecond": round(float(((onsets >= start) & (onsets < end)).sum()) / seconds, 2)}
    if features is not None:
        measures |= {
            "loudnessDb": round(float(mean_between(features["rms_db"], start, end)), 1),
            "centroidHz": round(float(mean_between(features["centroid"], start, end))),
            "lowBandDb": round(float(mean_between(features["band_low"], start, end)), 1),
            "highBandDb": round(float(mean_between(features["band_high"], start, end)), 1),
        }
    present = [m["id"] for m in motifs if any(start <= o["start"] < end for o in m["occurrences"])]
    return {
        "start": start,
        "end": end,
        "progression": progression,
        "layers": layers,
        "measures": measures,
        "motifs": present,
    }


def compare_regions(a: dict, b: dict) -> dict:
    common, added, removed, modified = [], [], [], []
    for key in a["layers"]:
        before, after = a["layers"][key], b["layers"][key]
        was, now = before["activeShare"] >= ACTIVE, after["activeShare"] >= ACTIVE
        item = {"kind": "track", "ref": key, "label": before["label"]}
        if was and not now:
            removed.append({**item, "detail": "Deja de sonar"})
        elif now and not was:
            added.append({**item, "detail": "Entra"})
        elif was and now:
            changes = _layer_changes(before, after)
            (modified if changes else common).append(
                {**item, "detail": "; ".join(changes) or "Sin cambios apreciables"}
            )
    _compare_sets("chord", set(a["progression"]) - {"N"}, set(b["progression"]) - {"N"}, common, added, removed)
    _compare_sets("motif", set(a["motifs"]), set(b["motifs"]), common, added, removed)
    for name, (label, unit, minimum) in MEASURES.items():
        if name in a["measures"] and name in b["measures"]:
            delta = b["measures"][name] - a["measures"][name]
            if abs(delta) >= minimum:
                modified.append(
                    {
                        "kind": "measure",
                        "ref": name,
                        "label": label,
                        "detail": f"{a['measures'][name]} → {b['measures'][name]} {unit}".strip(),
                    }
                )
    return {"a": a, "b": b, "common": common, "added": added, "removed": removed, "modified": modified}


MEASURES = {
    "loudnessDb": ("Nivel", "dB", 2.0),
    "centroidHz": ("Centroide espectral (relacionado con el brillo)", "Hz", 250),
    "onsetsPerSecond": ("Densidad de ataques", "ataques/s", 0.7),
    "lowBandDb": ("Proporción de graves", "dB", 3.0),
    "highBandDb": ("Proporción de agudos", "dB", 3.0),
}


def _layer_changes(before: dict, after: dict) -> list[str]:
    changes = []
    if before["notesPerSecond"] and after["notesPerSecond"]:
        ratio = after["notesPerSecond"] / before["notesPerSecond"]
        if ratio > 1.35 or ratio < 0.74:
            changes.append(f"{before['notesPerSecond']} → {after['notesPerSecond']} notas/s")
    if before["medianPitch"] is not None and after["medianPitch"] is not None:
        shift = after["medianPitch"] - before["medianPitch"]
        if abs(shift) >= 4:
            changes.append(f"Registro {'+' if shift > 0 else ''}{shift:.0f} semitonos")
    return changes


def _compare_sets(kind: str, before: set, after: set, common: list, added: list, removed: list) -> None:
    for target, values in ((common, before & after), (added, after - before), (removed, before - after)):
        target += [{"kind": kind, "ref": value, "label": value, "detail": ""} for value in sorted(values)]


def spectral_changes(features: dict, duration: float, window: float = 4.0, limit: int = 12) -> list[dict]:
    """Largest changes in level and brightness between consecutive windows."""
    changes = []
    for time in np.arange(window, duration - window / 2, window / 2):
        for name, unit, scale in (("rms_db", "dB", 6.0), ("centroid", "Hz", 600.0), ("band_low", "dB", 8.0)):
            before = float(mean_between(features[name], time - window, time))
            after = float(mean_between(features[name], time, time + window))
            if abs(after - before) >= scale:
                changes.append(
                    {
                        "time": round(float(time), 2),
                        "feature": name,
                        "unit": unit,
                        "windowSec": window,
                        "before": round(before, 1),
                        "after": round(after, 1),
                        "size": abs(after - before) / scale,
                    }
                )
    changes.sort(key=lambda c: -c["size"])
    kept: list[dict] = []
    for change in changes:
        if all(k["feature"] != change["feature"] or abs(k["time"] - change["time"]) >= window for k in kept):
            kept.append(change)
    return sorted(kept[:limit], key=lambda c: c["time"])
