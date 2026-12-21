"""Learning paths that run without generative AI.

Each path declares its objective, questions, required analyzers, concepts and completion criteria, and a sequence
of steps following the method: question, observation, listening, dismantling, explanation, visualization,
comparison, experiment, reconstruction and transfer. A step names *strategies* (which region, which listening
sequence); `build_step` resolves them against the real data of the song into an AnalysisPresentation.
Explanations come only from analyzer findings and measurements, with their evidence ids.
"""

from __future__ import annotations

from ..services.library import Song
from . import analyzers, tour
from .presentation import AnalysisPresentation

PHASES = {
    "question": "Pregunta musical",
    "observation": "Observación",
    "listening": "Escucha",
    "dismantle": "Desmontaje",
    "explanation": "Explicación",
    "visualization": "Representación visual",
    "comparison": "Comparación",
    "experiment": "Experimentación",
    "reconstruction": "Reconstrucción",
    "transfer": "Transferencia a tu composición",
}


def step(phase: str, prompt: str, workspace: str, *, focus: str = "song", sequence: str | None = None,
         experiment: dict | None = None, analyzer: str | None = None, completion: str = "viewed",
         panes: list[dict] | None = None, requires: list[str] | None = None, recognition: str | None = None,
         reveal: bool = False, stop: tuple[int, str] | None = None, related: list[str] | None = None) -> dict:
    """A declarative step. `requires`: data the step needs (see tour.REQUIREMENTS); `recognition`: an exercise
    strategy; `reveal`: explanations stay hidden until the person asks; `stop`/`related`: tour stop and deeper paths."""
    return {"phase": phase, "title": PHASES[phase], "prompt": prompt, "workspace": workspace, "focus": focus,
            "sequence": sequence, "experiment": experiment, "analyzer": analyzer, "completion": completion,
            "panes": panes, "requires": requires or [], "recognition": recognition, "reveal": reveal,
            "stop": {"number": stop[0], "label": stop[1]} if stop else None, "related": related or []}


PATHS: dict[str, dict] = {
    "anatomy": {
        "letter": "A", "title": "Anatomía de una composición",
        "objective": "Comprender las piezas, sus funciones y su contribución al conjunto.",
        "concepts": ["función musical", "capa", "voz", "jerarquía"], "analyzers": ["anatomy", "layers"],
        "criteria": "Has escuchado cada capa y sabes qué función cumple al menos una de ellas.",
        "steps": [
            step("question", "¿Cuántas cosas distintas suenan a la vez y qué hace cada una?", "overview"),
            step("dismantle", "Despliega la mezcla en familias, pistas y voces.", "anatomy", analyzer="anatomy"),
            step("listening", "Escucha cada capa por separado, de la más grave a la más aguda.", "anatomy",
                 focus="densest", sequence="each_layer", completion="listened"),
            step("explanation", "Lee qué función estimada tiene cada capa y por qué.", "anatomy", analyzer="layers"),
            step("experiment", "Quita la capa más prominente y escucha qué se pierde.", "experiment", focus="densest",
                 experiment={"type": "remove_layer", "target": "most_prominent"}, completion="experimented"),
            step("transfer", "En tu próxima pieza, decide antes de grabar qué función tendrá cada capa.", "anatomy",
                 completion="answered"),
        ],
    },
    "loop-to-song": {
        "letter": "B", "title": "Del loop a la canción",
        "objective": "Comprender repetición, variación, desarrollo y estructura horizontal.",
        "concepts": ["repetición", "variación", "desarrollo", "forma"], "analyzers": ["development", "layers"],
        "criteria": "Has comparado dos secciones y nombrado qué cambia y qué permanece.",
        "steps": [
            step("question", "Si todo parte de un loop, ¿qué hace que no aburra?", "overview"),
            step("observation", "Mira la radiografía: dónde entran y salen capas.", "overview", analyzer="layers"),
            step("comparison", "Compara las dos primeras secciones distintas.", "compare", focus="section_pair",
                 analyzer="development", sequence="section_ab", completion="listened"),
            step("explanation", "Qué permanece, qué aparece y qué se transforma.", "compare", focus="section_pair",
                 analyzer="development"),
            step("reconstruction", "Reconstruye la sección añadiendo capas una a una.", "experiment",
                 focus="densest", experiment={"type": "rebuild_section", "target": "hierarchy"},
                 completion="experimented"),
            step("transfer", "Escribe un plan de 64 compases a partir de un loop de 4.", "compare",
                 completion="answered"),
        ],
    },
    "weaving": {
        "letter": "C", "title": "Cómo se tejen las capas",
        "objective": "Comprender superposición, complementariedad, densidad y espacio.",
        "concepts": ["complementariedad", "densidad", "registro", "enmascaramiento"],
        "analyzers": ["layers", "register"],
        "criteria": "Has identificado dos capas que se turnan o que ocupan espacios distintos.",
        "steps": [
            step("question", "¿Cómo conviven tantas capas sin que suene caótico?", "layers"),
            step("visualization", "Observa el telar: qué capas coinciden y cuáles se turnan.", "layers",
                 analyzer="layers"),
            step("listening", "Escucha la entrada progresiva de capas por orden de protagonismo.", "layers",
                 focus="densest", sequence="layers_progressive", completion="listened"),
            step("observation", "Mira qué banda de frecuencias ocupa cada instrumento.", "sound",
                 analyzer="register"),
            step("experiment", "Reduce la densidad a tres capas y compara.", "experiment", focus="densest",
                 experiment={"type": "reduce_density", "params": {"keepLayers": 3}}, completion="experimented"),
            step("transfer", "Asigna a cada capa de tu pieza un registro y un momento propios.", "layers",
                 completion="answered"),
        ],
    },
    "voices": {
        "letter": "D", "title": "Cómo conviven las voces",
        "objective": "Comprender registro, contrapunto, independencia y conducción.",
        "concepts": ["movimiento contrario", "independencia rítmica", "cruces", "conducción de voces"],
        "analyzers": ["voices"],
        "criteria": "Has escuchado dos voces juntas y nombrado su tipo de movimiento predominante.",
        "steps": [
            step("question", "¿Por qué dos líneas pueden sonar a la vez sin estorbarse?", "voices"),
            step("visualization", "Sigue las trayectorias de las dos voces principales.", "voices",
                 analyzer="voices"),
            step("listening", "Escucha el bajo, la voz superior y luego ambas.", "voices", focus="densest",
                 sequence="bass_then_melody", completion="listened"),
            step("explanation", "Tipos de movimiento, cruces e independencia medidos.", "voices", analyzer="voices"),
            step("experiment", "Sube una octava la voz grave y escucha cómo cambia la relación.", "experiment",
                 focus="densest", experiment={"type": "shift_register", "target": "bass", "params": {"semitones": 12}},
                 completion="experimented"),
            step("transfer", "Escribe una contramelodía que se mueva en sentido contrario a tu melodía.", "voices",
                 completion="answered"),
        ],
    },
    "motion": {
        "letter": "E", "title": "Movimiento sin cambio armónico",
        "objective": "Comprender pulso, ostinato, ritmo, textura y evolución dinámica.",
        "concepts": ["ostinato", "pulso", "textura", "dinámica"], "analyzers": ["rhythm", "energy", "harmony"],
        "criteria": "Has localizado un pasaje con la armonía quieta y sabes qué lo mueve.",
        "steps": [
            step("question", "Si el acorde no cambia, ¿qué genera la sensación de avance?", "rhythm"),
            step("observation", "Mira el ritmo armónico y los patrones de cada capa.", "rhythm", analyzer="rhythm"),
            step("visualization", "Sigue la energía y la actividad rítmica en el tiempo.", "energy",
                 analyzer="energy"),
            step("listening", "Escucha el pasaje con el pulso solo y luego con todo.", "rhythm", focus="densest",
                 sequence="pulse_then_full", completion="listened"),
            step("experiment", "Mantén la armonía y cambia la subdivisión del pulso.", "experiment",
                 focus="densest", experiment={"type": "keep_harmony_change_pulse", "target": "pulse"},
                 completion="experimented"),
            step("transfer", "Sobre un solo acorde, crea 16 compases que evolucionen solo con ritmo y textura.",
                 "rhythm", completion="answered"),
        ],
    },
    "sonority": {
        "letter": "F", "title": "Construcción de sonoridad",
        "objective": "Comprender timbre, envolventes, espectro y transformación sonora.",
        "concepts": ["envolvente", "brillo", "espectro", "estéreo"], "analyzers": ["sonority", "register"],
        "criteria": "Has comparado el sonido con y sin filtro y descrito su envolvente.",
        "steps": [
            step("question", "¿Qué hace que este sonido sea cálido, brillante o lejano?", "sound"),
            step("observation", "Observa espectrograma, espectro y envolvente.", "sound", focus="first_section",
                 analyzer="sonority"),
            step("explanation", "Mediciones directas e hipótesis de diseño sonoro, por separado.", "sound",
                 focus="first_section", analyzer="sonority"),
            step("experiment", "Filtra los agudos y compara el brillo.", "experiment", focus="first_section",
                 experiment={"type": "brightness_filter", "params": {"type": "lowpass", "frequency": 1500}},
                 completion="experimented"),
            step("transfer", "Diseña un sonido propio con un ataque y un brillo intencionados.", "sound",
                 completion="answered"),
        ],
    },
    "tension": {
        "letter": "G", "title": "Tensión y resolución",
        "objective": "Comprender cómo distintas dimensiones contribuyen a la expectativa musical.",
        "concepts": ["tensión", "resolución", "expectativa", "clímax"], "analyzers": ["energy"],
        "criteria": "Has localizado un pico de tensión y sabes qué factores lo forman.",
        "steps": [
            step("question", "¿Dónde sientes más tensión y qué la produce?", "energy"),
            step("visualization", "Observa cada factor por separado y la curva ponderada.", "energy",
                 analyzer="energy"),
            step("listening", "Escucha el pico de tensión y lo que viene después.", "energy", focus="tension_peak",
                 sequence="region_twice", completion="listened"),
            step("explanation", "Factores, pesos y límites de la curva.", "energy", analyzer="energy"),
            step("transfer", "Planifica un clímax combinando al menos tres factores.", "energy",
                 completion="answered"),
        ],
    },
    "transitions": {
        "letter": "H", "title": "Transiciones",
        "objective": "Comprender cómo se pasa de una idea musical a otra.",
        "concepts": ["anticipación", "break", "superposición", "cambio de textura"],
        "analyzers": ["transitions"],
        "criteria": "Has escuchado una transición con y sin uno de sus elementos.",
        "steps": [
            step("question", "¿Cómo te avisa la música de que algo va a cambiar?", "energy"),
            step("observation", "Examina el antes, el durante y el después del primer cambio.", "energy",
                 focus="first_transition", analyzer="transitions"),
            step("listening", "Escucha el antes y el después.", "energy", focus="first_transition",
                 sequence="before_after", completion="listened"),
            step("experiment", "Escucha la transición sin la capa que entra.", "experiment",
                 focus="first_transition", experiment={"type": "transition_without", "target": "entering"},
                 completion="experimented"),
            step("transfer", "Diseña tres transiciones distintas para la misma pareja de secciones.", "energy",
                 completion="answered"),
        ],
    },
    "motif": {
        "letter": "I", "title": "Identidad de un motivo",
        "objective": "Comprender cómo una pequeña idea puede generar una composición extensa.",
        "concepts": ["motivo", "transposición", "variación", "desarrollo temático"],
        "analyzers": ["motif-transformations"],
        "criteria": "Has escuchado el motivo y al menos dos de sus variantes.",
        "steps": [
            step("question", "¿Qué idea pequeña reconoces a lo largo de toda la pieza?", "motifs"),
            step("visualization", "Mira el motivo de referencia y dónde reaparece.", "motifs", focus="first_motif",
                 analyzer="motif-transformations"),
            step("listening", "Escucha el motivo y sus apariciones seguidas.", "motifs", focus="first_motif",
                 sequence="motif_occurrences", completion="listened"),
            step("explanation", "Qué transformaciones se miden en cada aparición.", "motifs",
                 analyzer="motif-transformations"),
            step("transfer", "Escribe un motivo de 4 notas y cinco transformaciones suyas.", "motifs",
                 completion="answered"),
        ],
    },
    "compose": {
        "letter": "J", "title": "Aprender para componer",
        "objective": "Extraer principios de la obra estudiada y convertirlos en ejercicios originales.",
        "concepts": ["principio compositivo", "ejercicio", "plan de desarrollo"],
        "analyzers": ["layers", "development", "harmony"],
        "criteria": "Has guardado un ejercicio original y un hallazgo con su aplicación compositiva.",
        "steps": [
            step("question", "¿Qué tres decisiones de esta pieza te gustaría usar en la tuya?", "overview"),
            step("observation", "Repasa capas, desarrollo y armonía.", "overview", analyzer="layers"),
            step("comparison", "Revisa qué cambia entre secciones.", "compare", focus="section_pair",
                 analyzer="development"),
            step("transfer", "Genera un ejercicio original (no reutiliza notas de la canción).", "overview",
                 completion="answered"),
        ],
    },
}


def _native_path(number: int, title: str, objective: str, concepts: list[str], analyzers_used: list[str],
                 criteria: str, steps: list[dict]) -> dict:
    """A path for projects made in SynthMate: it starts from what the person configured and played."""
    return {"letter": f"N{number}", "title": title, "objective": objective, "concepts": concepts,
            "analyzers": analyzers_used, "criteria": criteria, "steps": steps, "requires": "native"}


PATHS.update({
    "sm-anatomy": _native_path(
        1, "Cómo está hecha tu pieza", "Ver tu proyecto como un todo: capas, loops y escenas, y qué hace cada uno.",
        ["capa", "loop", "escena"], ["layer-ecology", "scene-architecture"],
        "Sabes nombrar la función de cada capa activa.",
        [step("question", "¿Qué capas suenan en tu pieza y para qué pusiste cada una?", "live"),
         step("observation", "Mira el plano: escenas por capas.", "live", analyzer="scene-architecture"),
         step("explanation", "Qué dice el análisis de cada capa.", "live-learning", analyzer="layer-ecology"),
         step("transfer", "Elige una capa que podrías quitar sin perder nada y explica por qué.", "live",
              completion="answered")]),
    "sm-function": _native_path(
        2, "Función configurada y función real", "Comparar el papel que diste a cada capa con lo que de verdad hace.",
        ["función musical", "intención", "resultado"], ["layer-ecology"],
        "Has encontrado una capa cuyo papel real difiere del configurado, o confirmado que todas cumplen el suyo.",
        [step("question", "¿Hace cada capa lo que le pediste?", "live-learning"),
         step("comparison", "Función configurada frente a la estimada, capa por capa.", "live-learning",
              analyzer="layer-ecology"),
         step("listening", "Escucha cada capa sola.", "live-learning", sequence="each_layer", completion="listened"),
         step("transfer", "Decide si cambias la función o las notas de la capa que no encaja.", "live-learning",
              completion="answered")]),
    "sm-loop-to-scene": _native_path(
        3, "Del loop a la escena", "Cómo un loop se convierte en parte de una forma.", ["loop", "repetición", "escena"],
        ["loop-evolution", "scene-architecture"], "Sabes en qué escenas aparece tu loop principal y cómo cambió.",
        [step("question", "¿Qué loop sostiene tu pieza?", "live-performance"),
         step("observation", "Cada loop: toma original, overdubs y apariciones.", "live-performance",
              analyzer="loop-evolution"),
         step("explanation", "En qué escenas vive cada loop.", "live-scenes", analyzer="scene-architecture"),
         step("transfer", "Planifica una escena nueva que reutilice ese loop transformado.", "live-scenes",
              completion="answered")]),
    "sm-scenes": _native_path(
        4, "Arquitectura de escenas", "Entender la forma como una sucesión de escenas y sus contrastes.",
        ["forma", "contraste", "transición"], ["scene-architecture", "transitions"],
        "Has identificado el cambio de escena más fuerte y lo has escuchado.",
        [step("question", "¿Dónde cambia más tu pieza?", "live-scenes"),
         step("observation", "Qué capas entran y salen en cada paso.", "live-scenes", analyzer="scene-architecture"),
         step("listening", "Escucha la transición más marcada.", "live-scenes", focus="first_transition",
              sequence="before_after", completion="listened"),
         step("transfer", "Diseña una transición más suave o más brusca para ese punto.", "live-scenes",
              completion="answered")]),
    "sm-space": _native_path(
        5, "Registro y espacio entre capas", "Ver qué capas comparten espacio y cuándo se tapan.",
        ["registro", "enmascaramiento", "espacio"], ["layer-ecology", "register"],
        "Has escuchado un par de capas que comparten registro y decidido qué hacer.",
        [step("question", "¿Se oye todo lo que tocas?", "live-learning"),
         step("observation", "Dónde coinciden las capas en registro y en el tiempo.", "live-learning", analyzer="layer-ecology"),
         step("experiment", "Prueba a reducir la densidad de la capa más presente, en SynthMate.", "live-learning",
              focus="densest", experiment={"type": "sm_reduce_density", "target": "most_prominent"},
              completion="experimented"),
         step("transfer", "Reparte el registro: decide la franja de cada capa.", "live-learning",
              completion="answered")]),
    "sm-sound": _native_path(
        6, "Anatomía de un sonido", "Leer cómo está construido un sonido de SynthMate y qué lo hace único.",
        ["oscilador", "filtro", "envolvente", "modulación"], ["synth-anatomy", "sonority"],
        "Sabes qué parámetros distinguen tu sonido de su punto de partida.",
        [step("question", "¿Qué hace que tu sonido suene así?", "live-sound"),
         step("dismantle", "Bloques y parámetros del instrumento, con sus unidades.", "live-sound",
              analyzer="synth-anatomy"),
         step("explanation", "Lo que se mide en el audio de esa capa.", "live-sound", analyzer="sonority"),
         step("transfer", "Cambia un solo parámetro de la firma y describe la diferencia.", "live-sound",
              completion="answered")]),
    "sm-performance": _native_path(
        7, "La interpretación en directo", "Ver lo que añadiste tocando: overdubs, variaciones y microtiempo.",
        ["interpretación", "overdub", "microtiempo"], ["loop-evolution", "rhythm"],
        "Has comparado una toma original con su versión final.",
        [step("question", "¿Qué cambió en tus loops mientras tocabas?", "live-performance"),
         step("observation", "Overdubs y transformaciones de cada loop.", "live-performance",
              analyzer="loop-evolution"),
         step("explanation", "Acentos y desplazamientos del ritmo tocado.", "live-performance", analyzer="rhythm"),
         step("transfer", "Graba una variación de un loop y compárala con la original.", "live-performance",
              completion="answered")]),
    "sm-history": _native_path(
        8, "Historia de tu composición", "Recorrer las revisiones para ver el camino que tomó la pieza.",
        ["proceso", "revisión", "decisión"], ["composition-history"],
        "Has identificado la decisión que más cambió la pieza.",
        [step("question", "¿Cuándo empezó a ser la pieza que es?", "live-learning"),
         step("observation", "Lo que cambió entre revisiones.", "live-learning", analyzer="composition-history"),
         step("transfer", "Anota qué decisión repetirías en tu próxima pieza.", "live-learning",
              completion="answered")]),
    "sm-reference": _native_path(
        9, "Tu pieza y una referencia", "Comparar tu pieza con una canción que admiras, con las mismas medidas.",
        ["referencia", "comparación", "estilo"], ["reference-bridge"],
        "Has elegido una diferencia con la referencia que quieres trabajar.",
        [step("question", "¿Qué tiene la referencia que tu pieza aún no tiene?", "live-composition"),
         step("comparison", "Familias, registros, tempo y forma, lado a lado (elige la referencia en el lab).",
              "live-composition", analyzer="reference-bridge"),
         step("transfer", "Elige una diferencia y pruébala en una escena nueva.", "live-composition",
              completion="answered")]),
    "sm-experiment": _native_path(
        10, "Experimentar en el instrumento", "Probar hipótesis con variantes que SynthMate construye sin tocar el "
        "original.", ["hipótesis", "variable", "variante"], ["layer-ecology"],
        "Has escuchado una variante y decidido si quedártela.",
        [step("question", "¿Qué pasaría si una capa tocara la mitad de notas?", "live"),
         step("experiment", "Escucha la variante construida por SynthMate.", "live", focus="densest",
              experiment={"type": "sm_reduce_density", "target": "most_prominent", "params": {"keep": 0.5}},
              completion="experimented"),
         step("transfer", "Si te convence, guárdala como escena nueva desde SynthMate.", "live",
              completion="answered")]),
})


PATHS.update(tour.tour_paths(step))


def list_paths() -> list[dict]:
    return [
        {"id": key, "letter": p["letter"], "title": p["title"], "objective": p["objective"], "concepts": p["concepts"],
         "analyzers": p["analyzers"], "criteria": p["criteria"], "requires": p.get("requires"),
         "kind": p.get("kind", "path"), "minutes": p.get("minutes"),
         "steps": [{"phase": s["phase"], "title": s["title"], "prompt": s["prompt"], "stop": s.get("stop")}
                   for s in p["steps"]]}
        for key, p in PATHS.items()
    ]


# --- Strategies -------------------------------------------------------------------------------


def _layers_reading(song: Song) -> dict:
    return analyzers.run_cached(song, "layers", {})["data"]


def focus_region(song: Song, strategy: str) -> tuple[float, float] | None:
    duration = song.project.duration or 0
    sections = song.sections()
    if strategy == "song" or not duration:
        return None
    if strategy == "top_insight":
        return tour.top_insight_region(song)
    if strategy == "first_section" and sections:
        return sections[0]["start"], min(sections[0]["end"], sections[0]["start"] + 30)
    if strategy == "section_pair":
        pair = section_pair(song)
        return (pair[0]["start"], pair[1]["end"]) if pair else None
    if strategy == "first_transition":
        found = analyzers.run_cached(song, "transitions", {})["data"]["transitions"]
        if found:
            return max(0, found[0]["time"] - 6), min(duration, found[0]["time"] + 6)
    if strategy == "first_motif":
        motifs = song.motifs()
        if motifs:
            occ = motifs[0]["occurrences"]
            return occ[0]["start"], min(duration, occ[min(len(occ) - 1, 3)]["end"])
    if strategy == "tension_peak":
        peaks = analyzers.run_cached(song, "energy", {})["data"]["peaks"]
        if peaks:
            return max(0, peaks[0]["start"] - 4), min(duration, peaks[0]["end"] + 8)
    if strategy in ("densest", "tension_peak", "first_transition", "first_motif", "section_pair"):
        reading = _layers_reading(song)
        if reading["density"]:
            index = max(range(len(reading["density"])), key=lambda i: reading["density"][i])
            start = reading["windows"][index][0]
            end = reading["windows"][min(len(reading["windows"]) - 1, index + 7)][1]
            return start, max(end, min(duration, start + 8))
    return None


def section_pair(song: Song) -> tuple[dict, dict] | None:
    sections = song.sections()
    for a, b in zip(sections[:-1], sections[1:], strict=False):
        if a["label"].rstrip("′'") != b["label"].rstrip("′'"):
            return a, b
    return (sections[0], sections[1]) if len(sections) > 1 else None


def _ranked_tracks(song: Song) -> list[dict]:
    reading = _layers_reading(song)
    by_key = {t["key"]: t for t in song.tracks()}
    return [by_key[k] for k in reading["hierarchy"] if k in by_key]


def listening_sequence(song: Song, strategy: str | None, region: tuple[float, float] | None) -> list[dict]:
    if not strategy:
        return []
    span = {"start": region[0], "end": region[1]} if region else None
    tracks = _ranked_tracks(song)
    source = "stems" if any(t["hasAudio"] for t in tracks) else "midi"
    full = {"label": "Mezcla completa", "region": span, "source": "original"}
    if strategy == "each_layer":
        ordered = sorted(tracks, key=lambda t: t["family"] != "bass")
        return [{"label": t["label"], "region": span, "solo": [t["key"]], "source": source} for t in ordered[:6]] + [full]
    if strategy in ("layers_progressive",):
        steps, keys = [], []
        for track in reversed(tracks[:6]):
            keys.append(track["key"])
            steps.append({"label": f"+ {track['label']}", "region": span, "solo": list(keys), "source": source})
        return [*steps, full]
    if strategy == "bass_then_melody":
        bass = next((t for t in tracks if t["family"] == "bass"), tracks[-1] if tracks else None)
        melody = next((t for t in tracks if t["family"] in ("melody", "counterpoint")), tracks[0] if tracks else None)
        if not bass or not melody or bass["key"] == melody["key"]:
            return [full]
        return [
            {"label": bass["label"], "region": span, "solo": [bass["key"]], "source": source},
            {"label": melody["label"], "region": span, "solo": [melody["key"]], "source": source},
            {"label": "Las dos juntas", "region": span, "solo": [bass["key"], melody["key"]], "source": source},
            full,
        ]
    if strategy == "pulse_then_full":
        pulse = next((t for t in tracks if t["family"] in ("pulse", "percussion")), None)
        first = [{"label": pulse["label"], "region": span, "solo": [pulse["key"]], "source": source}] if pulse else []
        return [*first, full]
    if strategy == "section_ab":
        pair = section_pair(song)
        if not pair:
            return [full]
        return [{"label": s["label"], "region": {"start": s["start"], "end": min(s["end"], s["start"] + 20)},
                 "source": "original"} for s in pair]
    if strategy == "before_after" and region:
        middle = (region[0] + region[1]) / 2
        return [{"label": "Antes", "region": {"start": region[0], "end": middle}, "source": "original"},
                {"label": "Después", "region": {"start": middle, "end": region[1]}, "source": "original"},
                {"label": "Todo seguido", "region": span, "source": "original"}]
    if strategy == "motif_occurrences" and song.motifs():
        motif = song.motifs()[0]
        return [{"label": f"Aparición {i + 1}", "region": {"start": o["start"], "end": o["end"] + 0.3},
                 "source": "original"} for i, o in enumerate(motif["occurrences"][:6])]
    if strategy == "region_twice":
        return [{**full, "repeat": 2}]
    return [full]


def _experiment(song: Song, spec: dict | None, region) -> dict | None:
    if not spec:
        return None
    tracks = _ranked_tracks(song)
    params = dict(spec.get("params", {}))
    target = spec.get("target")
    if target == "most_prominent" and tracks:
        params["trackKeys"] = [tracks[0]["key"]]
    elif target == "hierarchy":
        params["order"] = [t["key"] for t in reversed(tracks[:8])]
    elif target == "bass":
        bass = next((t for t in tracks if t["family"] == "bass" and t["activeSource"]), None)
        if bass:
            params["trackKeys"] = [bass["key"]]
    elif target == "pulse":
        pulse = next((t for t in tracks if t["family"] in ("pulse", "harmony") and t["activeSource"]), None)
        if pulse:
            params["trackKeys"] = [pulse["key"]]
    elif target == "entering":
        found = analyzers.run_cached(song, "transitions", {})["data"]["transitions"]
        if found and found[0]["entering"]:
            params["trackKeys"] = found[0]["entering"][:2]
            params["time"] = found[0]["time"]
    return {"type": spec["type"], "params": params}


def _explanations(song: Song, analyzer: str | None, region) -> tuple[list[dict], list[str]]:
    """Explanations from analyzer findings only. With nothing measured, the step says so."""
    if not analyzer:
        return [], []
    params = {"start": region[0], "end": region[1]} if region and analyzer not in ("anatomy", "transitions",
                                                                                   "negative-space", "development",
                                                                                   "motif-transformations") else {}
    try:
        result = analyzers.run_cached(song, analyzer, params)
    except analyzers.AnalyzerError as error:
        return [{"text": f"No se puede analizar con los datos disponibles: {error}", "kind": "fact"}], []
    kinds = {"measurement": "fact", "detection": "fact", "inference": "hypothesis", "interpretation": "interpretation"}
    explanations = [
        {"text": f"{f['title']}: {f['body']}", "kind": kinds.get(f["kind"], "hypothesis"), "evidenceIds": [f["id"]]}
        for f in result.get("findings", [])[:4]
    ]
    data = result.get("data", {})
    if analyzer == "voices":
        for relation in data.get("relationships", [])[:2]:
            if relation["sentences"]:
                explanations.append({"text": " ".join(relation["sentences"]), "kind": "fact", "evidenceIds": []})
    if analyzer == "development":
        for change in (data.get("steps") or [{}])[0].get("changes", [])[:4]:
            explanations.append({"text": change["text"], "kind": "fact", "evidenceIds": []})
    if analyzer == "insights":
        ranked = sorted(data.get("insights", []), key=lambda item: -item["priority"])
        for item in [i for i in ranked if region is None or (i["start"] < region[1] and i["end"] > region[0])][:3]:
            explanations.append({"text": f"{item['concept']}: {item['summary']}", "kind": "fact",
                                 "evidenceIds": item["evidenceIds"][:10]})
            explanations.append({"text": item["hypotheses"][0], "kind": "hypothesis", "evidenceIds": []})
    if analyzer == "relationships":
        for pair in data.get("pairs", [])[:2]:
            if pair["sentences"]:
                explanations.append({"text": " ".join(pair["sentences"]), "kind": "fact", "evidenceIds": []})
    if analyzer == "sonority":
        for item in data.get("hypotheses", [])[:3]:
            explanations.append({"text": item["text"], "kind": "hypothesis", "evidenceIds": []})
    if not explanations:
        explanations.append({"text": "El análisis no encontró hallazgos destacables en esta región.", "kind": "fact"})
    return explanations[:8], [f["id"] for f in result.get("findings", [])]


def build_step(song: Song, path_id: str | None, step_spec: dict, index: int, total: int) -> dict:
    """Resolve one declarative step against the song into a validated presentation (as a dict)."""
    from .catalog import WORKSPACES

    checked = tour.check_requirements(song, step_spec.get("requires", []))
    region = focus_region(song, step_spec.get("focus", "song")) if not checked["skipped"] else None
    explanations, evidence = ([], []) if checked["skipped"] else _explanations(song, step_spec.get("analyzer"), region)
    sequence = [] if checked["skipped"] else listening_sequence(song, step_spec.get("sequence"), region)
    if "isolation" in step_spec.get("requires", []) and checked["adapted"]:
        sequence = [item for item in sequence if not item.get("solo")] or sequence[-1:]
    workspace = step_spec.get("workspace") if step_spec.get("workspace") in WORKSPACES else "overview"
    presentation = AnalysisPresentation(
        projectId=song.project.id,
        title=f"{index + 1}/{total} · {step_spec['title']}",
        objective=step_spec["prompt"],
        region={"start": region[0], "end": region[1]} if region else None,
        workspace=workspace,
        panes=step_spec.get("panes") or [],
        highlights=[{"start": region[0], "end": region[1], "label": step_spec["title"]}] if region else [],
        loop=bool(region),
        sequence=sequence,
        experiment=None if checked["skipped"] else _experiment(song, step_spec.get("experiment"), region),
        questions=[step_spec["prompt"]] if step_spec["phase"] in ("question", "transfer") else [],
        explanations=explanations,
        evidenceIds=evidence[:50],
        inspector="learning",
        actions=[{"label": "Siguiente paso", "action": "next_step"}],
    )
    return {
        "index": index,
        "phase": step_spec["phase"],
        "title": step_spec["title"],
        "prompt": step_spec["prompt"],
        "completion": step_spec.get("completion", "viewed"),
        "done": False,
        "answer": None,
        "pathId": path_id,
        "presentation": presentation.model_dump(),
        "stop": step_spec.get("stop"),
        "related": [key for key in step_spec.get("related", []) if key in PATHS],
        "reveal": step_spec.get("reveal", False),
        "recognition": None if checked["skipped"] else tour.recognition(song, step_spec.get("recognition")),
        "skipped": checked["skipped"],
        "adapted": checked["adapted"],
    }


def build_path(song: Song, path_id: str) -> dict:
    path = PATHS.get(path_id)
    if path is None:
        raise analyzers.AnalyzerError(f"No existe la ruta «{path_id[:40]}».")
    analyzers.require_analysis(song)
    if path.get("requires") == "native" and song.project.source_type != "synthmate":
        raise analyzers.AnalyzerError("Esta ruta es para proyectos hechos en SynthMate.")
    steps = [build_step(song, path_id, s, i, len(path["steps"])) for i, s in enumerate(path["steps"])]
    return {"title": f"Ruta {path['letter']} · {path['title']}", "objective": path["objective"], "steps": steps}
