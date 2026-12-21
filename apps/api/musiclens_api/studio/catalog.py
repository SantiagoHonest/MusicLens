"""The safe catalog: every visualization, workspace, experiment type and parameter the interface accepts.

Presentations, MCP commands and learning steps can only name items from here, with parameters that pass these
schemas. The interface never runs code sent by a model.

Parameter schema: {name: {"type": bool|int|number|enum|string|trackKeys|voiceIds|regions|factors, ...}}
"""

from __future__ import annotations

from typing import Any

CATALOG_VERSION = "1"

ENERGY_FACTORS = ["intensity", "density", "rhythmicActivity", "harmonicInstability", "roughness", "registerSpan",
                  "novelty", "expectation"]

VISUALIZATIONS: dict[str, dict] = {
    "x-ray": {
        "title": "Composition X-Ray",
        "label": "Radiografía",
        "description": "Pistas sincronizadas de secciones, armonía, actividad, densidad, energía, novedad y eventos.",
        "dimensions": ["temporal", "layers", "harmony", "dynamics", "transitions"],
        "analyzers": ["layers", "energy"],
        "modes": ["lanes"],
        "params": {
            "lanes": {"type": "enum-list", "options": ["sections", "harmony", "activity", "density", "energy",
                                                       "novelty", "events", "timbre", "tension"]},
        },
        "actions": ["select_region", "open_lab"],
        "comparison": False, "playback": True, "export": False,
    },
    "exploded": {
        "title": "Exploded View",
        "label": "Vista explosionada",
        "description": "Desmontaje jerárquico: mezcla, familias, pistas, voces y patrones.",
        "dimensions": ["anatomy"],
        "analyzers": ["anatomy"],
        "modes": ["exploded", "tree"],
        "params": {"depth": {"type": "int", "min": 1, "max": 4, "default": 3},
                   "spacing": {"type": "number", "min": 0, "max": 1, "default": 0.6}},
        "actions": ["expand", "collapse", "solo", "mute", "rebuild"],
        "comparison": False, "playback": True, "export": False,
    },
    "weave": {
        "title": "Musical Weave",
        "label": "Telar",
        "description": "Las voces como bandas temporales; relaciones de complementariedad y solapamiento.",
        "dimensions": ["voices", "layers"],
        "analyzers": ["voices", "layers"],
        "modes": ["register", "rhythm", "intensity", "function", "contour", "prominence"],
        "params": {"simplified": {"type": "bool", "default": False},
                   "maxVoices": {"type": "int", "min": 2, "max": 16, "default": 8}},
        "actions": ["select_voices", "play_voice"],
        "comparison": False, "playback": True, "export": False,
    },
    "harmony": {
        "title": "Harmonic Atlas",
        "label": "Atlas armónico",
        "description": "Acordes, notas comunes, conducción de voces, pedales y modos candidatos.",
        "dimensions": ["harmony"],
        "analyzers": ["harmony"],
        "modes": ["chords", "voicings", "scales"],
        "params": {"showAlternatives": {"type": "bool", "default": True}},
        "actions": ["play_chord", "select_chord"],
        "comparison": True, "playback": True, "export": False,
    },
    "voice-flow": {
        "title": "Voice Flow",
        "label": "Flujo de voces",
        "description": "Trayectorias tiempo-altura y tipos de movimiento entre dos voces.",
        "dimensions": ["voices"],
        "analyzers": ["voices"],
        "modes": ["trajectories", "intervals"],
        "params": {"voices": {"type": "voiceIds", "max": 6}, "showMotion": {"type": "bool", "default": True}},
        "actions": ["select_voices", "play_voice"],
        "comparison": True, "playback": True, "export": False,
    },
    "rhythm": {
        "title": "Rhythm Microscope",
        "label": "Microscopio rítmico",
        "description": "Rejilla de subdivisiones, acentos, microtiming y vista circular.",
        "dimensions": ["rhythm"],
        "analyzers": ["rhythm"],
        "modes": ["grid", "circular"],
        "params": {"showMicrotiming": {"type": "bool", "default": True}, "trackKeys": {"type": "trackKeys", "max": 8}},
        "actions": ["loop_region", "set_playback_speed", "metronome"],
        "comparison": True, "playback": True, "export": False,
    },
    "motif-dna": {
        "title": "Motif DNA",
        "label": "ADN del motivo",
        "description": "El motivo de referencia y sus apariciones con su transformación.",
        "dimensions": ["motifs"],
        "analyzers": ["motif-transformations"],
        "modes": ["map", "stack"],
        "params": {"motifId": {"type": "string", "max": 120}},
        "actions": ["play_motif"],
        "comparison": True, "playback": True, "export": False,
    },
    "sound-lab": {
        "title": "Sound Lab",
        "label": "Laboratorio de sonido",
        "description": "Espectrograma, espectro, envolvente y estéreo; filtros y comparación A/B.",
        "dimensions": ["sonority"],
        "analyzers": ["sonority"],
        "modes": ["spectrogram", "spectrum", "envelope", "stereo"],
        "params": {"trackKey": {"type": "trackKeys", "max": 1}, "compareTrackKey": {"type": "trackKeys", "max": 1}},
        "actions": ["audition_frequency_band", "filter"],
        "comparison": True, "playback": True, "export": False,
    },
    "frequency-habitat": {
        "title": "Frequency Habitat",
        "label": "Hábitat de frecuencias",
        "description": "Espacio que ocupa cada instrumento: altura musical o frecuencia espectral.",
        "dimensions": ["register"],
        "analyzers": ["register"],
        "modes": ["pitch", "spectral"],
        "params": {"showMasking": {"type": "bool", "default": True}},
        "actions": ["audition_frequency_band", "solo"],
        "comparison": False, "playback": True, "export": False,
    },
    "evolution": {
        "title": "Evolution Lab",
        "label": "Laboratorio evolutivo",
        "description": "Qué permanece, aparece, desaparece o cambia entre regiones.",
        "dimensions": ["development"],
        "analyzers": ["development"],
        "modes": ["summary", "dimensions"],
        "params": {"regions": {"type": "regions", "max": 8}},
        "actions": ["play_comparison"],
        "comparison": True, "playback": True, "export": False,
    },
    "transition": {
        "title": "Transition Microscope",
        "label": "Microscopio de transiciones",
        "description": "Antes, durante y después de un cambio; qué contribuye a la transición.",
        "dimensions": ["transitions"],
        "analyzers": ["transitions"],
        "modes": ["single"],
        "params": {"time": {"type": "number", "min": 0, "max": 36000}},
        "actions": ["play_comparison", "mute"],
        "comparison": True, "playback": True, "export": False,
    },
    "energy": {
        "title": "Energy Landscape",
        "label": "Paisaje de energía",
        "description": "Energía, densidad, actividad, novedad y factores de tensión con sus pesos.",
        "dimensions": ["dynamics", "tension"],
        "analyzers": ["energy"],
        "modes": ["factors", "composite"],
        "params": {"factors": {"type": "enum-list", "options": ENERGY_FACTORS}},
        "actions": ["select_region"],
        "comparison": False, "playback": True, "export": False,
    },
    "negative-space": {
        "title": "Negative Space",
        "label": "Espacio negativo",
        "description": "Silencios, huecos de capas, valles de densidad y respiraciones.",
        "dimensions": ["negative_space"],
        "analyzers": ["negative-space", "layers"],
        "modes": ["silence", "layers"],
        "params": {},
        "actions": ["select_region"],
        "comparison": False, "playback": True, "export": False,
    },
    "piano-roll": {
        "title": "Piano Roll",
        "label": "Piano roll",
        "description": "Notas de una pista con edición, deshacer y escucha.",
        "dimensions": ["anatomy", "harmony"],
        "analyzers": [],
        "modes": ["notes"],
        "params": {"trackKey": {"type": "trackKeys", "max": 1}},
        "actions": ["play_notes"],
        "comparison": False, "playback": True, "export": False,
    },
}

PANELS = {
    "library": "Biblioteca", "tracks": "Pistas y capas", "sections": "Secciones", "motifs": "Motivos",
    "experiments": "Experimentos", "learning": "Aprendizaje", "notebook": "Cuaderno", "findings": "Hallazgos",
}

# Workspaces: the seven working modes plus one per tool of the rail. A workspace is a declarative layout.
WORKSPACES: dict[str, dict] = {
    "overview": {"label": "Overview", "kind": "mode", "split": "single", "panes": ["x-ray"], "left": "sections"},
    "arrangement": {"label": "Arrangement", "kind": "mode", "split": "horizontal", "panes": ["x-ray", "negative-space"],
                    "left": "tracks"},
    "deep": {"label": "Deep Analysis", "kind": "mode", "split": "vertical", "panes": ["harmony", "voice-flow"],
             "left": "tracks"},
    "compare": {"label": "Compare", "kind": "mode", "split": "single", "panes": ["evolution"], "left": "sections"},
    "sound": {"label": "Sound Design", "kind": "mode", "split": "horizontal", "panes": ["sound-lab", "frequency-habitat"],
              "left": "tracks"},
    "experiment": {"label": "Experiment", "kind": "mode", "split": "single", "panes": ["exploded"],
                   "left": "experiments"},
    "learning": {"label": "Guided Learning", "kind": "mode", "split": "horizontal", "panes": ["weave", "x-ray"],
                 "left": "learning"},
    "anatomy": {"label": "Anatomy", "kind": "tool", "split": "single", "panes": ["exploded"], "left": "tracks"},
    "layers": {"label": "Layers", "kind": "tool", "split": "horizontal", "panes": ["weave", "frequency-habitat"],
               "left": "tracks"},
    "harmony": {"label": "Harmony", "kind": "tool", "split": "single", "panes": ["harmony"], "left": "sections"},
    "voices": {"label": "Voices", "kind": "tool", "split": "horizontal", "panes": ["voice-flow", "weave"],
               "left": "tracks"},
    "rhythm": {"label": "Rhythm", "kind": "tool", "split": "single", "panes": ["rhythm"], "left": "tracks"},
    "motifs": {"label": "Motifs", "kind": "tool", "split": "single", "panes": ["motif-dna"], "left": "motifs"},
    "energy": {"label": "Energy", "kind": "tool", "split": "horizontal", "panes": ["energy", "transition"],
               "left": "sections"},
    "notes": {"label": "Notes", "kind": "tool", "split": "single", "panes": ["piano-roll"], "left": "tracks"},
}

SPLITS = ("single", "horizontal", "vertical")

# Experiment types. `sources` says what can be heard: original audio, separated audio or MIDI reconstruction.
EXPERIMENT_TYPES: dict[str, dict] = {
    "remove_layer": {"label": "Quitar una capa", "sources": ["stems", "midi"], "targets": "tracks",
                     "params": {"trackKeys": {"type": "trackKeys", "max": 8}}},
    "add_layers": {"label": "Añadir capas progresivamente", "sources": ["stems", "midi"], "targets": "tracks",
                   "params": {"order": {"type": "trackKeys", "max": 12},
                              "stepSeconds": {"type": "number", "min": 2, "max": 60, "default": 8}}},
    "isolate_voices": {"label": "Aislar dos voces", "sources": ["midi"], "targets": "voices",
                       "params": {"voices": {"type": "voiceIds", "max": 4}}},
    "shift_register": {"label": "Cambiar el registro de una voz reconstruida", "sources": ["midi"],
                       "targets": "tracks", "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                                       "semitones": {"type": "int", "min": -24, "max": 24}}},
    "simplify_pattern": {"label": "Simplificar un patrón", "sources": ["midi"], "targets": "tracks",
                         "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                    "keep": {"type": "enum", "options": ["downbeats", "beats", "strong"],
                                             "default": "beats"}}},
    "remove_notes": {"label": "Eliminar notas", "sources": ["midi"], "targets": "tracks",
                     "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                "share": {"type": "number", "min": 0.05, "max": 0.9, "default": 0.3},
                                "criterion": {"type": "enum", "options": ["shortest", "quietest", "every_other"],
                                              "default": "shortest"}}},
    "change_subdivision": {"label": "Cambiar la subdivisión", "sources": ["midi"], "targets": "tracks",
                           "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                      "subdivision": {"type": "enum", "options": ["2", "3", "4", "6"], "default": "4"}}},
    "modify_rhythm": {"label": "Modificar el ritmo de una reconstrucción", "sources": ["midi"], "targets": "tracks",
                      "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                 "swing": {"type": "number", "min": 0, "max": 0.6, "default": 0.2},
                                 "shiftBeats": {"type": "number", "min": -1, "max": 1, "default": 0}}},
    "compare_voicings": {"label": "Comparar voicings", "sources": ["midi"], "targets": "chords",
                         "params": {"voicing": {"type": "enum", "options": ["close", "open", "drop2", "shell"],
                                                "default": "open"}}},
    "keep_harmony_change_pulse": {"label": "Mantener la armonía y modificar el pulso", "sources": ["midi"],
                                  "targets": "tracks",
                                  "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                             "subdivision": {"type": "enum", "options": ["2", "3", "4", "6"],
                                                             "default": "3"}}},
    "keep_pulse_change_harmony": {"label": "Mantener el pulso y modificar la armonía", "sources": ["midi"],
                                  "targets": "tracks",
                                  "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                             "semitones": {"type": "int", "min": -11, "max": 11, "default": 5}}},
    "reduce_density": {"label": "Reducir la densidad", "sources": ["stems", "midi"], "targets": "tracks",
                       "params": {"keepLayers": {"type": "int", "min": 1, "max": 12, "default": 3}}},
    "brightness_filter": {"label": "Modificar el brillo con un filtro", "sources": ["original", "stems", "midi"],
                          "targets": "mix",
                          "params": {"type": {"type": "enum", "options": ["lowpass", "highpass", "bandpass"],
                                              "default": "lowpass"},
                                     "frequency": {"type": "number", "min": 40, "max": 18000, "default": 2000},
                                     "q": {"type": "number", "min": 0.3, "max": 12, "default": 0.8}}},
    "compare_textures": {"label": "Comparar texturas", "sources": ["stems", "original"], "targets": "regions",
                         "params": {"regions": {"type": "regions", "max": 2}}},
    "reorder_entries": {"label": "Alterar el orden de entrada de capas", "sources": ["stems", "midi"],
                        "targets": "tracks", "params": {"order": {"type": "trackKeys", "max": 12},
                                                        "stepSeconds": {"type": "number", "min": 2, "max": 60,
                                                                        "default": 8}}},
    "transition_without": {"label": "Una transición con y sin un elemento", "sources": ["stems", "midi"],
                           "targets": "tracks", "params": {"trackKeys": {"type": "trackKeys", "max": 4},
                                                           "time": {"type": "number", "min": 0, "max": 36000}}},
    "rebuild_section": {"label": "Reconstruir una sección progresivamente", "sources": ["stems", "midi"],
                        "targets": "tracks", "params": {"order": {"type": "trackKeys", "max": 12},
                                                        "stepSeconds": {"type": "number", "min": 2, "max": 60,
                                                                        "default": 8}}},
}

PLAYBACK = {
    "sources": {"original": "Audio original", "stems": "Audio separado (stems)", "midi": "Reconstrucción MIDI"},
    "rates": [0.5, 0.6, 0.75, 0.9, 1.0],
    "filters": ["lowpass", "highpass", "bandpass"],
    "autoplay": "Nada suena sin una acción del usuario. Una orden de reproducción del mentor prepara la escucha y "
                "solo suena si el usuario permitió la reproducción del mentor en esta sesión.",
}


class ParamError(ValueError):
    pass


def _check(name: str, rule: dict, value: Any, context: dict) -> Any:
    kind = rule["type"]
    if kind == "bool":
        if not isinstance(value, bool):
            raise ParamError(f"{name}: se espera verdadero o falso")
        return value
    if kind in ("int", "number"):
        if isinstance(value, bool) or not isinstance(value, int | float) or (kind == "int" and int(value) != value):
            raise ParamError(f"{name}: se espera un número")
        if "min" in rule and value < rule["min"] or "max" in rule and value > rule["max"]:
            raise ParamError(f"{name}: fuera de rango [{rule.get('min')}, {rule.get('max')}]")
        return int(value) if kind == "int" else float(value)
    if kind == "enum":
        if str(value) not in rule["options"]:
            raise ParamError(f"{name}: valores permitidos {rule['options']}")
        return str(value)
    if kind == "enum-list":
        if not isinstance(value, list) or any(str(v) not in rule["options"] for v in value):
            raise ParamError(f"{name}: valores permitidos {rule['options']}")
        return [str(v) for v in value]
    if kind == "string":
        if not isinstance(value, str) or len(value) > rule.get("max", 200):
            raise ParamError(f"{name}: texto demasiado largo")
        return value
    if kind in ("trackKeys", "voiceIds"):
        items = [value] if isinstance(value, str) else value
        if not isinstance(items, list) or len(items) > rule.get("max", 12) or not all(isinstance(i, str) for i in items):
            raise ParamError(f"{name}: lista de identificadores no válida")
        known = context.get("trackKeys" if kind == "trackKeys" else "voiceTracks")
        for item in items:
            track = item.split(":v")[0] if kind == "voiceIds" else item
            if known is not None and track not in known:
                raise ParamError(f"{name}: «{item[:80]}» no existe en esta canción")
        return items
    if kind == "regions":
        if not isinstance(value, list) or len(value) > rule.get("max", 8):
            raise ParamError(f"{name}: lista de regiones no válida")
        duration = context.get("duration") or 36000
        clean = []
        for item in value:
            if not (isinstance(item, list | tuple) and len(item) == 2):
                raise ParamError(f"{name}: cada región es [inicio, fin]")
            a, b = float(item[0]), float(item[1])
            if not 0 <= a < b <= duration + 1:
                raise ParamError(f"{name}: región fuera de la canción")
            clean.append([a, b])
        return clean
    raise ParamError(f"{name}: tipo desconocido")


def validate_params(schema: dict, params: dict | None, context: dict | None = None) -> dict:
    """Return clean parameters or raise ParamError. Unknown names are rejected, never passed through."""
    params = params or {}
    unknown = set(params) - set(schema)
    if unknown:
        raise ParamError(f"Parámetros no admitidos: {', '.join(sorted(unknown))[:200]}")
    return {name: _check(name, schema[name], value, context or {}) for name, value in params.items()}


def full_catalog() -> dict:
    from musiclens_engine.taxonomy import catalog as taxonomy

    from .analyzers import catalog as analyzers

    return {
        "version": CATALOG_VERSION,
        "visualizations": [{"id": key, **value} for key, value in VISUALIZATIONS.items()],
        "workspaces": [{"id": key, **value} for key, value in WORKSPACES.items()],
        "panels": PANELS,
        "splits": list(SPLITS),
        "experiments": [{"id": key, **value} for key, value in EXPERIMENT_TYPES.items()],
        "playback": PLAYBACK,
        "analyzers": analyzers(),
        "taxonomy": taxonomy(),
    }
