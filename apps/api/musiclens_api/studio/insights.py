"""Composition Insights: compositional decisions that the data of a song can actually show.

Each detector reads cached analyzer results, checks the conditions declared by its technique (`techniques.py`) and
emits an insight only when the evidence is there. When the evidence is partial it emits a *question* for the user to
investigate, and when the data cannot support the technique at all it reports why it was skipped. There is no
calibrated confidence and no quality score: facts carry their provenance and the uncertainty is written out.

The whole reading is registered as the `insights` analyzer, so it shares the cache and its invalidation by user
corrections. User feedback on an insight (confirm, reject, rename, note) is stored apart and merged when reading.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from musiclens_engine.features import FRAME_SECONDS
from sqlalchemy import select

from ..models import InsightFeedback, now
from ..services import analysis
from ..services.library import Song
from . import analyzers
from .techniques import TECHNIQUES

VERSION = "1"
MAX_PER_TECHNIQUE = 4
MELODIC_FAMILIES = {"melody", "counterpoint", "voice", "harmony", "pulse", "bass"}
FEEDBACK_STATUS = ("confirmed", "rejected", "unsure")


# --- Inputs shared by the detectors ---------------------------------------------------------


@dataclass
class Inputs:
    """Window-level series computed once per reading; analyzer results are fetched lazily from the cache."""

    song: Song
    duration: float
    windows: list[tuple[float, float]]
    has_bars: bool
    labels: dict[str, str]
    tracks: dict[str, dict]
    skipped: list[dict] = field(default_factory=list)
    _readings: dict = field(default_factory=dict)

    def reading(self, analyzer_id: str) -> dict | None:
        if analyzer_id not in self._readings:
            try:
                self._readings[analyzer_id] = analyzers.run_cached(self.song, analyzer_id, {})["data"]
            except analyzers.AnalyzerError:
                self._readings[analyzer_id] = None
        return self._readings[analyzer_id]

    def label(self, key: str) -> str:
        return self.labels.get(key, key)

    def chord_per_window(self) -> list[str | None]:
        chords = self.song.chords()
        result = []
        for start, end in self.windows:
            weights: Counter = Counter()
            for chord in chords:
                overlap = min(end, chord["end"]) - max(start, chord["start"])
                if overlap > 0 and chord["label"] not in ("N", ""):
                    weights[chord["label"]] += overlap
            result.append(weights.most_common(1)[0][0] if weights else None)
        return result

    def onsets_per_window(self) -> list[int]:
        onsets = np.asarray(self.song.onsets())
        return [int(((onsets >= a) & (onsets < b)).sum()) for a, b in self.windows]

    def centroid_per_window(self) -> list[float | None] | None:
        features = self.song.features()
        if features is None or "centroid" not in features:
            return None
        centroid = np.asarray(features["centroid"], dtype=float)
        level = np.asarray(features.get("rms_db", np.zeros_like(centroid)), dtype=float)
        values = []
        for a, b in self.windows:
            lo, hi = int(a / FRAME_SECONDS), max(int(b / FRAME_SECONDS), int(a / FRAME_SECONDS) + 1)
            frames = centroid[lo:hi]
            audible = frames[level[lo:hi] > -50] if len(level) >= hi else frames
            values.append(float(np.mean(audible)) if len(audible) else None)
        return values

    def density(self) -> list[int] | None:
        reading = self.reading("layers")
        return reading["density"] if reading and reading["layers"] else None


def build_inputs(song: Song) -> Inputs:
    tracks = {t["key"]: t for t in song.tracks()}
    return Inputs(
        song=song,
        duration=song.project.duration or 0,
        windows=analyzers.windows(song),
        has_bars=bool(song.beat_map()["meterRegions"]),
        labels={k: t["label"] for k, t in tracks.items()},
        tracks=tracks,
    )


# --- Helpers to write insights ----------------------------------------------------------------


def stable_id(technique: str, start: float, end: float, elements: list[str]) -> str:
    """The same phenomenon keeps its id after a re-analysis, so feedback and notes stay attached."""
    material = f"{technique}|{round(start)}|{round(end)}|{','.join(sorted(elements))}"
    return "ins-" + hashlib.sha1(material.encode()).hexdigest()[:12]


def fact(text: str, provenance: str, kind: str = "measurement", value=None, unit: str | None = None) -> dict:
    return {"text": text, "provenance": provenance, "kind": kind, "value": value, "unit": unit}


def listen_source(inputs: Inputs, keys: list[str]) -> str | None:
    """How to isolate `keys`: separated audio when every one has it, else the labelled MIDI reconstruction."""
    tracks = [inputs.tracks[k] for k in keys if k in inputs.tracks]
    if tracks and all(t["hasAudio"] and t["key"] != "original" for t in tracks):
        return "stems"
    if tracks and all(t["activeSource"] for t in tracks):
        return "midi"
    return None


def solo_step(inputs: Inputs, label: str, keys: list[str], start: float, end: float) -> dict | None:
    source = listen_source(inputs, keys)
    if source is None:
        return None
    return {"label": label, "region": {"start": start, "end": end}, "source": source, "solo": keys}


def mix_step(label: str, start: float, end: float, repeat: int = 1) -> dict:
    return {"label": label, "region": {"start": start, "end": end}, "source": "original", "repeat": repeat}


def make(inputs: Inputs, technique_id: str, start: float, end: float, *, title: str, summary: str,
         explanation: str, facts: list[dict], evidence: list[str], hypotheses: list[str], uncertainty: str,
         elements: dict | None = None, listen: list[dict | None] | None = None, pane: dict | None = None,
         experiment: dict | None = None, status: str = "insight", question: str | None = None,
         change: str | None = None, changed: str = "audio", priority: float = 0.5) -> dict:
    technique = TECHNIQUES[technique_id]
    elements = {"tracks": [], "voices": [], "motifs": [], "chords": [], "sections": [], **(elements or {})}
    start, end = max(0.0, float(start)), min(inputs.duration, float(end))
    flat = [*elements["tracks"], *elements["voices"], *elements["motifs"]]
    context = (max(0.0, start - 4), min(inputs.duration, end + 4))
    return {
        "id": stable_id(technique_id, start, end, flat),
        "techniqueId": technique_id,
        "techniqueVersion": technique.version,
        "concept": technique.concept,
        "perspectives": list(technique.perspectives),
        "dimension": technique.dimension,
        "status": status,
        "title": title,
        "summary": summary,
        "explanation": explanation,
        "question": question or technique.questions[0],
        "start": round(start, 3),
        "end": round(end, 3),
        "context": {"start": round(context[0], 3), "end": round(context[1], 3)},
        "change": change,
        "changed": changed,  # audio | configuration | interpretation
        "elements": elements,
        "facts": facts,
        "evidenceIds": evidence[:20],
        "hypotheses": hypotheses,
        "provenance": sorted({f["provenance"] for f in facts}),
        "method": technique.method,
        "version": VERSION,
        "uncertainty": uncertainty,
        "limits": list(technique.limits),
        "listen": [step for step in (listen or []) if step][:6],
        "visualization": pane or {"visualization": technique.visualizations[0]},
        "experiment": experiment if experiment is not None else _default_experiment(technique.experiment),
        "transfer": technique.transfer,
        "priority": round(priority, 3),
    }


def _default_experiment(spec: dict | None) -> dict | None:
    """A technique's generic experiment, only when it needs no target chosen from the song."""
    if not spec or "target" in spec:
        return None
    return {"type": spec["type"], "params": dict(spec.get("params", {}))}


def _runs(flags: list[bool], minimum: int) -> list[tuple[int, int]]:
    """Maximal [i, j) runs of True with at least `minimum` items."""
    runs, begin = [], None
    for index, flag in enumerate([*flags, False]):
        if flag and begin is None:
            begin = index
        elif not flag and begin is not None:
            if index - begin >= minimum:
                runs.append((begin, index))
            begin = None
    return runs


def _span(inputs: Inputs, i: int, j: int) -> tuple[float, float]:
    return inputs.windows[i][0], inputs.windows[j - 1][1]


def _steady(values: list[int], tolerance: float = 0.25, share: float = 0.85) -> bool:
    """Most windows (85 %) within ±25 % of the median: one partial window at an edge does not break a run."""
    if not values:
        return False
    median = float(np.median(values))
    if median < 2:
        return False
    inside = sum(1 for v in values if abs(v - median) <= tolerance * median + 1)
    return inside / len(values) >= share


def _trim_silent(onsets: list[int], i: int, j: int) -> tuple[int, int]:
    """Drop windows without attacks at both ends of a run (a silence is not part of the phenomenon)."""
    while i < j and onsets[i] == 0:
        i += 1
    while j > i and onsets[j - 1] == 0:
        j -= 1
    return i, j


def _stable_chord_runs(inputs: Inputs, chords: list[str | None], minimum: int = 4) -> list[tuple[int, int]]:
    """Runs where a window of `minimum` keeps at most two chord labels (and every window has a chord)."""
    runs, i = [], 0
    while i < len(chords):
        if chords[i] is None:
            i += 1
            continue
        j, seen = i, set()
        while j < len(chords) and chords[j] is not None and len(seen | {chords[j]}) <= 2:
            seen.add(chords[j])
            j += 1
        if j - i >= minimum:
            runs.append((i, j))
            i = j
        else:
            i += 1
    return runs


# --- Detectors ----------------------------------------------------------------------------------


def detect_timbral(inputs: Inputs) -> list[dict]:
    centroid = inputs.centroid_per_window()
    if centroid is None:
        inputs.skipped.append({"technique": "timbral-development", "reason": "No hay medidas espectrales."})
        return []
    chords, onsets, density = inputs.chord_per_window(), inputs.onsets_per_window(), inputs.density()
    found = []
    for i, j in _stable_chord_runs(inputs, chords):
        values = [c for c in centroid[i:j] if c]
        if len(values) < 4 or not _steady(onsets[i:j]):
            continue
        median = float(np.median(onsets[i:j]))
        quarter = max(1, len(values) // 4)
        first, last = float(np.mean(values[:quarter])), float(np.mean(values[-quarter:]))
        ratio = last / first if first else 1
        trend = float(np.corrcoef(np.arange(len(values)), values)[0, 1]) if np.std(values) else 0
        if abs(math.log(ratio)) < math.log(1.35) or abs(trend) < 0.6:
            continue
        # Narrow the range to where the change happens.
        lo = next(k for k in range(i, j) if centroid[k] and abs(centroid[k] / first - 1) > 0.1)
        hi = max(k for k in range(i, j) if centroid[k] and abs(centroid[k] / last - 1) > 0.1) + 1
        start, end = _span(inputs, max(i, lo - 1), min(j, hi + 1))
        layers_change = density is not None and len(set(density[i:j])) > 1
        rises = ratio > 1
        word = "más brillante" if rises else "más oscuro"
        facts = [
            fact(f"Los acordes se mantienen ({', '.join(sorted(set(chords[i:j])))}).", "audio-inferred", "detection"),
            fact(f"Los ataques se mantienen en torno a {median:.0f} por ventana.", "audio-measured", value=median),
            fact(f"El centroide espectral pasa de {first:.0f} Hz a {last:.0f} Hz.", "audio-measured",
                 value=[round(first), round(last)], unit="Hz"),
        ]
        hypotheses = [f"El sonido se vuelve {word} sin cambiar de notas: el desarrollo puede estar en el timbre.",
                      "Un filtro, un cambio de ataque o de armónicos podría producirlo; el audio no dice cuál."]
        status, question = "insight", None
        if layers_change:
            status = "question"
            question = "Entra o sale una capa en este tramo: ¿el cambio de brillo viene del sonido o de la capa?"
            hypotheses.append("El brillo podría venir de una capa que entra o sale, no de una transformación.")
        found.append(make(
            inputs, "timbral-development", start, end,
            title=f"El sonido se vuelve {word} con el mismo material",
            summary=f"Mismos acordes y ataques; el centroide espectral pasa de {first:.0f} a {last:.0f} Hz.",
            explanation=("Durante este tramo los acordes y la cantidad de ataques apenas cambian, pero el centroide "
                         "espectral, una medida relacionada con el brillo, se desplaza de forma sostenida. Es un "
                         "ejemplo de desarrollo que no necesita notas nuevas."),
            facts=facts, evidence=[c["id"] for c in inputs.song.chords() if c["end"] > start and c["start"] < end],
            hypotheses=hypotheses,
            uncertainty=("Se controlan acordes y ataques; " + ("las capas cambian en el tramo." if layers_change else
                         "sin capas separadas no se puede descartar que entre otra fuente." if density is None else
                         "el número de capas activas no cambia.")),
            listen=[mix_step("Principio del tramo", start, min(end, start + 6)),
                    mix_step("Final del tramo", max(start, end - 6), end), mix_step("Todo el tramo", start, end)],
            pane={"visualization": "sound-lab", "mode": "spectrogram"},
            status=status, question=question, change="gradual" if hi - lo >= 3 else "punctual",
            priority=min(1.0, abs(math.log(ratio))),
        ))
    return found[:MAX_PER_TECHNIQUE]


def detect_stable_harmony(inputs: Inputs) -> list[dict]:
    if not inputs.has_bars:
        inputs.skipped.append({"technique": "stable-harmony-motion", "reason": "Sin compases fiables."})
        return []
    chords, onsets, density = inputs.chord_per_window(), inputs.onsets_per_window(), inputs.density()
    reading = inputs.reading("layers")
    found = []
    for i, j in _stable_chord_runs(inputs, chords):
        i, j = _trim_silent(onsets, i, j)
        if j - i < 4:
            continue
        middle = (i + j) // 2
        before, after = float(np.mean(onsets[i:middle])), float(np.mean(onsets[middle:j]))
        layer_gain = (float(np.mean(density[middle:j])) - float(np.mean(density[i:middle]))) if density else 0.0
        attack_ratio = after / before if before else 0.0
        if not (attack_ratio >= 1.4 and after >= 4) and layer_gain < 1:
            continue
        start, end = _span(inputs, i, j)
        labels = sorted(set(chords[i:j]))
        facts = [fact(f"La armonía se queda en {' y '.join(labels)} durante {j - i} compases.", "audio-inferred",
                      "detection", value=labels)]
        hypotheses = []
        if attack_ratio >= 1.4:
            facts.append(fact(f"Los ataques pasan de {before:.0f} a {after:.0f} por compás.", "audio-measured",
                              value=[round(before), round(after)]))
            hypotheses.append("El avance puede venir del ritmo: hay más ataques con los mismos acordes.")
        if layer_gain >= 1:
            facts.append(fact(f"Las capas activas aumentan en {layer_gain:.0f} de media.", "symbolic-inferred",
                              value=round(layer_gain, 1)))
            hypotheses.append("El avance puede venir de la textura: entran capas sin cambiar la armonía.")
        mover = _most_accelerating(inputs, reading, i, middle, j)
        listen = [solo_step(inputs, f"{inputs.label(mover)} sola", [mover], start, end) if mover else None,
                  mix_step("Todo el tramo", start, end)]
        found.append(make(
            inputs, "stable-harmony-motion", start, end,
            title="Movimiento sin cambiar de acordes",
            summary=f"{' / '.join(labels)} se mantiene mientras crece la actividad.",
            explanation=("La armonía apenas se mueve, pero la música avanza: la segunda mitad del tramo tiene más "
                         "actividad que la primera. El desarrollo no exige acordes nuevos."),
            facts=facts,
            evidence=[c["id"] for c in inputs.song.chords() if c["end"] > start and c["start"] < end],
            hypotheses=hypotheses, elements={"tracks": [mover] if mover else []},
            uncertainty="Coinciden en el tiempo; para atribuir el avance a una sola causa, compara con un experimento.",
            listen=listen, pane={"visualization": "rhythm", "mode": "grid"},
            experiment={"type": "keep_harmony_change_pulse", "params": {"trackKeys": [mover]}} if mover else None,
            change="gradual", priority=min(1.0, 0.4 + 0.2 * max(attack_ratio - 1, 0) + 0.2 * layer_gain),
        ))
    return found[:MAX_PER_TECHNIQUE]


def _most_accelerating(inputs: Inputs, reading: dict | None, i: int, middle: int, j: int) -> str | None:
    """The layer whose attacks grow most between the two halves of a run."""
    if not reading or not reading["layers"]:
        return None
    best, gain = None, 0.0
    for layer in reading["layers"]:
        rate = layer["onsetsPerSecond"]
        delta = float(np.mean(rate[middle:j])) - float(np.mean(rate[i:middle]))
        if delta > gain and inputs.tracks.get(layer["key"], {}).get("activeSource"):
            best, gain = layer["key"], delta
    return best


def _motif_readings(inputs: Inputs) -> list[dict]:
    reading = inputs.reading("motif-transformations")
    return reading["motifs"] if reading else []


def _times(count: int) -> str:
    return "1 vez" if count == 1 else f"{count} veces"


def _kinds(occurrence: dict) -> set[str]:
    return {t["id"] for t in occurrence.get("transformations", [])}


def detect_motif_variation(inputs: Inputs) -> list[dict]:
    found = []
    for motif in _motif_readings(inputs):
        occurrences = motif["occurrences"]
        literal = [o for o in occurrences if _kinds(o) == {"literal"}]
        varied = [o for o in occurrences if _kinds(o) - {"literal"}]
        if len(occurrences) < 3 or not literal or not varied:
            continue
        key = motif["trackKey"]
        kinds = Counter(t["label"] for o in varied for t in o["transformations"] if t["id"] != "literal")
        start, end = occurrences[0]["start"], occurrences[-1]["end"]
        facts = [fact(f"{len(occurrences)} apariciones en {inputs.label(key)}: {len(literal)} literales y "
                      f"{len(varied)} transformadas.", "symbolic-inferred", "detection", value=len(occurrences)),
                 fact("Transformaciones medidas: " + ", ".join(f"{k} ({n})" for k, n in kinds.most_common()) + ".",
                      "symbolic-inferred", "detection")]
        first_varied = varied[0]
        listen = [mix_step("Aparición original", literal[0]["start"], literal[0]["end"] + 0.3),
                  mix_step("Variante", first_varied["start"], first_varied["end"] + 0.3)]
        found.append(make(
            inputs, "motif-variation", start, end,
            title=f"Un motivo que vuelve cambiado en {inputs.label(key)}",
            summary=f"{_times(len(literal))} igual y {_times(len(varied))} transformado: "
                    f"{kinds.most_common(1)[0][0].lower()}.",
            explanation=("La misma idea aparece varias veces. Algunas apariciones son idénticas y otras cambian "
                         "altura, ritmo o registro: la identidad se conserva mientras el material evoluciona."),
            facts=facts, evidence=[motif["id"]], elements={"tracks": [key], "motifs": [motif["id"]]},
            hypotheses=["La repetición literal fija la idea; las variantes la desarrollan.",
                        "Algunas variantes podrían ser errores de transcripción: compruébalo escuchando."],
            uncertainty="Los motivos se buscan en la línea más aguda de la transcripción de cada pista.",
            listen=listen, pane={"visualization": "motif-dna", "mode": "map", "params": {"motifId": motif["id"]}},
            change="punctual", priority=min(1.0, 0.3 + 0.1 * len(occurrences)),
        ))
    found.sort(key=lambda item: -item["priority"])
    return found[:2]


def _chords_under(inputs: Inputs, start: float, end: float) -> tuple[str, ...]:
    """Chords sounding under a span, in order, each covering at least 20 % of it (repeats merged)."""
    length = max(end - start, 1e-6)
    sequence: list[str] = []
    for chord in inputs.song.chords():
        overlap = min(end, chord["end"]) - max(start, chord["start"])
        if overlap >= 0.2 * length and chord["label"] not in ("N", "") and (not sequence or sequence[-1] != chord["label"]):
            sequence.append(chord["label"])
    return tuple(sequence)


def detect_recontextualization(inputs: Inputs) -> list[dict]:
    """The same literal figure over a different chord sequence. A line that always travels the same
    progression (a bass that follows the roots) is not recontextualised: its harmony never changes."""
    found = []
    for motif in _motif_readings(inputs):
        literal = [o for o in motif["occurrences"] if _kinds(o) == {"literal"}]
        by_sequence: dict[tuple[str, ...], dict] = {}
        for occurrence in literal:
            sequence = _chords_under(inputs, occurrence["start"], occurrence["end"])
            if sequence and sequence not in by_sequence:
                by_sequence[sequence] = occurrence
        if len(by_sequence) < 2:
            continue
        key = motif["trackKey"]
        pairs = [("–".join(seq), occ) for seq, occ in list(by_sequence.items())[:3]]
        start = min(o["start"] for _, o in pairs)
        end = max(o["end"] for _, o in pairs)
        facts = [fact(f"La misma figura literal suena sobre {', '.join(c for c, _ in pairs)}.", "symbolic-inferred",
                      "detection", value=[c for c, _ in pairs])]
        found.append(make(
            inputs, "pattern-recontextualization", start, end,
            title=f"La misma figura sobre otra armonía ({inputs.label(key)})",
            summary=f"Notas idénticas sobre {' y '.join(c for c, _ in pairs[:2])}.",
            explanation=("Una figura que no cambia de notas cambia de color cuando la armonía de debajo es otra: las "
                         "mismas alturas pasan a ser fundamentales, terceras o tensiones según el acorde."),
            facts=facts, evidence=[motif["id"]], elements={"tracks": [key], "motifs": [motif["id"]]},
            hypotheses=["El patrón actúa como hilo; la armonía cambia su significado.",
                        "Si la figura es muy corta, el cambio de color puede pasar desapercibido."],
            uncertainty="Los acordes son candidatos estimados; la figura se compara en la línea más aguda.",
            listen=[mix_step(f"Sobre {chord}", o["start"], o["end"] + 0.3) for chord, o in pairs],
            pane={"visualization": "motif-dna", "mode": "stack", "params": {"motifId": motif["id"]}},
            change="punctual", priority=0.6,
        ))
    return found[:2]


def _activity(reading: dict, key: str) -> list[float]:
    layer = next((item for item in reading["layers"] if item["key"] == key), None)
    return layer["activity"] if layer else []


def detect_prominence_alternation(inputs: Inputs) -> list[dict]:
    reading = inputs.reading("layers")
    if not reading or not reading["layers"]:
        inputs.skipped.append({"technique": "prominence-alternation", "reason": "No hay capas separadas."})
        return []
    found = []
    for pair in reading["pairs"]:
        a, b = pair["tracks"]
        if pair["alternation"] < 0.6 or pair["complementarity"] < 0.3:
            continue
        if any(inputs.tracks[k]["isDrum"] or inputs.tracks[k]["family"] not in MELODIC_FAMILIES for k in (a, b)):
            continue
        act_a, act_b = _activity(reading, a), _activity(reading, b)
        who = ["a" if x >= 0.3 > y else "b" if y >= 0.3 > x else None for x, y in zip(act_a, act_b, strict=False)]
        turns = [(index, side) for index, side in enumerate(who) if side]
        switches = sum(1 for (_, s1), (_, s2) in zip(turns, turns[1:], strict=False) if s1 != s2)
        if switches < 4:
            continue
        first, last = turns[0][0], turns[-1][0]
        start, end = inputs.windows[first][0], inputs.windows[last][1]
        name_a, name_b = inputs.label(a), inputs.label(b)
        example = (inputs.windows[turns[0][0]][0], inputs.windows[min(turns[0][0] + 1, len(inputs.windows) - 1)][1])
        found.append(make(
            inputs, "prominence-alternation", start, end,
            title=f"{name_a} y {name_b} se turnan",
            summary=f"Cambian {switches} veces de turno: cuando una calla, suena la otra.",
            explanation=("Dos capas melódicas casi nunca coinciden: se reparten el tiempo como en un diálogo. Así se "
                         "mantiene la actividad sin acumular capas a la vez."),
            facts=[fact(f"Alternancia del par: {pair['alternation']:.2f}; solapamiento: {pair['overlap']:.2f}.",
                        "symbolic-inferred", value=pair["alternation"]),
                   fact(f"{switches} cambios de turno entre ventanas.", "symbolic-inferred", value=switches)],
            evidence=[], elements={"tracks": [a, b]},
            hypotheses=["Funciona como pregunta y respuesta.",
                        "El protagonismo percibido puede depender también del volumen y del timbre."],
            uncertainty="Se mide quién está activo, no quién se percibe como protagonista.",
            listen=[solo_step(inputs, name_a, [a], *example), solo_step(inputs, name_b, [b], *example),
                    solo_step(inputs, "Las dos", [a, b], start, min(end, start + 16)),
                    mix_step("Mezcla", start, min(end, start + 16))],
            pane={"visualization": "relationships", "params": {"trackKeys": [a, b]}},
            experiment={"type": "remove_layer", "params": {"trackKeys": [a]}},
            change="punctual", priority=min(1.0, 0.4 + 0.05 * switches),
        ))
    found.sort(key=lambda item: -item["priority"])
    return found[:2]


def _together(reading: dict | None, a: str, b: str) -> list[int]:
    if not reading:
        return []
    act_a, act_b = _activity(reading, a), _activity(reading, b)
    return [i for i, (x, y) in enumerate(zip(act_a, act_b, strict=False)) if x >= 0.3 and y >= 0.3]


def detect_register_contrast(inputs: Inputs) -> list[dict]:
    register, layers = inputs.reading("register"), inputs.reading("layers")
    if not register or not register["pitch"]["separation"]:
        inputs.skipped.append({"technique": "register-contrast", "reason": "No hay notas de varias pistas."})
        return []
    found = []
    for item in sorted(register["pitch"]["separation"], key=lambda s: -abs(s["semitones"])):
        low, high, distance = item["lower"], item["upper"], abs(item["semitones"])
        shared = _together(layers, low, high)
        if distance < 12 or len(shared) < 4:
            continue
        start, end = inputs.windows[shared[0]][0], inputs.windows[shared[-1]][1]
        found.append(make(
            inputs, "register-contrast", start, end,
            title=f"{inputs.label(low)} y {inputs.label(high)} en registros separados",
            summary=f"{distance:.0f} semitonos entre sus medianas mientras suenan juntas.",
            explanation=("Las dos capas suenan a la vez pero en zonas distintas del registro: cada una deja libre el "
                         "espacio de la otra, lo que ayuda a distinguirlas."),
            facts=[fact(f"Distancia entre medianas: {distance:.0f} semitonos.", "symbolic-inferred", value=distance,
                        unit="semitonos"),
                   fact(f"Suenan juntas en {len(shared)} ventanas.", "symbolic-inferred", value=len(shared))],
            evidence=[], elements={"tracks": [low, high]},
            hypotheses=["La separación de registro favorece la claridad.",
                        "El espectro real de cada sonido puede solaparse aunque las notas estén lejos."],
            uncertainty="El registro sale de las notas; el contenido espectral de cada sonido es otra lectura.",
            listen=[solo_step(inputs, inputs.label(low), [low], start, min(end, start + 10)),
                    solo_step(inputs, inputs.label(high), [high], start, min(end, start + 10)),
                    solo_step(inputs, "Las dos", [low, high], start, min(end, start + 10))],
            pane={"visualization": "frequency-habitat", "mode": "pitch"},
            experiment={"type": "shift_register", "params": {"trackKeys": [low], "semitones": 12}},
            priority=min(1.0, distance / 36),
        ))
        if len(found) >= 2:
            break
    return found


def detect_possible_masking(inputs: Inputs) -> list[dict]:
    register, layers = inputs.reading("register"), inputs.reading("layers")
    if not register:
        return []
    found = []
    spectral = {tuple(sorted(m.get("tracks", []))): m for m in register["spectral"].get("masking", [])}
    for item in register["pitch"]["overlaps"]:
        a, b = item["tracks"]
        shared = _together(layers, a, b)
        if item["share"] < 0.6 or len(shared) < 4:
            continue
        start, end = inputs.windows[shared[0]][0], inputs.windows[shared[-1]][1]
        facts = [fact(f"Comparten el {item['share'] * 100:.0f} % de su rango de alturas.", "symbolic-inferred",
                      value=item["share"]),
                 fact(f"Suenan juntas en {len(shared)} ventanas.", "symbolic-inferred", value=len(shared))]
        candidate = spectral.get(tuple(sorted((a, b))))
        if candidate:
            facts.append(fact("También son fuertes en las mismas bandas de frecuencia.", "audio-measured",
                              "detection"))
        found.append(make(
            inputs, "possible-masking", start, end,
            title=f"{inputs.label(a)} y {inputs.label(b)} comparten espacio",
            summary="Mismo registro y al mismo tiempo: pueden reforzarse o estorbarse.",
            explanation=("Dos capas ocupan la misma franja de registro a la vez. Puede ser un doblaje buscado que "
                         "refuerza una idea o una competencia que resta claridad: solo tu oído lo decide."),
            facts=facts, evidence=[], elements={"tracks": [a, b]},
            hypotheses=["Es un refuerzo intencionado (doblaje).", "Una capa resta definición a la otra."],
            uncertainty="Solapar registro o espectro no demuestra enmascaramiento.",
            listen=[solo_step(inputs, "Las dos", [a, b], start, min(end, start + 10)),
                    solo_step(inputs, inputs.label(a), [a], start, min(end, start + 10)),
                    solo_step(inputs, inputs.label(b), [b], start, min(end, start + 10))],
            pane={"visualization": "relationships", "params": {"trackKeys": [a, b]}},
            experiment={"type": "shift_register", "params": {"trackKeys": [a], "semitones": 12}},
            priority=0.35 + 0.3 * item["share"],
        ))
    return found[:2]


def detect_rhythmic_complementarity(inputs: Inputs) -> list[dict]:
    voices = inputs.reading("voices")
    if not voices or not voices["relationships"]:
        inputs.skipped.append({"technique": "rhythmic-complementarity", "reason": "No hay pares de voces."})
        return []
    by_id = {v["id"]: v for v in voices["voices"]}
    found = []
    for relation in sorted(voices["relationships"], key=lambda r: -r["rhythmicIndependence"]):
        a, b = relation["voices"]
        if relation["samples"] < 24 or relation["onsetCoincidence"] > 0.35 or relation["rhythmicIndependence"] < 0.6:
            continue
        va, vb = by_id.get(a), by_id.get(b)
        if not va or not vb or va["trackKey"] == vb["trackKey"]:
            continue
        if any({va["trackKey"], vb["trackKey"]} & set(item["elements"]["tracks"]) for item in found):
            continue  # one example per layer keeps the insights varied
        start = max(va["notes"][0]["start"], vb["notes"][0]["start"]) if va["notes"] and vb["notes"] else 0
        end = min(va["notes"][-1]["end"], vb["notes"][-1]["end"]) if va["notes"] and vb["notes"] else 0
        if end - start < 4:
            continue
        found.append(make(
            inputs, "rhythmic-complementarity", start, end,
            title=f"{va['trackLabel']} y {vb['trackLabel']} se reparten los ataques",
            summary=f"Solo coinciden en el {relation['onsetCoincidence'] * 100:.0f} % de los ataques.",
            explanation=("Las dos voces suenan en el mismo tramo pero atacan en momentos distintos: sus ritmos "
                         "encajan en lugar de duplicarse, y juntos llenan más la rejilla."),
            facts=[fact(f"Coincidencia de ataques: {relation['onsetCoincidence']:.2f}.", "symbolic-inferred",
                        value=relation["onsetCoincidence"]),
                   fact(f"Independencia rítmica: {relation['rhythmicIndependence']:.2f} sobre "
                        f"{relation['samples']} ataques.", "symbolic-inferred",
                        value=relation["rhythmicIndependence"])],
            evidence=[], elements={"tracks": [va["trackKey"], vb["trackKey"]], "voices": [a, b]},
            hypotheses=["Los ritmos se complementan.", "La independencia puede deberse a tempos de capa distintos."],
            uncertainty="Las voces se separan por continuidad de altura sobre la transcripción.",
            listen=[solo_step(inputs, "Las dos voces", [va["trackKey"], vb["trackKey"]], start, min(end, start + 10)),
                    mix_step("Mezcla", start, min(end, start + 10))],
            pane={"visualization": "voice-flow", "params": {"voices": [a, b]}},
            experiment={"type": "isolate_voices", "params": {"voices": [a, b]}},
            priority=min(1.0, relation["rhythmicIndependence"]),
        ))
        if len(found) >= 2:
            break
    return found


def detect_repetition_expectation(inputs: Inputs) -> list[dict]:
    sections = inputs.song.sections()
    found = []
    for index, section in enumerate(sections):
        earlier = [s for s in section.get("similar_to", []) if s["index"] < index and s["similarity"] >= 0.85]
        if not earlier:
            continue
        original = sections[earlier[0]["index"]]
        comparison = analysis.compare_ranges(inputs.song, (original["start"], original["end"]),
                                             (section["start"], section["end"]))
        changes = [*comparison["added"], *comparison["removed"], *comparison["modified"]]
        if not changes:
            continue
        names = ", ".join(item["label"] for item in changes[:4])
        found.append(make(
            inputs, "repetition-expectation", section["start"], section["end"],
            title=f"Vuelve {original['label']}, con cambios",
            summary=f"Parecida al {earlier[0]['similarity'] * 100:.0f} % a la primera; cambia: {names}.",
            explanation=("Una sección vuelve y el oído la reconoce. Después de haberla escuchado, los pequeños "
                         "cambios se perciben más: la repetición crea la expectativa que la variación aprovecha."),
            facts=[fact(f"Similitud con {original['label']} ({original['start']:.0f} s): "
                        f"{earlier[0]['similarity']:.2f}.", "audio-inferred", "detection",
                        value=earlier[0]["similarity"]),
                   fact(f"{len(changes)} cambios medidos entre las dos apariciones.", "symbolic-inferred",
                        value=len(changes))],
            evidence=[original["id"], section["id"]], elements={"sections": [original["id"], section["id"]]},
            hypotheses=["La vuelta da unidad a la forma.", "Los cambios evitan una repetición literal."],
            uncertainty="La expectativa es una interpretación; los cambios son medidas.",
            listen=[mix_step(f"{original['label']} (primera vez)", original["start"],
                             min(original["end"], original["start"] + 12)),
                    mix_step(f"{section['label']} (vuelta)", section["start"], min(section["end"],
                             section["start"] + 12))],
            pane={"visualization": "evolution", "mode": "summary",
                  "params": {"regions": [{"start": original["start"], "end": original["end"]},
                                         {"start": section["start"], "end": section["end"]}]}},
            change="punctual", priority=0.55,
        ))
    return found[:2]


def detect_density_change(inputs: Inputs) -> list[dict]:
    density, onsets = inputs.density(), inputs.onsets_per_window()
    if density is None:
        inputs.skipped.append({"technique": "density-change", "reason": "No hay capas separadas."})
        return []
    candidates = []
    for index in range(2, len(density) - 1):
        before, after = density[index - 2:index], density[index:index + 2]
        if 0 in before or 0 in after:
            continue
        layer_delta = float(np.mean(after)) - float(np.mean(before))
        rate_before = float(np.mean(onsets[index - 2:index])) or 1.0
        rate_ratio = float(np.mean(onsets[index:index + 2])) / rate_before
        score = abs(layer_delta) + abs(math.log(max(rate_ratio, 1e-3)))
        if abs(layer_delta) >= 1 and (abs(layer_delta) >= 2 or rate_ratio >= 1.5 or rate_ratio <= 0.67):
            candidates.append((score, index, layer_delta, rate_ratio))
    found, taken = [], []
    reading = inputs.reading("layers")
    for score, index, layer_delta, rate_ratio in sorted(candidates, reverse=True):
        if any(abs(index - other) < 3 for other in taken):
            continue
        taken.append(index)
        time = inputs.windows[index][0]
        fuller = layer_delta > 0
        changed = _layers_changing(reading, index)
        start, end = inputs.windows[index - 2][0], inputs.windows[min(index + 1, len(density) - 1)][1]
        found.append(make(
            inputs, "density-change", start, end,
            title="La textura se llena" if fuller else "La textura se vacía",
            summary=f"De {np.mean(density[index - 2:index]):.0f} a {np.mean(density[index:index + 2]):.0f} capas "
                    f"hacia {time:.0f} s" + (f" ({', '.join(changed)})" if changed else "") + ".",
            explanation=("Cambia cuántas capas suenan a la vez. Llenar o vaciar la textura es una de las formas más "
                         "claras de marcar un nuevo momento sin cambiar de material."),
            facts=[fact(f"Capas activas: {np.mean(density[index - 2:index]):.0f} → "
                        f"{np.mean(density[index:index + 2]):.0f}.", "symbolic-inferred", value=layer_delta),
                   fact(f"Ataques: ×{rate_ratio:.1f}.", "audio-measured", value=round(rate_ratio, 2))],
            evidence=[e["id"] for e in inputs.song.events() if abs(e["time"] - time) < 3 and e["type"] in
                      ("entry", "exit")],
            elements={"tracks": _changing_keys(reading, index)},
            hypotheses=["Marca un nuevo momento de la forma.", "Prepara o descarga la energía."],
            uncertainty="Una capa activa no siempre se oye como protagonista.",
            listen=[mix_step("Antes", start, time), mix_step("Después", time, end), mix_step("Seguido", start, end)],
            pane={"visualization": "x-ray", "params": {"lanes": ["sections", "density", "activity", "events"]}},
            change="punctual", priority=min(1.0, 0.3 + 0.2 * score),
        ))
        if len(found) >= MAX_PER_TECHNIQUE:
            break
    return sorted(found, key=lambda item: item["start"])


def _changing_keys(reading: dict | None, index: int) -> list[str]:
    if not reading:
        return []
    keys = []
    for layer in reading["layers"]:
        act = layer["activity"]
        if index >= 2 and index + 1 < len(act) and (act[index - 1] >= 0.3) != (act[index] >= 0.3):
            keys.append(layer["key"])
    return keys


def _layers_changing(reading: dict | None, index: int) -> list[str]:
    if not reading:
        return []
    labels = {layer["key"]: layer["label"] for layer in reading["layers"]}
    return [labels[k] for k in _changing_keys(reading, index)]


def detect_silence(inputs: Inputs) -> list[dict]:
    space = inputs.reading("negative-space")
    if not space:
        return []
    found = []
    for silence in space["silences"]:
        length = silence["end"] - silence["start"]
        if length < 0.4 or silence["start"] < 1.0 or silence["end"] > inputs.duration - 1.0:
            continue
        start, end = silence["start"], silence["end"]
        found.append(make(
            inputs, "silence-contrast", start, end,
            title=f"Un silencio de {length:.1f} s",
            summary=f"La música calla en {start:.1f} s antes de continuar.",
            explanation=("Un silencio en mitad de la pieza separa lo que viene antes de lo que viene después y hace "
                         "más audible la vuelta del sonido."),
            facts=[fact(f"Nivel de la mezcla por debajo de -55 dB durante {length:.1f} s.", "audio-measured",
                        value=round(length, 2), unit="s")],
            evidence=[], hypotheses=["Respira antes de un cambio.", "Crea expectativa por lo que vuelve."],
            uncertainty="Un silencio con reverberación no se mide como silencio.",
            listen=[mix_step("Antes, silencio y vuelta", max(0, start - 6), min(inputs.duration, end + 6))],
            pane={"visualization": "negative-space", "mode": "silence"},
            change="punctual", priority=min(1.0, 0.4 + 0.2 * length),
        ))
    return found[:MAX_PER_TECHNIQUE]


def detect_transitions(inputs: Inputs) -> list[dict]:
    reading = inputs.reading("transitions")
    if not reading:
        return []
    found = []
    for item in reading["transitions"]:
        devices = int(bool(item["entering"] or item["exiting"])) + int(bool(item["chordChange"]))
        devices += int(bool(item["silence"])) + int(bool(item["anticipations"]))
        if devices < 2:
            continue
        time = item["time"]
        start, end = item["before"][0], item["after"][1]
        keys = [*item["entering"], *item["exiting"]]
        found.append(make(
            inputs, "entries-transitions", start, end,
            title=item["label"] or f"Cambio en {time:.0f} s",
            summary="; ".join(item["devices"][:3]) + ".",
            explanation=("En este cambio intervienen varios recursos a la vez. Mirar qué entra, qué sale y qué "
                         "cambia justo antes ayuda a entender cómo se prepara una nueva idea."),
            facts=[fact(device, "symbolic-inferred" if "Entra" in device or "Sale" in device else "audio-measured",
                        "detection") for device in item["devices"][:6]],
            evidence=[e["id"] for e in inputs.song.events() if abs(e["time"] - time) < 4],
            elements={"tracks": keys[:6]},
            hypotheses=["Varios cambios juntos marcan un límite claro.",
                        "Si algo cambia antes del límite, anticipa la nueva sección."],
            uncertainty="Se observan 4 s antes y después del cambio.",
            listen=[mix_step("Antes", start, time), mix_step("Después", time, end),
                    mix_step("Transición completa", start, end, repeat=2)],
            pane={"visualization": "transition", "params": {"time": time}},
            change="punctual", priority=min(1.0, 0.3 + 0.15 * devices),
        ))
    found.sort(key=lambda item: -item["priority"])
    return sorted(found[:3], key=lambda item: item["start"])


def _section_material(inputs: Inputs, start: float, end: float) -> tuple[float, float]:
    pitches, count = [], 0
    for track in analyzers.track_inputs(inputs.song, start, end):
        if track["isDrum"]:
            continue
        inside = [n for n in track["notes"] if start <= n["start"] < end]
        pitches += [n["pitch"] for n in inside]
        count += len(inside)
    span = float(max(pitches) - min(pitches)) if pitches else 0.0
    return span, count / max(end - start, 1e-6)


def detect_material_expansion(inputs: Inputs) -> list[dict]:
    sections = inputs.song.sections()
    found = []
    for a, b in zip(sections, sections[1:], strict=False):
        span_a, rate_a = _section_material(inputs, a["start"], a["end"])
        span_b, rate_b = _section_material(inputs, b["start"], b["end"])
        if not rate_a or not rate_b:
            continue
        delta, ratio = span_b - span_a, rate_b / rate_a
        same_way = (delta >= 7 and ratio >= 1.25) or (delta <= -7 and ratio <= 0.8)
        if not same_way:
            continue
        grows = delta > 0
        found.append(make(
            inputs, "material-expansion", a["start"], b["end"],
            title=f"{'Se expande' if grows else 'Se concentra'} el material de {a['label']} a {b['label']}",
            summary=f"Registro {span_a:.0f} → {span_b:.0f} semitonos; notas/s {rate_a:.1f} → {rate_b:.1f}.",
            explanation=("De una sección a la siguiente el material ocupa más (o menos) registro y tiene más (o "
                         "menos) notas: la pieza se abre o se concentra."),
            facts=[fact(f"Amplitud de registro: {span_a:.0f} → {span_b:.0f} semitonos.", "symbolic-inferred",
                        value=[span_a, span_b], unit="semitonos"),
                   fact(f"Notas por segundo: {rate_a:.1f} → {rate_b:.1f}.", "symbolic-inferred",
                        value=[round(rate_a, 2), round(rate_b, 2)])],
            evidence=[a["id"], b["id"]], elements={"sections": [a["id"], b["id"]]},
            hypotheses=["Construye un crecimiento formal.", "Contrasta dos estados de la misma idea."],
            uncertainty="Medido sobre la transcripción de todas las pistas con altura.",
            listen=[mix_step(f"Final de {a['label']}", max(a["start"], a["end"] - 8), a["end"]),
                    mix_step(f"Inicio de {b['label']}", b["start"], min(b["end"], b["start"] + 8))],
            pane={"visualization": "evolution", "mode": "dimensions",
                  "params": {"regions": [{"start": a["start"], "end": a["end"]},
                                         {"start": b["start"], "end": b["end"]}]}},
            change="punctual", priority=0.45,
        ))
    return found[:2]


def detect_scene_continuity(inputs: Inputs) -> list[dict]:
    if inputs.song.project.source_type != "synthmate":
        return []
    reading = inputs.reading("scene-architecture")
    if not reading or len(reading["scenes"]) < 2:
        inputs.skipped.append({"technique": "scene-continuity", "reason": "Hacen falta al menos dos escenas."})
        return []
    scenes = reading["scenes"]
    runs: Counter = Counter()
    for first, second in zip(scenes, scenes[1:], strict=False):
        shared = set(first["activeLayers"]["value"]) & set(second["activeLayers"]["value"])
        if shared and (second["entering"] or second["leaving"]):
            runs.update(shared)
    if not runs:
        return []
    layer, count = runs.most_common(1)[0]
    key = f"sm:{layer}"
    names = [s["name"] for s in scenes if layer in s["activeLayers"]["value"]]
    return [make(
        inputs, "scene-continuity", 0, inputs.duration,
        title=f"{inputs.label(key)} une las escenas",
        summary=f"Atraviesa {len(names)} escenas mientras otras capas entran y salen.",
        explanation=("Una capa que permanece entre escenas hace de hilo conductor: lo que cambia alrededor se "
                     "percibe como desarrollo y no como otra pieza."),
        facts=[fact(f"Activa en las escenas: {', '.join(names[:6])}.", "native-configured", "detection",
                    value=names)],
        evidence=[], elements={"tracks": [key]},
        hypotheses=["La capa da continuidad a la forma.", "Si no se toca en directo, lo configurado no sonó."],
        uncertainty="Es lo configurado en SynthMate; lo que sonó depende de las escenas que se tocaron.",
        pane={"visualization": "scene-architecture", "mode": "sequence"},
        changed="configuration", priority=0.5 + 0.05 * count,
    )]


DETECTORS = (
    detect_timbral, detect_stable_harmony, detect_motif_variation, detect_recontextualization,
    detect_prominence_alternation, detect_register_contrast, detect_rhythmic_complementarity,
    detect_possible_masking, detect_repetition_expectation, detect_density_change, detect_silence,
    detect_transitions, detect_material_expansion, detect_scene_continuity,
)


def run_insights(song: Song, params: dict) -> dict:
    """The analyzer: every detector over the active analysis. Feedback is merged later, when reading."""
    analyzers.require_analysis(song)
    inputs = build_inputs(song)
    found = []
    for detector in DETECTORS:
        found.extend(detector(inputs))
    found.sort(key=lambda item: (item["start"], -item["priority"]))
    emitted = {item["techniqueId"] for item in found}
    silent = [t for t in TECHNIQUES if t not in emitted and t not in {s["technique"] for s in inputs.skipped}]
    return {
        "insights": found,
        "skipped": inputs.skipped,
        "notFound": silent,
        "windows": "bars" if inputs.has_bars else "2s",
        "limitations": [
            "Un insight solo se emite si se cumplen las condiciones de su técnica; si no hay ejemplos, no se inventan.",
            "No hay probabilidad calibrada ni puntuación de calidad: cada hecho dice de dónde sale.",
        ],
    }


# --- Feedback overlay ---------------------------------------------------------------------------


def feedback_map(song: Song) -> dict[str, dict]:
    rows = song.session.scalars(select(InsightFeedback).where(InsightFeedback.project_id == song.project.id))
    return {row.insight_id: {"status": row.status, "title": row.title, "note": row.note, "updatedAt": row.updated_at}
            for row in rows}


def read(song: Song, technique: str | None = None, start: float | None = None, end: float | None = None,
         include_rejected: bool = False) -> dict:
    """Insights of the active analysis with the user's feedback applied."""
    envelope = analyzers.run_cached(song, "insights", {})
    feedback = feedback_map(song)
    items = []
    for item in envelope["data"]["insights"]:
        if technique and item["techniqueId"] != technique:
            continue
        outside_start = start is not None and item["end"] <= start
        outside_end = end is not None and item["start"] >= end
        if outside_start or outside_end:
            continue
        merged = {**item, "feedback": feedback.get(item["id"])}
        if merged["feedback"] and merged["feedback"].get("title"):
            merged["title"] = merged["feedback"]["title"]
        if not include_rejected and merged["feedback"] and merged["feedback"]["status"] == "rejected":
            continue
        items.append(merged)
    data = envelope["data"]
    return {"runId": envelope["runId"], "version": VERSION, "cached": envelope.get("cached", False),
            "insights": items, "skipped": data["skipped"], "notFound": data["notFound"],
            "limitations": envelope["limitations"]}


def save_feedback(song: Song, insight_id: str, status: str | None, title: str | None, note: str | None) -> dict:
    known = {item["id"] for item in analyzers.run_cached(song, "insights", {})["data"]["insights"]}
    if insight_id not in known:
        raise analyzers.AnalyzerError("Ese insight no existe en el análisis activo.")
    if status is not None and status not in FEEDBACK_STATUS:
        raise analyzers.AnalyzerError(f"Estado no válido. Usa: {', '.join(FEEDBACK_STATUS)}.")
    row = song.session.get(InsightFeedback, (song.project.id, insight_id))
    if row is None:
        row = InsightFeedback(project_id=song.project.id, insight_id=insight_id)
        song.session.add(row)
    if status is not None:
        row.status = status
    if title is not None:
        row.title = title[:200] or None
    if note is not None:
        row.note = note[:2000] or None
    row.updated_at = now()
    song.session.flush()
    return {"status": row.status, "title": row.title, "note": row.note, "updatedAt": row.updated_at}


def find_one(song: Song, insight_id: str) -> dict:
    for item in read(song, include_rejected=True)["insights"]:
        if item["id"] == insight_id:
            return item
    raise analyzers.AnalyzerError("Ese insight no existe en el análisis activo.")


def to_finding_data(item: dict, application: str | None = None, reflection: str | None = None) -> dict:
    """A notebook entry that can reopen the insight: region, tracks, technique, evidence, view and listening."""
    body = item["explanation"] + (f"\n\nMi reflexión: {reflection}" if reflection else "")
    return {
        "kind": "interpretation" if item["status"] == "question" else "inference",
        "dimension": item["dimension"],
        "title": item["title"],
        "body": body,
        "concept": item["concept"],
        "application": application or item["transfer"],
        "start": item["start"],
        "end": item["end"],
        "elements": item["elements"]["tracks"],
        "evidence": {"insightId": item["id"], "techniqueId": item["techniqueId"], "facts": item["facts"],
                     "evidenceIds": item["evidenceIds"], "listen": item["listen"], "question": item["question"],
                     "hypotheses": item["hypotheses"]},
        "limitations": [item["uncertainty"], *item["limits"]][:20],
        "visualization": item["visualization"]["visualization"],
    }
