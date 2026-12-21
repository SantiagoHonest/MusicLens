"""ListeningScript v1: a commented listening prepared before playback, never generated during it.

A script is an ordered list of cues. Each cue comes from a Composition Insight or a Story event that has evidence,
and carries its own timing: when to prepare attention (anticipate), when the phenomenon sounds (perceive), when
an explanation fits after enough listening (understand), and which range to repeat or investigate. Timing
depends on the kind of phenomenon (an entry, a motif, a gradual timbre change, a transition, the form), on the
length of the text and on the chosen density, not on a fixed lead time. The browser derives the active cue from
the playback clock (`apps/web/src/studio/attention.ts`); this module only builds and validates the script.
"""

from __future__ import annotations

import hashlib
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..services.library import Song
from . import analyzers

SCHEMA_VERSION = "1"
WORDS_PER_SECOND = 3.0  # comfortable reading of short Spanish sentences
FOCUSES = {
    "global": None,
    "development": {"development", "temporal", "transitions", "motifs"},
    "layers": {"layers", "register", "voices"},
    "harmony": {"harmony"},
    "rhythm": {"rhythm"},
    "motifs": {"motifs"},
    "sound": {"sound", "sonority"},
    "tension": {"energy", "transitions", "silence"},
}
STYLES = ("inmersiva", "acompanada", "entrenamiento")
DENSITIES = {"esencial": (24.0, 6), "equilibrada": (14.0, 12), "detallada": (8.0, 24)}  # min gap, max cues
PRESETS = {
    "enjoy": {"title": "Escuchar y disfrutar", "focus": "global", "style": "inmersiva", "density": "esencial"},
    "layers": {"title": "Reconocer capas", "focus": "layers", "style": "acompanada", "density": "equilibrada"},
    "development": {"title": "Comprender el desarrollo", "focus": "development", "style": "acompanada",
                    "density": "equilibrada"},
    "ear": {"title": "Entrenar el oído", "focus": "global", "style": "entrenamiento", "density": "esencial"},
}

Span = tuple[float, float]


class Window(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: float = Field(ge=0)
    end: float = Field(ge=0)

    @model_validator(mode="after")
    def ordered(self) -> Window:
        if self.end < self.start:
            raise ValueError("end before start")
        return self


class Cue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=64)
    insightId: str | None = Field(None, max_length=64)
    techniqueId: str | None = Field(None, max_length=60)
    kind: Literal["entry", "motif", "gradual", "relation", "harmony", "transition", "form", "silence", "event"]
    dimension: str = Field(max_length=40)
    title: str = Field(max_length=200)
    question: str = Field("", max_length=400)
    anticipateText: str = Field("", max_length=200)
    perceiveText: str = Field("", max_length=200)
    short: str = Field(max_length=400)
    long: str = Field("", max_length=2000)
    phenomenon: Window
    anticipate: Window | None = None
    perceive: Window
    understand: Window
    context: Window
    loop: Window
    tracks: list[str] = Field(default_factory=list, max_length=12)
    evidenceIds: list[str] = Field(default_factory=list, max_length=50)
    provenance: str = Field(max_length=40)
    confidence: Literal["alta", "media", "baja"]
    priority: float = Field(ge=0, le=1)
    readingSeconds: float = Field(ge=0, le=30)
    listeningSeconds: float = Field(ge=0, le=600)
    reveal: Literal["immediate", "after-listening", "on-demand"]
    repeat: Literal["once", "each-pass"] = "once"
    enabled: bool = True
    visualization: dict | None = None
    listen: list[dict] = Field(default_factory=list, max_length=12)
    experiment: dict | None = None
    transfer: str = Field("", max_length=600)


def reading_seconds(text: str) -> float:
    return round(min(8.0, max(1.5, len(text.split()) / WORDS_PER_SECOND)), 2)


def _clamp(span: Span, duration: float) -> dict:
    start = max(0.0, min(span[0], duration))
    return {"start": round(start, 3), "end": round(max(start, min(span[1], duration)), 3)}


def timing(kind: str, start: float, end: float, short: str, duration: float) -> dict:
    """Per-phenomenon policy. Anticipation ends where the phenomenon starts; understanding starts only after
    enough listening; gradual changes and form are read over their whole span, never at their first seconds."""
    length = max(end - start, 0.5)
    read = reading_seconds(short)
    lead = {"entry": 3.0, "motif": 2.5, "harmony": 3.0, "transition": 4.0, "relation": 2.0, "gradual": 3.0,
            "silence": 2.0}.get(kind)
    listen = {
        "entry": min(length, 4.0),
        "motif": min(length, 6.0),
        "gradual": length * 0.6,
        "relation": min(length, 8.0),
        "harmony": min(length, 6.0),
        "transition": min(length, 6.0),
        "silence": length,
        "form": length,
    }.get(kind, min(length, 4.0))
    understand_at = start + listen if kind != "form" else end
    return {
        "anticipate": _clamp((start - lead, start), duration) if lead and start - lead >= 0 else None,
        "perceive": _clamp((start, min(end, start + max(2.0, min(length, 6.0)))), duration),
        "understand": _clamp((understand_at, understand_at + max(read * 1.5, 4.0)), duration),
        "context": _clamp((start - 6.0, end + 6.0), duration),
        "loop": _clamp((max(0.0, start - 2.0), min(end + 2.0, start + 30.0)), duration),
        "readingSeconds": read,
        "listeningSeconds": round(listen, 2),
    }


KIND_BY_TECHNIQUE = {
    "timbral-development": "gradual", "density-change": "entry", "entries-transitions": "transition",
    "motif-variation": "motif", "pattern-recontextualization": "motif", "repetition-expectation": "motif",
    "stable-harmony-motion": "relation", "rhythmic-complementarity": "relation", "prominence-alternation": "relation",
    "register-contrast": "relation", "possible-masking": "relation", "silence-contrast": "silence",
    "material-expansion": "form", "scene-continuity": "form",
}


def _cue_id(source: str, start: float) -> str:
    return "cue-" + hashlib.sha1(f"{source}|{round(start, 1)}".encode()).hexdigest()[:12]


def _confidence(item: dict) -> str:
    return "baja" if item["status"] == "question" else "media" if item["changed"] == "interpretation" else "alta"


def cue_from_insight(item: dict, style: str, duration: float) -> dict:
    kind = KIND_BY_TECHNIQUE.get(item["techniqueId"], "event")
    tracks = item["elements"]["tracks"]
    times = timing(kind, item["start"], item["end"], item["summary"], duration)
    training = style == "entrenamiento"
    return {
        "id": _cue_id(item["id"], item["start"]), "insightId": item["id"], "techniqueId": item["techniqueId"],
        "kind": kind, "dimension": item["dimension"], "title": item["title"], "question": item["question"],
        "anticipateText": item["question"] if training else _attention_hint(kind),
        "perceiveText": "" if training else item["concept"],
        "short": item["summary"], "long": item["explanation"],
        "phenomenon": _clamp((item["start"], item["end"]), duration), **times,
        "tracks": tracks[:12], "evidenceIds": item["evidenceIds"][:50],
        "provenance": item["facts"][0]["provenance"] if item["facts"] else "pedagogical-interpretation",
        "confidence": _confidence(item), "priority": round(min(1.0, max(0.0, item["priority"])), 3),
        "reveal": "after-listening" if training else "immediate",
        "visualization": item["visualization"], "listen": item["listen"][:12], "experiment": item["experiment"],
        "transfer": item["transfer"],
    }


def _attention_hint(kind: str) -> str:
    return {
        "entry": "Atento: algo va a cambiar en la textura.",
        "motif": "Escucha la figura que viene.",
        "gradual": "Fíjate en cómo evoluciona el sonido.",
        "relation": "Escucha cómo se reparten el espacio las capas.",
        "harmony": "Escucha el bajo y los acordes.",
        "transition": "Llega un cambio de sección.",
        "silence": "Escucha lo que deja de sonar.",
    }.get(kind, "")


def cue_from_section(section: dict, previous: dict | None, duration: float) -> dict | None:
    """A form cue at the end of a section: a synthesis, not a load at the start."""
    if previous is None:
        return None
    text = f"Termina {previous['label']}. Empieza {section['label']}."
    changes = section.get("changes", {})
    if changes.get("added") or changes.get("removed"):
        text += f" Entra: {', '.join(changes['added']) or 'nada'}; sale: {', '.join(changes['removed']) or 'nada'}."
    times = timing("transition", section["start"], min(section["end"], section["start"] + 8), text, duration)
    return {
        "id": _cue_id(f"section:{section['id']}", section["start"]), "insightId": None, "techniqueId": None,
        "kind": "transition", "dimension": "temporal", "title": f"Sección {section['label']}",
        "question": "¿Qué cambia al empezar esta sección?", "anticipateText": _attention_hint("transition"),
        "perceiveText": f"Sección {section['label']}", "short": text, "long": "",
        "phenomenon": _clamp((section["start"], section["end"]), duration), **times,
        "tracks": [], "evidenceIds": [], "provenance": "symbolic-inferred", "confidence": "media", "priority": 0.4,
        "reveal": "immediate", "visualization": {"visualization": "composition-story", "mode": "timeline"},
        "listen": [{"label": "Antes y después", "region": times["context"], "source": "original"}],
        "experiment": None, "transfer": "",
    }


def _matches_focus(cue: dict, focus: str) -> bool:
    wanted = FOCUSES.get(focus)
    return wanted is None or cue["dimension"] in wanted or (focus == "development" and cue["kind"] == "transition")


def select_cues(candidates: list[dict], density: str) -> list[dict]:
    """Greedy by priority with spacing and a penalty for repeating a technique; then in time order."""
    gap, limit = DENSITIES[density]
    chosen: list[dict] = []
    used: dict[str | None, int] = {}
    ranked = sorted(candidates, key=lambda c: -c["priority"])
    for cue in ranked:
        repeats = used.get(cue["techniqueId"], 0)
        if repeats and cue["priority"] * (0.6 ** repeats) < 0.25:
            continue
        start = cue["perceive"]["start"]
        if any(abs(start - other["perceive"]["start"]) < gap for other in chosen):
            continue
        chosen.append(cue)
        used[cue["techniqueId"]] = repeats + 1
        if len(chosen) >= limit:
            break
    return sorted(chosen, key=lambda c: c["perceive"]["start"])


def fingerprint(song: Song) -> str:
    return f"{song.project.active_run_id}:{len(song.corrections)}"


EMPHASIS_BOOST = 0.25


def apply_emphasis(candidates: list[dict], emphasis: dict) -> list[dict]:
    """Personalise the pool before selection: drop techniques already studied, favour what a study is looking at.

    Only the order of preference changes. A cue still needs its evidence, so nothing is added that the data lacks.
    """
    skip = set(emphasis.get("skipTechniques", []))
    regions = emphasis.get("regions", [])
    kept = [c for c in candidates if c.get("techniqueId") not in skip]
    for cue in kept:
        window = cue["perceive"]
        if any(window["start"] < end and window["end"] > start for start, end in regions):
            cue["priority"] = min(1.0, cue["priority"] + EMPHASIS_BOOST)
    return kept


def generate(song: Song, focus: str, style: str, density: str, emphasis: dict | None = None) -> dict:
    """Cues and limitations for a song. Nothing is invented: with no reliable example the script says so."""
    analyzers.require_analysis(song)
    duration = song.project.duration or 0
    insights = analyzers.run_cached(song, "insights", {})["data"]["insights"]
    story = analyzers.run_cached(song, "story", {})["data"]
    candidates = [cue_from_insight(item, style, duration) for item in insights]
    sections = story["sections"]
    for previous, section in zip([None, *sections[:-1]], sections, strict=True):
        cue = cue_from_section(section, previous, duration)
        if cue:
            candidates.append(cue)
    candidates = [Cue(**c).model_dump() for c in candidates if _matches_focus(c, focus)]
    if emphasis:
        candidates = apply_emphasis(candidates, emphasis)
    cues = select_cues(candidates, density)
    limitations = [
        "Los comentarios salen de descubrimientos con evidencia; no todas las piezas tienen de todo.",
        "Los tiempos se derivan de la duración de cada fenómeno y de la longitud del texto, no de un adelanto fijo.",
    ]
    if not cues:
        limitations.insert(0, "No hay ejemplos fiables para este enfoque: prueba otro enfoque o la exploración libre.")
    if emphasis:
        limitations.append("Guion personalizado: da prioridad a los fragmentos que se investigan y omite técnicas ya "
                           "estudiadas; no añade comentarios sin evidencia.")
    if style == "entrenamiento":
        limitations.append("En entrenamiento las explicaciones se revelan solo cuando las pides, tras escuchar.")
    return {"cues": cues, "limitations": limitations}
