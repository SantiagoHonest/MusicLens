"""The complete guided tour (8 stops) and the 10-minute session, built on the learning engine.

Both are ordinary learning paths, so they share sessions, progress, resume, the scene orchestrator and the notebook
with paths A–J and N1–N10; each stop links to the paths that go deeper. A stop declares what data it needs: when the
song lacks it (no reliable bars, no layers to isolate, no motifs, a single section) the stop is adapted or skipped
with the reason, never faked. Recognition exercises offer options only when the analysis supports an answer, and
they never grade: they show what the data say next to what the person heard.
"""

from __future__ import annotations

from collections import Counter

from ..services.library import Song
from . import analyzers

# Requirement → (what to do when missing, message). "adapt" keeps the stop with a note; "skip" jumps it.
REQUIREMENTS = {
    "bars": ("skip", "La canción no tiene un pulso fiable: se omite la actividad de compases."),
    "isolation": ("adapt", "No hay stems ni notas por capa: se escucha la mezcla en lugar de aislar capas."),
    "layers": ("skip", "Hacen falta al menos dos capas con notas o audio."),
    "motifs": ("skip", "No se detectaron motivos repetidos en esta canción."),
    "chords": ("skip", "No hay acordes estimados en esta canción."),
    "sections": ("skip", "La canción tiene una sola sección: no hay desarrollo entre secciones que comparar."),
}


def _audible_layers(song: Song) -> list[dict]:
    return [t for t in song.tracks() if t["key"] != "original" and (t["hasAudio"] or t["activeSource"])]


def _has(song: Song, requirement: str) -> bool:
    if requirement == "bars":
        return bool(song.beat_map()["pulse"] and song.beat_map()["pulse"]["clear"])
    if requirement == "isolation":
        return bool(_audible_layers(song))
    if requirement == "layers":
        return len(_audible_layers(song)) >= 2
    if requirement == "motifs":
        return bool(song.motifs())
    if requirement == "chords":
        return any(c["label"] != "N" for c in song.chords())
    if requirement == "sections":
        return len(song.sections()) >= 2
    return True


def check_requirements(song: Song, requires: list[str]) -> dict:
    """{"skipped": reason | None, "adapted": [notes]} for a stop."""
    adapted = []
    for requirement in requires:
        if _has(song, requirement):
            continue
        action, message = REQUIREMENTS[requirement]
        if action == "skip":
            return {"skipped": message, "adapted": adapted}
        adapted.append(message)
    return {"skipped": None, "adapted": adapted}


# --- Recognition exercises ----------------------------------------------------------------------


def _option(option_id: str, label: str, supported: bool) -> dict:
    return {"id": option_id, "label": label, "supported": supported}


def _recognize_sections(song: Song) -> dict | None:
    families = Counter(s["label"].rstrip("′'") for s in song.sections())
    if len(song.sections()) < 2:
        return None
    count = len(families)
    choices = sorted({1, 2, 3, 4, count})
    return {
        "question": "¿Cuántas secciones distintas has oído (sin contar las repeticiones)?",
        "options": [_option(str(n), str(n) if n < 4 else f"{n} o más", n == count or (n == 4 and count >= 4))
                    for n in choices if n <= 4 or n == count],
        "evidence": f"El análisis estima {count} tipos de sección: {', '.join(sorted(families))}.",
    }


def _recognize_idea(song: Song) -> dict | None:
    found = analyzers.run_cached(song, "insights", {})["data"]["insights"]
    techniques = {i["techniqueId"] for i in found}
    functions = {f["function"] for t in song.tracks() for f in t["functions"]}
    ideas = [
        ("motif", "Un motivo que vuelve", "motif-variation" in techniques or bool(song.motifs())),
        ("ostinato", "Una figura repetida (ostinato o patrón)", "ostinato" in functions
         or "pattern-recontextualization" in techniques),
        ("progression", "Una progresión de acordes", "stable-harmony-motion" in techniques
         or len({c["label"] for c in song.chords() if c["label"] != "N"}) >= 3),
        ("texture", "Una textura o un sonido que se transforma", "timbral-development" in techniques),
        ("several", "Varias ideas a la vez, o ninguna clara", False),
    ]
    if not any(supported for _, _, supported in ideas):
        return None
    return {
        "question": "¿Qué idea crees que organiza la pieza?",
        "options": [_option(i, label, supported) for i, label, supported in ideas],
        "evidence": "Los datos apoyan las opciones marcadas; varias pueden convivir y tu escucha puede ver otra.",
    }


def _recognize_entries(song: Song) -> dict | None:
    steps = analyzers.run_cached(song, "development", {})["data"].get("steps") or []
    if not steps:
        return None
    first = steps[0]
    added = {item["label"] for item in first["added"] if item["kind"] == "track"}
    removed = {item["label"] for item in first["removed"] if item["kind"] == "track"}
    if not added and not removed:
        return None
    labels = [t["label"] for t in _audible_layers(song)][:6]
    return {
        "question": "Al pasar a la siguiente sección, ¿qué capas entran?",
        "options": [*(_option(label, label, label in added) for label in labels),
                    _option("none", "No entra ninguna", not added)],
        "evidence": (f"Entran: {', '.join(sorted(added)) or 'ninguna'}. "
                     f"Salen: {', '.join(sorted(removed)) or 'ninguna'}."),
    }


def _recognize_movement(song: Song) -> dict | None:
    layers = analyzers.run_cached(song, "layers", {})["data"]
    rhythm = analyzers.run_cached(song, "rhythm", {})["data"]["layers"]
    rates = {r["key"]: r["onsetsPerSecond"] for r in rhythm if r["key"] != "original"}
    if len(rates) < 2:
        return None
    busiest = max(rates, key=rates.get)
    labels = {layer["key"]: layer["label"] for layer in layers["layers"]}
    return {
        "question": "¿De qué capa sale sobre todo el movimiento?",
        "options": [_option(key, labels.get(key, key), key == busiest) for key in list(rates)[:6]],
        "evidence": f"La capa con más ataques por segundo es {labels.get(busiest, busiest)} ({rates[busiest]:.1f}/s).",
    }


RECOGNITION = {
    "sections": _recognize_sections,
    "idea": _recognize_idea,
    "entries": _recognize_entries,
    "movement": _recognize_movement,
}


def recognition(song: Song, strategy: str | None) -> dict | None:
    if not strategy:
        return None
    try:
        return RECOGNITION[strategy](song)
    except analyzers.AnalyzerError:
        return None


def top_insight_region(song: Song) -> tuple[float, float] | None:
    found = analyzers.run_cached(song, "insights", {})["data"]["insights"]
    if not found:
        return None
    best = max(found, key=lambda item: item["priority"])
    return best["start"], best["end"]


# --- Paths ---------------------------------------------------------------------------------------


def tour_paths(step) -> dict[str, dict]:
    """`step` is learning.step, passed in to avoid a circular import."""
    stops = [
        step("listening", "Escucha la pieza entera sin mirar nada. ¿Qué carácter tiene? ¿Dónde notas cambios?",
             "overview", completion="listened", recognition="sections", reveal=True,
             stop=(1, "Escuchar y orientarse"), related=["loop-to-song"]),
        step("question", "¿Cuál es la idea que lo organiza todo? Formula tu hipótesis antes de mirar.", "discover",
             focus="top_insight", recognition="idea", reveal=True, analyzer="insights",
             stop=(2, "Descubrir la idea fundamental"), related=["motif", "motion"]),
        step("dismantle", "Desmonta la composición: escucha las capas una a una y reconstrúyela.", "anatomy",
             focus="densest", sequence="layers_progressive", analyzer="anatomy", completion="listened",
             experiment={"type": "remove_layer", "target": "most_prominent"}, requires=["isolation"],
             stop=(3, "Desmontar la composición"), related=["anatomy"]),
        step("comparison", "¿Cómo conviven las capas? Escucha dos juntas y por separado.", "relationships",
             focus="densest", sequence="bass_then_melody", analyzer="relationships", recognition="movement",
             requires=["layers"], stop=(4, "Comprender cómo conviven"), related=["weaving", "voices"]),
        step("explanation", "Investiga el lenguaje: acordes, notas comunes, patrones y frases.", "harmony",
             focus="first_section", analyzer="harmony", requires=["chords"],
             stop=(5, "Investigar el lenguaje musical"), related=["motion", "motif"]),
        step("comparison", "¿Qué permanece y qué cambia entre secciones?", "story", focus="section_pair",
             sequence="section_ab", analyzer="development", recognition="entries", reveal=True,
             requires=["sections"], stop=(6, "Comprender el desarrollo"), related=["loop-to-song", "transitions"]),
        step("listening", "Escucha el momento de más tensión y lo que viene después: timbre, dinámica, silencio.",
             "energy", focus="tension_peak", sequence="before_after", analyzer="energy", completion="listened",
             stop=(7, "Comprender la expresividad"), related=["tension", "sonority", "transitions"]),
        step("transfer", "Elige una técnica de esta pieza y escribe cómo la usarías en algo tuyo (en SynthMate, si "
             "quieres).", "discover", completion="answered", stop=(8, "Experimentar y componer"),
             related=["compose"]),
    ]
    short = [
        step("listening", "Escucha un minuto sin mirar nada.", "overview", completion="listened", reveal=True,
             stop=(1, "Escucha libre")),
        step("question", "Mira el descubrimiento más claro de esta pieza y escúchalo.", "discover",
             focus="top_insight", analyzer="insights", stop=(2, "Un descubrimiento")),
        step("listening", "Escucha cada capa sola.", "anatomy", focus="densest", sequence="each_layer",
             completion="listened", requires=["isolation"], stop=(3, "Capas por separado")),
        step("comparison", "Compara dos secciones: ¿qué entra?", "story", focus="section_pair",
             sequence="section_ab", recognition="entries", reveal=True, requires=["sections"],
             stop=(4, "Antes y después")),
        step("transfer", "Una frase: ¿qué te llevas para tu música?", "discover", completion="answered",
             stop=(5, "Para tu música")),
    ]
    return {
        "recorrido": {
            "letter": "R", "title": "Recorrido completo", "kind": "tour", "minutes": 40,
            "objective": "Investigar la pieza en ocho paradas, de la primera escucha a componer con lo aprendido.",
            "concepts": ["escucha", "idea", "capas", "relaciones", "lenguaje", "desarrollo", "expresividad",
                         "transferencia"],
            "analyzers": ["insights", "anatomy", "relationships", "harmony", "development", "energy"],
            "criteria": "Has escuchado sin ayuda, formulado una hipótesis, comprobado con datos y escrito una "
                        "aplicación propia.",
            "steps": stops,
        },
        "estudio-breve": {
            "letter": "10′", "title": "Sesión de diez minutos", "kind": "short", "minutes": 10,
            "objective": "Una escucha libre, un descubrimiento, las capas por separado y una idea para tu música.",
            "concepts": ["escucha", "capas", "contraste"], "analyzers": ["insights", "development"],
            "criteria": "Has escuchado, comparado dos momentos y anotado una idea.",
            "steps": short,
        },
    }
