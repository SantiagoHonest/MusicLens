"""Sections from changes in harmony, texture and active layers. Letters mean similarity, nothing more."""

from __future__ import annotations

import numpy as np

from .activity import active_share
from .features import mean_between
from .types import Beat, Section

CONTEXT_BARS = 4
MIN_SECTION_BARS = 4
MIN_NOVELTY = 0.12
SAME_FAMILY = 0.84
IDENTICAL = 0.95


def bar_windows(beats: list[Beat], duration: float) -> list[tuple[float, float]]:
    """Bars when downbeats are known, four-beat groups otherwise, two-second blocks with no pulse."""
    edges = [beat.time for beat in beats if beat.downbeat]
    if len(edges) < 3:
        edges = [beat.time for beat in beats[::4]]
    if len(edges) < 3:
        edges = list(np.arange(0, duration, 2.0))
    if edges[0] > 1.0:
        edges.insert(0, 0.0)
    else:
        edges[0] = 0.0
    edges = [edge for edge in edges if edge < duration - 0.3] + [duration]
    return list(zip(edges[:-1], edges[1:], strict=True))


def describe_window(
    start: float, end: float, features: dict, onsets: np.ndarray, activity: dict[str, list[dict]]
) -> dict:
    """Texture, harmony and active layers of a range, each scaled to 0..1 with fixed limits."""
    chroma = np.asarray(mean_between(features["chroma"], start, end))
    density = float(((onsets >= start) & (onsets < end)).sum()) / max(end - start, 1e-6)
    texture = [
        np.clip((mean_between(features["rms_db"], start, end) + 50) / 45, 0, 1),
        *(
            np.clip((mean_between(features[f"band_{band}"], start, end) + 40) / 40, 0, 1)
            for band in ("low", "mid", "high")
        ),
        np.clip(density / 8, 0, 1),
    ]
    return {
        "chroma": chroma / (np.linalg.norm(chroma) + 1e-9),
        "texture": np.array(texture, dtype=float),
        "layers": np.array([active_share(regions, start, end) for regions in activity.values()], dtype=float),
    }


def distance(a: dict, b: dict) -> dict:
    layers = float(np.abs(a["layers"] - b["layers"]).mean()) if len(a["layers"]) else 0.0
    parts = {
        "harmony": float(1 - a["chroma"] @ b["chroma"]),
        "texture": float(np.abs(a["texture"] - b["texture"]).mean()),
        "layers": layers,
    }
    parts["total"] = 0.35 * min(1, 2 * parts["harmony"]) + 0.35 * min(1, 2 * parts["texture"]) + 0.3 * layers
    return parts


def _average(items: list[dict]) -> dict:
    chroma = np.mean([item["chroma"] for item in items], axis=0)
    return {
        "chroma": chroma / (np.linalg.norm(chroma) + 1e-9),
        "texture": np.mean([item["texture"] for item in items], axis=0),
        "layers": np.mean([item["layers"] for item in items], axis=0),
    }


def find_sections(
    windows: list[tuple[float, float]], features: dict, onsets: np.ndarray, activity: dict[str, list[dict]]
) -> list[Section]:
    if not windows:
        return []
    bars = [describe_window(start, end, features, onsets, activity) for start, end in windows]
    # A fading tail is part of the last section, not a section of its own.
    edges = [0, *_boundaries(bars[: _musical_length(windows, bars)]), len(bars)]
    segments = [(a, b, _average(bars[a:b])) for a, b in zip(edges[:-1], edges[1:], strict=True)]
    labels, links = _label_segments([segment for _, _, segment in segments])
    sections = [
        Section(windows[a][0], windows[b - 1][1], label, None, similar)
        for (a, b, _), label, similar in zip(segments, labels, links, strict=True)
    ]
    _interpret_edges(sections, [segment["texture"][0] for _, _, segment in segments])
    return sections


def _musical_length(windows: list[tuple[float, float]], bars: list[dict]) -> int:
    """Number of bars left after dropping trailing quiet or incomplete ones."""
    lengths = [end - start for start, end in windows]
    typical_length, typical_level = np.median(lengths), np.median([bar["texture"][0] for bar in bars])
    count = len(bars)
    while count > 1 and (
        lengths[count - 1] < 0.7 * typical_length or bars[count - 1]["texture"][0] < typical_level - 0.25
    ):
        count -= 1
    return count


def _boundaries(bars: list[dict]) -> list[int]:
    """Bars where the preceding and following context differ most."""
    count = len(bars)
    novelty = np.zeros(count)
    for index in range(2, count - 1):
        size = min(CONTEXT_BARS, index, count - index)
        change = distance(_average(bars[index - size : index]), _average(bars[index : index + size]))["total"]
        # Short contexts near the edges compare single chords and overstate change.
        novelty[index] = change * (size / CONTEXT_BARS) ** 1.5
    threshold = max(MIN_NOVELTY, float(novelty.mean() + 0.6 * novelty.std()))
    chosen: list[int] = []
    for index in np.argsort(novelty)[::-1]:
        if novelty[index] < threshold:
            break
        near_edge = index < 2 or count - index < 2
        if not near_edge and all(abs(index - other) >= MIN_SECTION_BARS for other in chosen):
            chosen.append(int(index))
    return sorted(chosen)


def _label_segments(segments: list[dict]) -> tuple[list[str], list[list[dict]]]:
    families: list[int] = []
    similarities = [[1 - distance(a, b)["total"] for b in segments] for a in segments]
    labels: list[str] = []
    variants: dict[int, int] = {}
    for index in range(len(segments)):
        previous = max(range(index), key=lambda j: similarities[index][j], default=None)
        if previous is None or similarities[index][previous] < SAME_FAMILY:
            families.append(index)
            labels.append(_letter(len(set(families)) - 1))
            continue
        families.append(families[previous])
        if similarities[index][previous] >= IDENTICAL:
            labels.append(labels[previous])
        else:
            variants[families[previous]] = variants.get(families[previous], 0) + 1
            labels.append(labels[previous].rstrip("'") + "'" * variants[families[previous]])
    links = [
        [
            {"index": j, "similarity": round(similarities[i][j], 3)}
            for j in range(len(segments))
            if j != i and families[j] == families[i]
        ]
        for i in range(len(segments))
    ]
    return labels, links


def _letter(number: int) -> str:
    return chr(ord("A") + number) if number < 26 else f"S{number + 1}"


def _interpret_edges(sections: list[Section], loudness: list[float]) -> None:
    """Intro and outro are only suggested when the piece is clearly quieter at that end."""
    if len(sections) < 3:
        return
    middle = float(np.mean(loudness[1:-1]))
    typical = float(np.median([s.end - s.start for s in sections]))
    for position, name in ((0, "posible introducción"), (-1, "posible cierre")):
        section = sections[position]
        if loudness[position] < middle - 0.08 and section.end - section.start <= typical:
            section.interpretation = name
