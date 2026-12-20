"""Estimated musical function of each layer, from explicit rules. Every score comes with its reasons."""

from __future__ import annotations

import numpy as np

from .types import Note

ROLES = ("base", "colchon", "pulso", "melodia", "destellos", "tension", "teclas", "ritmo")
MIN_ROLE_SCORE = 0.5


def describe_notes(notes: list[Note], active_seconds: float) -> dict:
    """Measurements the rules rely on."""
    starts = np.array(sorted(note.start for note in notes))
    attacks = 1 + int((np.diff(starts) > 0.03).sum()) if len(starts) else 0
    durations = np.array([note.duration for note in notes])
    sounding = float(durations.sum())
    seconds = max(active_seconds, 0.5)
    return {
        "medianPitch": float(np.median([n.pitch for n in notes])),
        "attacksPerSecond": round(attacks / seconds, 2),
        "medianDuration": round(float(np.median(durations)), 2),
        "notesPerAttack": round(len(notes) / max(attacks, 1), 2),
        "polyphony": round(sounding / seconds, 2),
        "pitchRange": int(np.ptp([n.pitch for n in notes])),
    }


def estimate_roles(
    notes: list[Note], active_seconds: float, is_drum: bool = False, source_hint: str | None = None
) -> list[dict]:
    """Return every role with enough support. An empty list means unknown."""
    if is_drum:
        return [{"role": "ritmo", "score": 0.95, "reasons": ["Capa de percusión"]}]
    if len(notes) < 4:
        return []
    d = describe_notes(notes, active_seconds)
    chordal, dense = d["notesPerAttack"] >= 1.8, d["attacksPerSecond"] >= 3
    rules = {
        "base": [
            (0.6, d["medianPitch"] < 52, f"Registro grave (mediana MIDI {d['medianPitch']:.0f})"),
            (0.2, not chordal, "Casi siempre una nota a la vez"),
            (0.2, source_hint == "bass", "Procede del stem de bajo"),
        ],
        "colchon": [
            (0.5, d["medianDuration"] >= 1.2, f"Notas largas (mediana {d['medianDuration']} s)"),
            (0.3, d["polyphony"] >= 1.8, f"Varias notas sostenidas a la vez ({d['polyphony']})"),
            (0.2, d["attacksPerSecond"] < 2, "Pocos ataques"),
        ],
        "pulso": [
            (0.5, dense, f"{d['attacksPerSecond']} ataques por segundo"),
            (0.3, d["medianDuration"] < 0.45, "Notas cortas"),
            (0.2, _regularity(notes) > 0.6, "Ataques a distancias regulares"),
        ],
        "melodia": [
            (0.35, 55 <= d["medianPitch"] <= 88, "Registro medio o agudo"),
            (0.35, d["notesPerAttack"] < 1.4, "Línea de una nota a la vez"),
            (0.3, 0.4 <= d["attacksPerSecond"] < 3.5 and d["pitchRange"] >= 5, "Movimiento de altura a ritmo cantable"),
        ],
        "destellos": [
            (0.5, d["medianPitch"] >= 76, "Registro muy agudo"),
            (0.5, d["attacksPerSecond"] < 1.2 and d["medianDuration"] < 1, "Apariciones breves y espaciadas"),
        ],
        "teclas": [
            (0.5, chordal, f"{d['notesPerAttack']} notas por ataque"),
            (0.3, d["medianDuration"] < 1.6, "Acordes que no se sostienen mucho"),
            (0.2, 48 <= d["medianPitch"] <= 76, "Registro medio"),
        ],
        "tension": [
            (0.6, _semitone_share(notes) > 0.2, "Roces de semitono frecuentes entre notas simultáneas"),
            (0.2, d["medianDuration"] >= 0.8, "Disonancias sostenidas"),
        ],
    }
    roles = []
    for role, conditions in rules.items():
        met = [(weight, reason) for weight, condition, reason in conditions if condition]
        score = sum(weight for weight, _ in met)
        # The first condition defines the role; the others only reinforce it.
        if conditions[0][1] and score > MIN_ROLE_SCORE:
            roles.append({"role": role, "score": round(score, 2), "reasons": [reason for _, reason in met]})
    return sorted(roles, key=lambda r: -r["score"])[:3]


def _regularity(notes: list[Note]) -> float:
    """Share of gaps between attacks that match the most common gap."""
    starts = np.array(sorted(note.start for note in notes))
    gaps = np.diff(starts)
    gaps = gaps[gaps > 0.03]
    return float(np.mean(np.abs(gaps - np.median(gaps)) < 0.15 * np.median(gaps))) if len(gaps) else 0.0


def _semitone_share(notes: list[Note]) -> float:
    """Share of notes that overlap another one a semitone (or major seventh / minor ninth) apart."""
    ordered = sorted(notes, key=lambda n: n.start)
    clashing = 0
    for index, note in enumerate(ordered):
        for other in ordered[index + 1 : index + 12]:
            if other.start >= note.end - 0.1:
                break
            if abs(other.pitch - note.pitch) in (1, 11, 13):
                clashing += 1
                break
    return clashing / max(len(ordered), 1)
