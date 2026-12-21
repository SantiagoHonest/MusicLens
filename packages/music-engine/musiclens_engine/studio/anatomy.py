"""Exploded view of a composition: mix → families → tracks → voices → patterns, with what can be heard of each.

`separability` says how a piece can be listened to in isolation:
- `audio`: a real separated stem or the original recording;
- `midi`: only as an approximate MIDI reconstruction of the transcription;
- `none`: neither (for example a stem without notes that was muted by the separation).
"""

from __future__ import annotations

import numpy as np

from ..activity import active_share
from ..taxonomy import FAMILIES

MULTI_INSTRUMENT_STEMS = {"other", "otros"}


def _separability(track: dict) -> str:
    if track.get("hasAudio"):
        return "audio"
    return "midi" if track.get("notes") else "none"


def _energy_share(tracks: list[dict]) -> dict[str, float | None]:
    """Share of the summed stem power, from each stem's level relative to the mix. Only for real stems."""
    powers = {
        t["key"]: 10 ** (t["levelVsMixDb"] / 10)
        for t in tracks
        if t.get("hasAudio") and t.get("levelVsMixDb") is not None
    }
    total = sum(powers.values())
    return {key: round(value / total, 2) if total else None for key, value in powers.items()}


def _register(notes: list[dict]) -> dict | None:
    if not notes:
        return None
    pitches = np.array([n["pitch"] for n in notes])
    return {"low": int(np.percentile(pitches, 10)), "high": int(np.percentile(pitches, 90))}


def _track_warnings(track: dict) -> list[str]:
    warnings = list(track.get("warnings", []))
    name = (track.get("instrument") or track["key"]).lower()
    if track.get("hasAudio") and any(part in name for part in MULTI_INSTRUMENT_STEMS):
        warnings.append("Este stem puede contener varios instrumentos mezclados.")
    if not track.get("hasAudio") and track.get("notes"):
        warnings.append("No hay audio aislado: se escucha como reconstrucción MIDI aproximada.")
    return warnings


def build_anatomy(tracks: list[dict], voices: dict[str, list[dict]], motifs: list[dict], duration: float) -> dict:
    energy = _energy_share(tracks)
    families: dict[str, dict] = {}
    for track in tracks:
        family = track.get("family", "unclassified")
        node = families.setdefault(
            family,
            {"id": f"family:{family}", "kind": "family", "label": FAMILIES[family], "family": family, "children": []},
        )
        track_motifs = [m for m in motifs if m["trackKey"] == track["key"]]
        node["children"].append(
            {
                "id": f"track:{track['key']}",
                "kind": "track",
                "key": track["key"],
                "label": track["label"],
                "family": family,
                "source": track.get("source"),
                "instrument": track.get("instrument"),
                "functions": track.get("functions", []),
                "separability": _separability(track),
                "presence": round(active_share(track.get("regions", []), 0, duration), 2) if duration else None,
                "energyShare": energy.get(track["key"]),
                "register": _register(track.get("notes", [])),
                "noteCount": len(track.get("notes", [])),
                "warnings": _track_warnings(track),
                "children": [
                    {
                        "id": f"voice:{voice['id']}",
                        "kind": "voice",
                        "voiceId": voice["id"],
                        "label": voice["label"],
                        "family": family,
                        "separability": "midi",
                        "register": {"low": voice["register"]["low"], "high": voice["register"]["high"]},
                        "noteCount": voice["noteCount"],
                        "children": [],
                    }
                    for voice in voices.get(track["key"], [])
                ]
                + [
                    {
                        "id": f"motif:{motif['id']}",
                        "kind": "pattern",
                        "motifId": motif["id"],
                        "label": f"Motivo {motif['id'].split('#m')[-1]} · {len(motif['occurrences'])} apariciones",
                        "family": family,
                        "separability": "midi",
                        "noteCount": len(motif["pitches"]),
                        "children": [],
                    }
                    for motif in track_motifs
                ],
            }
        )
    ordered = [families[key] for key in FAMILIES if key in families]
    return {
        "root": {"id": "mix", "kind": "mix", "label": "Mezcla", "separability": "audio", "children": ordered},
        "counts": {
            "families": len(ordered),
            "tracks": len(tracks),
            "voices": sum(len(v) for v in voices.values()),
            "patterns": len(motifs),
        },
        "legend": {
            "audio": "Audio real (original o stem separado)",
            "midi": "Reconstrucción MIDI aproximada",
            "none": "No se puede escuchar aislado",
        },
    }
