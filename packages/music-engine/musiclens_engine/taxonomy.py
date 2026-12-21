"""Musical functions (what a layer does) and colour families (how the interface groups them).

An instrument, a track, a voice and a function are different things: a track can hold several voices and a voice
can change function over time. This module only names the functions; `functions.py` estimates them.
"""

from __future__ import annotations

# Colour families. The interface maps each one to a token (--family-<id>) the user can reassign.
FAMILIES: dict[str, str] = {
    "bass": "Bajo",
    "harmony": "Armonía",
    "pulse": "Pulso",
    "melody": "Melodía",
    "counterpoint": "Contrapunto",
    "percussion": "Percusión",
    "texture": "Texturas",
    "voice": "Voz",
    "unclassified": "Sin clasificar",
}

# id -> (label, family, short description). Compatible with SynthMate's composition principles.
FUNCTIONS: dict[str, tuple[str, str, str]] = {
    "foundation": ("Base o fundamento", "harmony", "Sostiene la armonía de forma continua y da suelo a la pieza."),
    "bass": ("Bajo", "bass", "Línea grave que define la raíz o la inversión de la armonía."),
    "pad": ("Colchón armónico", "harmony", "Notas largas y sostenidas que rellenan el espacio armónico."),
    "pulse": ("Pulso", "pulse", "Ataques regulares que marcan el tiempo y dan movimiento."),
    "ostinato": ("Ostinato", "pulse", "Figura corta que se repite casi igual durante mucho tiempo."),
    "lead": ("Melodía principal", "melody", "La línea que más llama la atención: se canta o se recuerda."),
    "countermelody": ("Contramelodía", "counterpoint", "Segunda línea melódica que responde a la principal."),
    "counterpoint": ("Contrapunto", "counterpoint", "Línea independiente en ritmo y dirección que convive con otra."),
    "sparkle": ("Destellos", "texture", "Apariciones breves y agudas que dan brillo puntual."),
    "texture": ("Textura", "texture", "Sonido continuo o difuso más tímbrico que melódico."),
    "percussion": ("Percusión", "percussion", "Golpes sin altura definida que organizan el ritmo."),
    "tension": ("Tensión", "harmony", "Roces o disonancias sostenidas que piden resolución."),
    "transition": ("Transición", "texture", "Elemento que aparece sobre todo en los cambios de sección."),
    "accent": ("Acento", "percussion", "Golpes aislados que subrayan momentos concretos."),
    "structural_silence": ("Silencio estructural", "unclassified", "Ausencia deliberada que organiza la forma."),
}

# Roles stored by earlier analyses (roles.py) and the function each one becomes.
LEGACY_ROLES: dict[str, str] = {
    "base": "bass",
    "colchon": "pad",
    "pulso": "pulse",
    "melodia": "lead",
    "destellos": "sparkle",
    "tension": "tension",
    "teclas": "foundation",
    "ritmo": "percussion",
}

# Instruments whose family is known even when no function could be estimated.
INSTRUMENT_FAMILIES: dict[str, str] = {
    "bass": "bass",
    "drums": "percussion",
    "vocals": "voice",
    "voice": "voice",
    "piano": "harmony",
    "guitar": "harmony",
}


def family_of(function_id: str | None) -> str:
    return FUNCTIONS[function_id][1] if function_id in FUNCTIONS else "unclassified"


def catalog() -> dict:
    """Taxonomy as plain data for the API, MCP resources and the interface."""
    return {
        "version": "1",
        "families": [{"id": key, "label": label} for key, label in FAMILIES.items()],
        "functions": [
            {"id": key, "label": label, "family": family, "description": description}
            for key, (label, family, description) in FUNCTIONS.items()
        ],
        "note": "Las funciones son estimaciones con reglas explicables, no certezas. El usuario puede corregirlas.",
    }
