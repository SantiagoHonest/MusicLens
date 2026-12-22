# Propuesta de diseño integrada

Prototipo interactivo con datos reales de «20:17»: [docs/design/prototype/index.html](../design/prototype/index.html)
(ábrelo en el navegador; capturas en `docs/design/prototype/shots/`). Referencias:
[docs/design/references/](../design/references/).

## 1. Arquitectura de información

Navegación por intenciones, con texto (no iconos):

| Intención | Pregunta | Contenido | Reutiliza |
|---|---|---|---|
| **Composición** (predeterminada) | ¿Cómo está construida y cómo evoluciona? | Mapa de composición, regiones, apariciones, comparación entre regiones | Story, development, evolution |
| **Voces** | ¿Cómo conviven los elementos? | Registro, actividad, complementariedad, figura/fondo, movimiento entre dos voces, carácter sonoro | layers, register, voices, relationships, sonority |
| **Lenguaje musical** | ¿Con qué material está hecha? | Territorio tonal, mapa armónico, ideas melódicas, comparación de motivos | harmony, motifs, key-check |
| **Escucha y aprendizaje** | ¿Qué debo escuchar? | Escucha comentada, escenas, itinerarios, cuaderno, ejercicios, SynthMate | companion, learning, notebook, connect |
| **Laboratorio** | Quiero investigar algo concreto | Los 24 labs, el arreglo clásico, el piano roll, evidencias, investigaciones e hipótesis | Todo lo existente |

El inspector musical y el transporte son compartidos. El mentor sigue en su panel lateral, plegable.

## 2. Granularidad

| Nivel | Qué se ve | Componente |
|---|---|---|
| 1 Composición | Regiones, elementos como bloques, ideas, energía | `CompositionMap` |
| 2 Región | Elementos activos, qué permanece, aparece, desaparece o cambia | `CompositionMap` con zoom + `RegionSummary` |
| 3 Frase o motivo | Contorno, ritmo, apariciones y variantes | `MotifContour`, `ComparisonView` |
| 4 Notas y sonido | Piano roll, intervalos, envolventes | `PianoRoll` y `SoundLab` existentes |
| 5 Evidencia | Fuentes, etiquetas originales, métricas, limitaciones | `EvidenceDisclosure` + labs |

- **Zoom temporal y profundidad semántica son ejes distintos.** El zoom cambia la región visible. La profundidad la
  elige el usuario desde el inspector («Profundizar →»).
- **Una sola instantánea de contexto** (`ExplorationContext`): proyecto, vista, nivel, región, selección,
  posición, fuente, mezcla, bucle, velocidad y escena. Viaja en la URL (`?r=…&el=…&lvl=…`) para que el botón «Atrás»
  funcione. «Volver al contexto anterior» restaura la instantánea.

## 3. Gramática visual

| Signo | Significado | Origen del dato |
|---|---|---|
| Bloque relleno | Presencia detectada | Regiones de actividad del elemento |
| Bloque discontinuo y translúcido | Hipótesis: identidad o presencia incierta | Elemento con certeza `hypothesis` |
| Fondo de fila vacío | Sin actividad detectada (**no** silencio confirmado) | — |
| Rayado diagonal | Región desconocida o sin análisis | Etapa `degraded` o `skipped` |
| Letra A · B · B′ | Identidad de idea (forma), independiente del instrumento | Similitud de secciones y motivos |
| Nombre en cursiva de la región | Interpretación candidata | Siempre con el chip «interpretación» |
| Perfil de área | Energía compuesta o actividad (estimación) | analizador `energy` |
| Contorno de línea | Contorno melódico de la línea superior real | Notas del elemento |
| Marcas cortas regulares | Patrón rítmico (solo con pulso fiable) | Ritmo |
| Marca vertical breve | Acontecimiento puntual (entrada, acento, transición) | Story filtrada |
| Marcador ◆ con etiqueta | Transformación candidata | Comparación de apariciones |

Estados de conocimiento (chips con forma, no solo color): **medición** (borde continuo), **detección**,
**interpretación** (discontinuo), **hipótesis** (punteado), **confirmado por ti** y **desconocido**. Sin porcentajes
de confianza no calibrados.

Color: un color por **elemento**, estable en todas las vistas, que parte de su familia (`--family-*`). Se mantienen
los dos temas, oscuro y claro.

## 4. Modelo semántico

```
Fuente sonora (original, stem, pista nativa)    → audio que se puede escuchar
Representación (transcripción, stem estimado)   → evidencia; pertenece a una fuente
Elemento compositivo                            → lo que ves en el mapa: agrupa representaciones
   ├─ función (por región, con estado de conocimiento)
   ├─ nombre (neutral por defecto: «Elemento grave», «Voz grave‑media sin identificar»)
   └─ apariciones (regiones de presencia)
Idea musical (motivo, patrón, progresión)       → puede aparecer en varios elementos
Aparición → Transformación (entre dos apariciones, con dimensión y estado)
Región compositiva (agrupa secciones) · Acontecimiento · Relación
```

- **Analizador `elements`** (nuevo, determinista, cacheado como los demás) que propone agrupaciones con indicios
  medidos: solapamiento temporal, coincidencia de notas (onset ±50 ms, altura igual u octava), registro, procedencia
  (`stem:X` + `mix:*` con la misma etiqueta) y presencia (las fuentes `silent` se ocultan).
- **Reglas conservadoras:** se agrupa automáticamente solo si la coincidencia de notas supera un umbral alto. Si no,
  se propone y se marca como hipótesis. Nunca se fusiona por similitud sola.
- **Refinamiento** como overlay: `element.rename`, `element.setFunction`, `element.group`, `element.split`,
  `element.hide`, `element.confirm` y `element.restore`. Sobrevive a un reanálisis y el original no cambia.
- Las **etiquetas originales** de los analizadores solo aparecen en el nivel 5.

## 5. Reproducción contextual

`usePlaybackFocus` (composable sobre `player`, sin otro motor):

- `listen(target, { mode: 'once' | 'loop' | 'context' })` → prepara región, fuente y mezcla, guarda la instantánea y
  reproduce. El `target` puede ser un elemento, una aparición, una región, un motivo o una comparación.
- **Acciones válidas según los datos.** Hay stem: «Escuchar esta fuente». Solo hay transcripción: «Reconstrucción
  MIDI», con esa etiqueta. Nada aislable: solo «En contexto (mezcla)».
- «Volver al contexto anterior» aparece en el transporte mientras dure la escucha enfocada.
- Seleccionar nunca detiene ni cambia la reproducción.

## 6. Aprendizaje, escucha y mentor

- Las escenas (`AnalysisPresentation` extendida) se dibujan **sobre el mapa**: foco de región, atenuación del resto y
  una tarjeta debajo que no tapa los datos. Las cifras de las escenas se calculan, nunca se escriben a mano. El
  prototipo lo demostró: el texto que escribí a mano («el grave reaparece con frecuencia») contradecía la medición
  (3 apariciones en B″ frente a 4 en B′).
- La escucha comentada usa el mismo mapa con cabezal, marcas de comentarios y una tarjeta de anticipación («en 6 s»).
- MCP: no habrá una herramienta por cada acción. Se amplían `present_analysis` y `get_workspace_state` y se añaden
  lecturas semánticas: `get_elements`, `get_ideas` y `compare_appearances` (o parámetros en herramientas existentes,
  a decidir en la fase 7).

## 7. Decisiones técnicas

- **Mapa en SVG/DOM, no Canvas.** En el nivel 1 hay menos de 300 nodos, y así se ganan accesibilidad (foco y
  etiquetas) y clics sin hit-testing. Canvas sigue para el piano roll, el espectrograma y los labs densos. Esto matiza
  una convención de CLAUDE.md, que actualizaré.
- Vue 3 + Pinia + TS, como el resto del frontend. Nueva carpeta `src/composition/` (mapa, gramática e inspector) y
  store `exploration` (contexto y granularidad).
- Las regiones compositivas se calculan en el servidor (`studio/regions.py`): agrupan secciones consecutivas
  similares y marcan las largas como «sin subdivisión fiable».

## 8. Orden de implementación

| Fase | Entrega verificable |
|---|---|
| 2 · Flujo vertical | Abrir «20:17» → mapa con elementos (subconjunto conservador) → seleccionar → escuchar una aparición → profundizar hasta las notas → volver |
| 3 · Semántica | Analizador `elements` + overlay + nivel 5 de evidencia |
| 4 · Horizontal | Regiones, ideas, zoom, comparación entre regiones, Story filtrada |
| 5 · Vertical | Registro, actividad, complementariedad, escucha A/B |
| 6 · Lenguaje y sonido | Territorio tonal, mapa armónico, motivos, comparación sonora |
| 7 · Aprendizaje y MCP | Escenas sobre el mapa, escucha comentada, herramientas y guía del mentor |
| 8 · Laboratorio | Cabecera común, filtros y conexión ida y vuelta con los fenómenos |
| 9 · Consolidación | Pruebas, accesibilidad, documentación y validación A–E |
