"""Estimated musical functions of each track, from explicit rules over data already measured.

Inputs are plain dicts (tracks as the API stores them, motifs, sections), so the same rules serve the
pipeline, the API and the tests. Every function carries a qualitative confidence and its reasons: the
scores of the rules are not calibrated probabilities.
"""

from __future__ import annotations

from .activity import active_share
from .taxonomy import FUNCTIONS, INSTRUMENT_FAMILIES, LEGACY_ROLES, family_of

OSTINATO_COVERAGE = 0.35
TRANSITION_WINDOW = 3.0


def confidence_from_score(score: float | None) -> str:
    """Qualitative level of a rule score. Rule scores are sums of weights, never probabilities."""
    if score is None:
        return "media"
    return "alta" if score >= 0.85 else "media" if score >= 0.65 else "baja"


def _entry(function_id: str, confidence: str, reasons: list[str], basis: str = "rules") -> dict:
    return {
        "function": function_id,
        "label": FUNCTIONS[function_id][0],
        "family": family_of(function_id),
        "confidence": confidence,
        "basis": basis,
        "reasons": reasons,
    }


def _from_roles(track: dict) -> list[dict]:
    return [
        _entry(LEGACY_ROLES[role["role"]], confidence_from_score(role.get("score")), list(role.get("reasons", [])))
        for role in track.get("roles", [])
        if role.get("role") in LEGACY_ROLES
    ]


def _motif_coverage(track: dict, motifs: list[dict], duration: float) -> tuple[float, int]:
    """Share of the song covered by the track's most repeated motif, and its number of occurrences."""
    best = (0.0, 0)
    for motif in motifs:
        if motif.get("trackKey") != track["key"]:
            continue
        covered = sum(max(0.0, o["end"] - o["start"]) for o in motif["occurrences"])
        share = covered / max(duration, 1e-6)
        if share > best[0]:
            best = (share, len(motif["occurrences"]))
    return best


def _near_boundaries(regions: list[dict], boundaries: list[float]) -> bool:
    """True when every active region of the track starts or ends close to a section boundary."""
    if not regions or not boundaries:
        return False
    for region in regions:
        close = min(min(abs(region["start"] - b), abs(region["end"] - b)) for b in boundaries)
        if close > TRANSITION_WINDOW or region["end"] - region["start"] > 2 * TRANSITION_WINDOW:
            return False
    return True


def estimate_functions(tracks: list[dict], motifs: list[dict], sections: list[dict], duration: float) -> dict:
    """Return {trackKey: [function entries]} ordered from the most to the least supported."""
    boundaries = [s["start"] for s in sections[1:]]
    estimated: dict[str, list[dict]] = {}
    for track in tracks:
        if track["key"] == "original":
            estimated[track["key"]] = []
            continue
        entries = _from_roles(track)
        regions = track.get("activity", {}).get("regions", [])
        presence = active_share(regions, 0, duration) if duration else 0.0
        coverage, repeats = _motif_coverage(track, motifs, duration)
        if coverage >= OSTINATO_COVERAGE and repeats >= 4:
            # A repeated figure is an ostinato; it only becomes the main function when the layer is a pulse (or has
            # none). A bass or a pad that repeats is still a bass or a pad: ostinato is then its second function.
            main_is_pulse = not entries or entries[0]["function"] == "pulse"
            entries.insert(
                0 if main_is_pulse else 1,
                _entry(
                    "ostinato",
                    "media" if coverage < 0.6 else "alta",
                    [f"Un mismo motivo se repite {repeats} veces y ocupa el {coverage:.0%} de la canción"],
                ),
            )
        if track.get("hasAudio") and not track.get("activeSource") and not track.get("isDrum"):
            entries.append(_entry("texture", "baja", ["Solo hay audio, sin notas transcritas: se trata como sonido"]))
        if _near_boundaries(regions, boundaries):
            entries.append(_entry("transition", "media", ["Solo suena cerca de los cambios de sección"]))
        elif 0 < presence < 0.08 and track.get("isDrum"):
            entries.append(_entry("accent", "baja", [f"Suena solo el {presence:.0%} del tiempo, en golpes aislados"]))
        estimated[track["key"]] = _unique(entries)
    _split_melodies(tracks, estimated, duration)
    return estimated


def _split_melodies(tracks: list[dict], estimated: dict, duration: float) -> None:
    """With several melodic tracks, the most present one stays lead and the others answer it."""
    melodic = [t for t in tracks if any(e["function"] == "lead" for e in estimated.get(t["key"], []))]
    if len(melodic) < 2:
        return
    melodic.sort(key=lambda t: -active_share(t.get("activity", {}).get("regions", []), 0, max(duration, 1e-6)))
    for track in melodic[1:]:
        entries = estimated[track["key"]]
        for index, entry in enumerate(entries):
            if entry["function"] == "lead":
                entries[index] = _entry(
                    "countermelody",
                    "baja",
                    [*entry["reasons"], f"Otra línea melódica ({melodic[0]['label']}) está presente más tiempo"],
                )


def _unique(entries: list[dict]) -> list[dict]:
    seen, result = set(), []
    for entry in entries:
        if entry["function"] not in seen:
            seen.add(entry["function"])
            result.append(entry)
    return result[:3]


def track_family(track: dict, functions: list[dict]) -> str:
    """Colour family: the main function, else the instrument, else unclassified."""
    if functions:
        return functions[0]["family"]
    instrument = (track.get("instrument") or "").lower()
    if track.get("isDrum"):
        return "percussion"
    return INSTRUMENT_FAMILIES.get(instrument, "unclassified")


def user_functions(function_ids: list[str]) -> list[dict]:
    return [_entry(f, "alta", ["Asignado por ti"], basis="user") for f in function_ids if f in FUNCTIONS]


def with_native(configured: str | None, estimated: list[dict]) -> list[dict]:
    """A function set in the instrument comes first, as a fact; the estimates stay after it to compare."""
    if configured not in FUNCTIONS:
        return estimated
    native = _entry(configured, "alta", ["Configurada en SynthMate"], basis="native")
    return [native, *(entry for entry in estimated if entry["function"] != configured)]
