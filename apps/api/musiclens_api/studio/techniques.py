"""Composition techniques: the versioned registry behind Composition Insights.

A technique describes a compositional decision that can be checked in the data: which question it answers, which
analyzers it needs, the conditions a detector requires before it says anything, the counterexamples that must not
trigger it, its limits, and what to listen to, look at, try and take away. Detectors live in `insights.py`; this
module is data only, so the mentor, the interface and the manual read the same definitions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

REGISTRY_VERSION = "1"

# The five perspectives organise questions and paths; they do not replace the analyzers.
PERSPECTIVES: dict[str, dict] = {
    "horizontal": {
        "label": "Horizontal: la música como historia",
        "question": "¿Qué permanece, qué cambia y cómo se convierte una idea en una pieza?",
        "scales": ["macro (pieza)", "media (sección o frase)", "micro (patrón, nota, ataque)"],
        "visualizations": ["x-ray", "composition-story", "evolution", "motif-dna", "transition", "negative-space"],
    },
    "vertical": {
        "label": "Vertical: convivencia musical",
        "question": "¿Qué aporta cada capa y cómo conviven registros, ritmos y funciones?",
        "scales": ["mezcla", "familia", "pista", "voz"],
        "visualizations": ["relationships", "exploded", "weave", "voice-flow", "rhythm", "harmony", "frequency-habitat"],
    },
    "generative": {
        "label": "Generativa: cómo una idea produce una obra",
        "question": "¿Qué deriva de una idea anterior y cómo cambia sin perder identidad?",
        "scales": ["célula", "motivo", "frase", "patrón"],
        "visualizations": ["motif-dna", "piano-roll", "voice-flow", "evolution"],
    },
    "sonic": {
        "label": "Sonora: el timbre también compone",
        "question": "¿Cómo cambia el carácter de un material estable y cómo se distingue una capa de otra?",
        "scales": ["ataque", "envolvente", "espectro", "evolución sonora"],
        "visualizations": ["sound-lab", "frequency-habitat", "energy"],
    },
    "perceptual": {
        "label": "Perceptiva: cómo funciona la escucha",
        "question": "¿Por qué algo se oye como protagonista, sorpresa o reposo? (hipótesis, no medidas)",
        "scales": ["unidad y variedad", "figura y fondo", "expectativa y sorpresa", "tensión y resolución"],
        "visualizations": ["energy", "composition-story", "relationships"],
    },
}


@dataclass(frozen=True)
class Technique:
    id: str
    version: str
    concept: str
    perspectives: tuple[str, ...]
    dimension: str
    question: str
    analyzers: tuple[str, ...]
    conditions: str
    method: str
    counterexamples: tuple[str, ...]
    limits: tuple[str, ...]
    evidence: tuple[str, ...]
    visualizations: tuple[str, ...]
    listening: str
    questions: tuple[str, ...]
    transfer: str
    experiment: dict | None = None
    requires: tuple[str, ...] = ()  # "notes", "bars", "stems", "native"
    tags: tuple[str, ...] = field(default_factory=tuple)

    def describe(self) -> dict:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, tuple):
                data[key] = list(value)
        return data


TECHNIQUES: dict[str, Technique] = {
    t.id: t
    for t in (
        Technique(
            "timbral-development", "1", "Desarrollo mediante transformación tímbrica", ("sonic", "horizontal"),
            "sonority", "¿Cómo cambia el carácter de un patrón que no cambia de notas?",
            ("energy", "harmony", "layers"),
            "Al menos 4 ventanas seguidas con los mismos acordes y una densidad de ataques estable (±25 %), mientras el "
            "centroide espectral cambia al menos un 35 % de forma sostenida.",
            "Centroide medio por ventana de la mezcla; tendencia entre el primer y el último cuarto del tramo; "
            "control de acordes, ataques y número de capas activas.",
            ("Si entra o sale una capa en el tramo, el brillo puede venir de la capa: se plantea como pregunta.",
             "Un cambio de registro de las notas también mueve el centroide."),
            ("El centroide está relacionado con el brillo, no es la percepción exacta.",
             "En un audio mezclado no se recupera qué filtro o parámetro se usó."),
            ("acordes del tramo", "ataques por ventana", "centroide por ventana (Hz)"),
            ("sound-lab", "energy", "x-ray"), "Escucha el principio del tramo y luego el final, a igual nivel.",
            ("¿Qué cambia en el sonido si las notas son las mismas?", "¿Es un cambio gradual o de golpe?"),
            "Repite un patrón de 8 compases y haz que solo cambie el sonido: abre un filtro, cambia el ataque o añade "
            "armónicos poco a poco.",
            {"type": "brightness_filter", "params": {"type": "lowpass", "frequency": 1500}},
            tags=("timbre", "desarrollo"),
        ),
        Technique(
            "stable-harmony-motion", "1", "Movimiento con armonía estable", ("horizontal", "perceptual"), "rhythm",
            "Si los acordes no cambian, ¿qué hace avanzar la música?", ("harmony", "layers", "energy"),
            "Al menos 4 ventanas con 1 o 2 acordes distintos y un aumento medido de ataques (≥40 %) o de capas activas "
            "(≥1) entre la primera y la segunda mitad del tramo.",
            "Acorde mayoritario por ventana; ataques de la mezcla por ventana; capas activas por ventana.",
            ("Un pasaje estático sin cambios de actividad no cuenta.",
             "Una progresión que cambia en cada compás no es armonía estable aunque se repita."),
            ("Los acordes son candidatos estimados.", "Coincidir en el tiempo no demuestra que una cosa cause la otra."),
            ("acordes del tramo", "ataques por ventana", "capas activas"), ("rhythm", "energy", "harmony"),
            "Escucha el pulso o la capa que se mueve sola y luego todo el tramo.",
            ("¿Qué genera la sensación de avance?", "¿Cambia la armonía o cambia otra cosa?"),
            "Sobre un solo acorde, escribe 16 compases que evolucionen solo con ritmo, densidad y textura.",
            {"type": "keep_harmony_change_pulse", "target": "pulse"}, ("bars",), ("ritmo", "armonía"),
        ),
        Technique(
            "motif-variation", "1", "Conservación y variación de motivos", ("generative", "horizontal"), "motifs",
            "¿Cómo cambia una idea sin perder identidad?", ("motif-transformations",),
            "Un motivo con al menos 3 apariciones, de las que al menos una es literal y otra transformada.",
            "Clasificación de diferencias medidas por aparición: transposición, ritmo, intervalos, registro.",
            ("Un ostinato que se repite siempre igual es repetición, no variación: se describe como repetición.",),
            ("Los motivos se buscan en la línea más aguda de la transcripción.",),
            ("apariciones del motivo", "transformaciones por aparición"), ("motif-dna", "piano-roll"),
            "Escucha la aparición original y luego las variantes seguidas.",
            ("¿Qué se conserva en cada aparición?", "¿Qué cambia: altura, ritmo o registro?"),
            "Escribe un motivo de 4 notas y cinco variantes: transpón, cambia el ritmo, fragmenta, amplía un intervalo.",
            None, ("notes",), ("motivo",),
        ),
        Technique(
            "pattern-recontextualization", "1", "Recontextualización de un patrón", ("generative", "vertical"),
            "harmony", "¿Qué pasa cuando el mismo patrón suena sobre otra armonía?",
            ("motif-transformations", "harmony"),
            "Dos apariciones literales (misma altura y ritmo) de un motivo que suenan sobre acordes distintos.",
            "Acorde mayoritario bajo cada aparición literal del motivo.",
            ("Si la transposición sigue al acorde, no es recontextualización: es una secuencia.",),
            ("Los acordes son candidatos estimados.",),
            ("apariciones literales", "acorde bajo cada aparición"), ("motif-dna", "harmony"),
            "Escucha las dos apariciones una tras otra.",
            ("¿Suena igual la misma melodía sobre otro acorde?", "¿Qué nota cambia de función?"),
            "Toma una frase de 2 compases y ponla sobre tres acordes distintos sin cambiar sus notas.",
            None, ("notes",), ("armonía", "motivo"),
        ),
        Technique(
            "prominence-alternation", "1", "Alternancia del protagonismo", ("vertical", "perceptual"), "layers",
            "¿Cómo se reparten el protagonismo las capas?", ("layers",),
            "Dos capas melódicas que se turnan: alternancia ≥ 0,6 y solapamiento bajo en el mismo tramo.",
            "Actividad por ventana de cada capa; alternancia y complementariedad por pares.",
            ("Dos capas que suenan siempre a la vez no se turnan.",
             "Una capa que solo entra al final no alterna con nadie."),
            ("El protagonismo percibido es una hipótesis: aquí se mide quién está activo.",),
            ("actividad por ventana", "alternancia del par"), ("relationships", "weave", "x-ray"),
            "Escucha una capa, luego la otra y luego juntas.",
            ("¿Cuándo calla una, la otra responde?", "¿Cuál percibes como protagonista y por qué?"),
            "Escribe una pregunta de 1 compás y una respuesta en otro instrumento que ocupe el hueco.",
            {"type": "remove_layer", "target": "pair_first"}, ("notes",), ("capas", "diálogo"),
        ),
        Technique(
            "register-contrast", "1", "Contraste y complementariedad por registro", ("vertical",), "register",
            "¿Cómo se reparten las capas el espacio grave–agudo?", ("register", "layers"),
            "Dos capas que suenan a la vez a más de una octava de distancia (medianas) y con poco solapamiento de "
            "rango.",
            "Mediana y rango de alturas por pista; solapamiento de actividad por ventana.",
            ("Capas que nunca coinciden en el tiempo no se reparten el espacio entre sí.",),
            ("El registro sale de la transcripción; el espectro de un stem es otra lectura.",),
            ("mediana de altura por pista", "tiempo compartido"), ("relationships", "frequency-habitat"),
            "Escucha la capa grave, la aguda y las dos juntas.",
            ("¿Qué hueco deja libre cada una?", "¿Qué pasaría si estuvieran en el mismo registro?"),
            "Reparte tres capas en franjas de registro distintas y escucha la claridad.",
            {"type": "shift_register", "target": "bass", "params": {"semitones": 12}}, ("notes",), ("registro",),
        ),
        Technique(
            "rhythmic-complementarity", "1", "Complementariedad rítmica entre voces", ("vertical",), "rhythm",
            "¿Cómo encajan los ritmos de dos voces?", ("voices",),
            "Dos voces que suenan en el mismo tramo con coincidencia de ataques ≤ 0,35 e independencia rítmica "
            "≥ 0,6, medidas sobre al menos 24 ataques.",
            "Coincidencia de ataques e independencia rítmica entre pares de voces.",
            ("Con pocos ataques no se infiere nada: una coincidencia aislada no es un patrón.",),
            ("Las voces se separan por continuidad de altura sobre la transcripción.",),
            ("coincidencia de ataques", "independencia rítmica", "número de ataques"), ("voice-flow", "rhythm"),
            "Escucha las dos voces juntas durante varios compases.",
            ("¿Atacan a la vez o se reparten los tiempos?",),
            "Escribe dos patrones que no ataquen nunca a la vez y que juntos llenen la rejilla.",
            {"type": "isolate_voices", "target": "pair"}, ("notes",), ("ritmo", "voces"),
        ),
        Technique(
            "possible-masking", "1", "Posible redundancia o enmascaramiento", ("vertical", "sonic"), "register",
            "¿Comparten dos capas el mismo espacio a la vez?", ("register", "layers"),
            "Dos capas activas a la vez durante al menos 4 ventanas que comparten ≥ 60 % de su rango de alturas (o "
            "bandas espectrales fuertes si hay stems).",
            "Solapamiento de rango de alturas; actividad simultánea; candidatos espectrales por stem.",
            ("Un doblaje intencionado no es un defecto: compartir espacio puede ser la idea.",),
            ("Solapar registro o espectro no demuestra que una capa tape a otra.",),
            ("solapamiento de rango", "ventanas simultáneas"), ("relationships", "frequency-habitat"),
            "Escucha las dos capas juntas y luego cada una sola.",
            ("¿Distingues las dos? ¿Se refuerzan o se estorban?",),
            "Si quieres separarlas, prueba a mover una de registro o a cambiar su ataque.",
            {"type": "shift_register", "target": "pair_first", "params": {"semitones": 12}}, ("notes",),
            ("registro", "mezcla"),
        ),
        Technique(
            "repetition-expectation", "1", "Repetición y expectativa", ("perceptual", "horizontal"), "development",
            "¿Por qué un pequeño cambio importa después de repetir?", ("development",),
            "Una sección que vuelve (similitud ≥ 0,85 con otra anterior) con al menos un cambio medido.",
            "Similitud entre secciones; cambios medidos entre la aparición original y la vuelta.",
            ("Una vuelta idéntica es repetición: se describe, pero no como variación.",),
            ("La expectativa es una hipótesis interpretativa, no una medida.",),
            ("similitud entre secciones", "cambios entre apariciones"), ("evolution", "composition-story"),
            "Escucha la primera aparición y la vuelta.",
            ("¿Qué esperabas al volver la sección?", "¿Qué cambio te sorprendió?"),
            "Repite una sección y cambia una sola cosa la segunda vez.",
            None, (), ("forma",),
        ),
        Technique(
            "density-change", "1", "Cambios de densidad", ("horizontal", "vertical"), "layers",
            "¿Cuándo se llena o se vacía la textura?", ("layers",),
            "Un cambio de al menos 2 capas activas entre ventanas vecinas (puntual) o a lo largo de 4 ventanas "
            "(gradual).",
            "Número de capas activas por ventana.",
            ("Un silencio total se trata como contraste por silencio, no como densidad.",),
            ("Una capa activa no siempre es audible como protagonista.",),
            ("capas activas por ventana",), ("x-ray", "composition-story"),
            "Escucha antes y después del cambio.",
            ("¿Qué entra o sale?", "¿Es de golpe o poco a poco?"),
            "Planifica la densidad de tu pieza: cuántas capas en cada sección.",
            {"type": "reduce_density", "params": {"keepLayers": 2}}, (), ("textura",),
        ),
        Technique(
            "silence-contrast", "1", "Contraste por silencio", ("horizontal", "perceptual"), "negative_space",
            "¿Qué efecto tiene un silencio en medio de la pieza?", ("negative-space",),
            "Un silencio de la mezcla de al menos 0,4 s que no está al principio ni al final.",
            "Nivel RMS de la mezcla por debajo de -55 dB.",
            ("El silencio final de una pista no es un recurso compositivo.",),
            ("Un silencio con reverberación no cuenta como silencio.",),
            ("silencios de la mezcla",), ("negative-space", "composition-story"),
            "Escucha lo que viene antes del silencio y cómo vuelve la música.",
            ("¿Qué cambia después del silencio?",),
            "Antes de un cambio importante, prueba un compás de silencio.",
            None, (), ("silencio",),
        ),
        Technique(
            "entries-transitions", "1", "Entradas, salidas, anticipaciones y transiciones", ("horizontal",),
            "transitions", "¿Cómo se pasa de una idea a otra?", ("transitions",),
            "Un cambio de sección o de textura con al menos dos recursos medidos (capas que entran o salen, acorde "
            "nuevo, silencio, anticipación).",
            "Antes, durante y después de cada cambio: capas, acorde, nivel, brillo, silencio, anticipación.",
            ("Un cambio con un solo recurso se describe como evento, no como transición elaborada.",),
            ("Se observa una ventana fija de 4 s alrededor del cambio.",),
            ("capas que entran y salen", "cambio de acorde", "nivel y brillo"), ("transition", "composition-story"),
            "Escucha antes, durante y después; repite el tramo completo.",
            ("¿Cómo te avisa la música de que algo va a cambiar?",),
            "Diseña tres transiciones distintas para la misma pareja de secciones.",
            {"type": "transition_without", "target": "entering"}, (), ("transición",),
        ),
        Technique(
            "material-expansion", "1", "Expansión y reducción de material", ("generative", "horizontal"), "development",
            "¿Crece o se reduce el material de una sección a otra?", ("energy", "layers"),
            "Entre secciones consecutivas, la amplitud de registro cambia al menos 7 semitonos y la densidad de "
            "notas en el mismo sentido.",
            "Amplitud de registro y notas por segundo por sección.",
            ("Un cambio de una sola medida se describe como cambio de densidad o de registro.",),
            ("Las medidas se toman de la transcripción.",),
            ("amplitud de registro por sección", "notas por segundo"), ("evolution", "energy"),
            "Escucha el final de una sección y el principio de la siguiente.",
            ("¿El material se abre o se concentra?",),
            "Haz que una sección use el doble de registro que la anterior, o la mitad.",
            None, ("notes",), ("desarrollo",),
        ),
        Technique(
            "scene-continuity", "1", "Continuidad entre escenas", ("horizontal",), "native",
            "¿Qué hilo une las escenas de tu pieza?", ("scene-architecture",),
            "Escenas consecutivas que comparten al menos una capa activa mientras otras entran o salen.",
            "Capas activas configuradas en cada escena (dato de SynthMate).",
            ("Escenas idénticas no tienen transición: es repetición.",),
            ("Es lo configurado en SynthMate; lo que sonó puede diferir si no se tocó la escena.",),
            ("capas activas por escena",), ("scene-architecture", "composition-blueprint"),
            "Escucha las dos escenas en SynthMate (si diste permiso).",
            ("¿Qué capa hace de hilo entre escenas?",),
            "Elige una capa que atraviese toda la pieza y cambia lo que la rodea.",
            None, ("native",), ("forma", "escenas"),
        ),
    )
}


def catalog() -> dict:
    return {
        "version": REGISTRY_VERSION,
        "perspectives": [{"id": key, **value} for key, value in PERSPECTIVES.items()],
        "techniques": [t.describe() for t in TECHNIQUES.values()],
    }


def find(text: str) -> list[dict]:
    """Techniques whose concept, question, tags or id contain every word of `text` (case-insensitive)."""
    words = [w for w in text.lower().split() if len(w) > 2]
    found = []
    for technique in TECHNIQUES.values():
        haystack = " ".join([technique.id, technique.concept, technique.question, *technique.tags]).lower()
        if all(word in haystack for word in words):
            found.append(technique.describe())
    return found
