"""Metric context for rhythm: subdivision, metric weights and syncopation.

Syncopation is not "any attack off the beat". Following Longuet-Higgins and Lee (1984), an attack on a weak
position is syncopated only when the next stronger position is left silent (the attack "carries over" it). A run of
straight eighths is therefore not syncopated, while an offbeat followed by a rest on the beat is. The subdivision
(binary 4 per beat or ternary 3 per beat) is chosen from the onsets themselves, not assumed.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

BINARY, TERNARY = 4, 3
TERNARY_ADVANTAGE = 0.7  # ternary must fit clearly better than binary to be chosen
RECURRENT_SHARE = 0.5
METHOD = ("Longuet-Higgins y Lee: un ataque en una posición métrica débil es síncopa cuando la siguiente posición "
          "más fuerte queda en silencio.")


def choose_subdivision(positions: list[float]) -> int:
    """`positions`: onset positions in beats (beat index plus fraction). Returns 3 or 4 steps per beat."""
    fractions = np.array([p % 1 for p in positions])
    off = fractions[(fractions > 0.08) & (fractions < 0.92)]
    if off.size < 3:
        return BINARY

    def error(steps: int) -> float:
        return float(np.mean(np.abs(off * steps - np.round(off * steps)) / steps))

    return TERNARY if error(TERNARY) < error(BINARY) * TERNARY_ADVANTAGE else BINARY


def beat_weights(beats_per_bar: int) -> list[int]:
    """Weight of each beat: 0 for the downbeat, lower is weaker. Even metres have a strong middle beat."""
    weights = []
    for beat in range(beats_per_bar):
        if beat == 0:
            weights.append(0)
        elif beats_per_bar >= 4 and beats_per_bar % 2 == 0 and beat == beats_per_bar // 2:
            weights.append(-1)
        else:
            weights.append(-2 if beats_per_bar >= 4 and beats_per_bar % 2 == 0 else -1)
    return weights


def metric_weights(beats_per_bar: int, subdivisions: int) -> list[int]:
    """Weight of every step of the bar (beats_per_bar * subdivisions steps)."""
    beat_level = beat_weights(beats_per_bar)
    weakest_beat = min(beat_level)
    weights = []
    for step in range(beats_per_bar * subdivisions):
        beat, sub = divmod(step, subdivisions)
        if sub == 0:
            weights.append(beat_level[beat])
        elif subdivisions == BINARY and sub == 2:
            weights.append(weakest_beat - 1)
        else:
            weights.append(weakest_beat - (2 if subdivisions == BINARY else 1))
    return weights


def find_syncopations(bars: list[set[int]], weights: list[int], velocities: dict[tuple[int, int], float] | None = None
                      ) -> list[dict]:
    """`bars`: the set of attacked steps in each consecutive bar. An attack is syncopated when, before the next
    attack, a silent position is stronger than it. Crossing the bar line counts (a tie over the downbeat)."""
    steps = len(weights)
    timeline = [(bar, step) for bar, hit in enumerate(bars) for step in sorted(hit)]
    accent_median = float(np.median(list(velocities.values()))) if velocities else None
    found = []
    for index, (bar, step) in enumerate(timeline):
        following = timeline[index + 1] if index + 1 < len(timeline) else None
        if following is None:
            break
        absolute, next_absolute = bar * steps + step, following[0] * steps + following[1]
        rests = [weights[position % steps] for position in range(absolute + 1, next_absolute)]
        if not rests or max(rests) <= weights[step]:
            continue
        event = {"bar": bar, "step": step, "strength": max(rests) - weights[step]}
        if velocities and accent_median is not None and (bar, step) in velocities:
            event["accented"] = velocities[(bar, step)] >= accent_median
        found.append(event)
    return found


def summarize(bars: list[set[int]], weights: list[int], velocities: dict[tuple[int, int], float] | None = None) -> dict:
    """Syncopations with their recurrent steps, an index per attack and the method, for the UI and the mentor."""
    events = find_syncopations(bars, weights, velocities)
    attacks = sum(len(hit) for hit in bars)
    hit_counts = Counter(step for hit in bars for step in hit)
    synco_counts = Counter(event["step"] for event in events)
    recurrent = sorted(step for step, count in synco_counts.items() if count >= RECURRENT_SHARE * hit_counts[step]
                       and hit_counts[step] >= RECURRENT_SHARE * len(bars))
    accented = [e for e in events if "accented" in e]
    return {
        "steps": recurrent,
        "index": round(len(events) / attacks, 3) if attacks else 0.0,
        "perBar": round(len(events) / len(bars), 2) if bars else 0.0,
        "events": events[:200],
        "meanStrength": round(float(np.mean([e["strength"] for e in events])), 2) if events else None,
        "accentChecked": bool(accented),
        "accentedShare": round(sum(e["accented"] for e in accented) / len(accented), 2) if accented else None,
        "weights": weights,
        "method": METHOD,
    }
