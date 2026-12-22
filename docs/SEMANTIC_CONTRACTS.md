# Contratos semánticos

La capa semántica traduce los datos técnicos (pistas, stems, transcripciones) a la lectura que ve el usuario y que lee
el mentor: **elementos**, **regiones**, **ideas** y **acontecimientos**. Es una lectura derivada. El análisis original
no cambia, y las correcciones del usuario se aplican encima, en un overlay.

- Motor puro: `packages/music-engine/musiclens_engine/semantic/` (`elements`, `evidence`, `regions`, `ideas`, `events`,
  `compare`, `vertical`, `sound`, `language`).
- API: analizadores `composition*` en `apps/api/musiclens_api/studio/composition.py`, cacheados por ejecución,
  versión, parámetros y huella de correcciones.
- Tipos web: `apps/web/src/composition/types.ts`.

## Vocabulario

| Término | Qué es | Qué no es |
|---|---|---|
| Pista / representación | Un dato técnico: stem, programa de una transcripción, pista MIDI o capa nativa. | Un elemento musical. |
| Elemento | Material musical con identidad propia, que puede tener varias representaciones. | Un instrumento seguro: el instrumento es un candidato con el acuerdo de los modelos. |
| Voz | Una línea dentro de un elemento (`studio/voices.py`). | Un elemento aparte. |
| Función | Una estimación (bajo, melodía, acompañamiento…) con confianza y razones. | Una identidad. |
| Región | Un tramo de la forma (A, B, A′…) con sus elementos activos. | Una sección del análisis 1:1: las variantes se agrupan. |
| Idea | Un motivo recurrente sin duplicados técnicos y con sus apariciones reales. | Una detección por modelo. |
| Acontecimiento | Una entrada, retirada, regreso, acento, inicio de región, silencio o pico. | Un fenómeno inventado: todos salen de la actividad medida. |

## Agrupación (conservadora)

Que las notas coincidan no basta para decir que es el mismo material. `classify_pair` distingue:

- `duplicate-representation`: dos escrituras del mismo material, coincidencia nota a nota alta en ambos sentidos y
  actividad compartida. **Se agrupan.**
- `probable-duplicate`: coincidencia parcial con el mismo instrumento según otro modelo. Se agrupan **de forma
  provisional** y el usuario puede confirmar o separar.
- `unison-doubling`, `octave-doubling`, `shared-material`: relación musical entre fuentes reales. **No se agrupan.**
- `possible-leakage`, `contained-in-mixed`: fuga del separador o notas contenidas en una fuente mezclada. Solo se
  **sugiere** unir.
- «Otros» y las transcripciones de la mezcla (`scope: mixed`) nunca se funden con una coincidencia parcial ni sirven de
  puente entre dos instrumentos.
- La percusión nunca se agrupa con material de altura.

La tolerancia de ataque es adaptativa (`onset_tolerance`, 30–80 ms) y absorbe el desfase sistemático entre modelos. Se
validó con casos sintéticos (`tests/test_semantic.py`) y con «20:17», no se supuso.

Certeza por elemento: `native` (dato del proyecto), `exact` (MIDI), `detected`, `hypothesis` (transcripción de mezcla
escasa o posible fuga), `confirmed` (corrección del usuario). El nombre es nativo cuando existe. Si no, es neutral y
describe el registro o la textura («Figura de registro medio · posible piano»), nunca un instrumento afirmado.

## Correcciones

Tipos: `element.rename`, `element.visibility`, `element.confirm`, `element.function`, `element.split` y
`element.group`. Cada corrección apunta a `{anchor, keys}`. Tras un reanálisis se aplica si el elemento conserva el
ancla y al menos la mitad de las representaciones originales (`_matches`). Si no se cumple, aparece en `conflicts` y
**nunca se aplica a otro material**. Todas se pueden deshacer con el historial común (⌘Z).

## Analizadores

| Id | Parámetros | Devuelve |
|---|---|---|
| `composition` | — | `elements`, `relations`, `suggestions`, `regions`, `ideas`, `events`, `meter`, `energy`, `conflicts`, `axis` |
| `composition-compare` | `aStart aEnd bStart bEnd` | Por elemento: `stays`, `transforms`, `appears`, `returns`, `disappears` o `undetermined`, con los cambios medidos |
| `composition-vertical` | `start end` | Registro, actividad, densidad y polifonía por elemento; pares (juntos, turnos, relevo, relación de registro, movimiento); figura y fondo como interpretación |
| `composition-sound` | región A, región B y elemento | Fuente usada (audio propio o mezcla), medidas, cambios por umbral, veredicto y límites |
| `composition-language` | `start end` y elemento | Territorio tonal por recuento, duración, acento y final de frase; tonalidad por región; bloques armónicos; ideas con sus notas reales |

Reglas que fijan las pruebas:

- **Métrica:** `stable`, `variable`, `uncertain` o `none`. Sin métrica estable, el eje es el tiempo, no los compases.
- **Acontecimientos:** la ausencia significativa crece con la duración (`max(8 s, 3 %)`). Si un elemento entra y sale
  con mucha frecuencia, es textura y sus huecos son menores. Los acentos breves se conservan como `accent`.
- **Comparación:** sin notas, el resultado es `undetermined`, nunca «permanece». Que los descriptores no cambien no
  significa que no haya transformación («no lo descarta»).
- **Sonido:** si un lado está por debajo de −60 dB, el resultado es indeterminado. El resultado dice qué fuente se
  midió: mezcla, stem o elemento.
- **Armonía:** los bloques nunca se unen a través de `N` ni de huecos.
- **Ideas:** se leen en la representación que las detectó (`detectedBy`), y las repeticiones reales no se pierden al
  quitar duplicados.
- **Pistas sin actividad medida (MIDI):** las apariciones se derivan de sus notas.

## Casos de validación

| Caso | Dónde | Estado |
|---|---|---|
| A · SynthMate nativo | `apps/api/tests/test_connect.py::test_native_composition_keeps_layers_as_elements` | Fixture conforme al contrato. Falta un proyecto real ([procedimiento](SYNTHMATE_VALIDATION.md)) |
| B · Piano polifónico | `tests/test_semantic_cases.py` | Sintético: un elemento con varias voces |
| C · «20:17» | Instancia aparte sobre una copia de los datos | Real, verificado a mano (ver `docs/redesign/PROGRESS.md`) |
| D · Electrónica evolutiva | `tests/test_semantic_cases.py` y la grabación de 7:07 sin identificar | Sintético más una lectura real |
| E · Mezcla compleja | `tests/test_semantic.py` | Sintético: unísono, octava, fuga, «Otros» parcial |
| Límite | `tests/test_semantic_cases.py`, `test_composition.py` | Sin stems, sin motivos, silencio, atonal, nombres contradictorios, reanálisis |
