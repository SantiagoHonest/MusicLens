# MusicLens Studio — progreso de implementación

Evolución hacia «Interactive Music Reverse Engineering Studio» (especificación v2 pegada por el usuario el
2026-12-21; secciones 0–22). Este archivo permite retomar el trabajo sin perder decisiones.

Forma de trabajo acordada: ejecutar las fases de corrido y pasar a la siguiente solo después de verificar
(`make test` + pruebas propias). Commits locales por fase en la rama `studio-v2` (autorizados por el usuario); nunca push.

## Decisiones

| # | Decisión | Motivo |
|---|---|---|
| D1 | Se mantiene el bus SSE + POST de ack y se amplía (versión, estado, cancelación, timeout, registro de comandos, reconexión) en lugar de WebSocket. | Ya probado; mismas garantías (ack, caducidad, app cerrada) sin otra pila. |
| D2 | Las 15 funciones musicales pertenecen a 9 familias de color (bajo, armonía, pulso, melodía, contrapunto, percusión, textura, voz, sin clasificar). Los 8 roles antiguos se mapean. Color reasignable por el usuario. | Coherencia de color en toda la app sin 15 colores difíciles de distinguir. |
| D3 | Tema oscuro por defecto (paleta de la spec); el claro queda como secundario con los mismos tokens semánticos. | Spec 3.1. |
| D4 | El mentor local (Ollama) se conserva, configurable: preferencia `mentorEnabled` para activarlo o desactivarlo; desactivado, el panel desaparece y la API lo rechaza. | Petición del usuario. |
| D5 | Sin D3: escalas y dibujo propios en canvas y SVG. | Evitar dependencias innecesarias (spec 15). |
| D6 | Analizadores derivados (voces, registro, sonoridad, energía/tensión, transiciones, espacio negativo, capas, anatomía, desarrollo) se ejecutan a demanda sobre los datos ya guardados, con caché por run, versión, parámetros y versión del overlay de correcciones. El pipeline pesado no cambia. | Las correcciones invalidan solo los derivados; los modelos no se repiten. |
| D7 | Catálogo único (visualizaciones, layouts, tipos de experimento, rutas pedagógicas, taxonomía) en Python; la API lo expone y el frontend lo consume. Las presentaciones se validan contra ese catálogo en el servidor y otra vez en el cliente. | Una sola fuente de verdad; la IA no puede pedir componentes que no existen ni ejecutar código. |
| D8 | Reproducción ordenada por el mentor: nunca suena sin permiso. Si el usuario no ha activado «Permitir que el mentor reproduzca» en esta sesión, el comando prepara la escucha y muestra un botón; el ack lo dice (`played: false`). | Spec 10.4 y 14; política de autoplay. |
| D9 | Shell persistente: la biblioteca, los ejercicios y los ajustes se abren dentro del shell; las herramientas del rail son layouts del workspace central. | Spec 4: comportarse como un DAW. |
| D10 | Tipografía: Inter y JetBrains Mono como paquetes locales (@fontsource) si se pueden instalar; si no, pila del sistema. | Sin CDN ni telemetría. |

## Lista de requisitos (spec v2) y estado

Leyenda: ☐ pendiente · ◐ en curso · ☑ hecho y verificado · ✕ inviable (ver nota)

### Fase 1–2. Auditoría, dominio y contratos
- ☑ Auditoría (este archivo, sección «Punto de partida»)
- ☑ Taxonomía de funciones (15) + familias de color + mapeo de roles antiguos
- ☑ Entidades: MusicalVoice, Finding (fuente, método, región, evidencia, calidad, confianza cualitativa, tipo), Experiment, LearningSession/Step, Presentation, WorkspaceLayout
- ☑ Migración Alembic 0002 (findings, presentations, experiments, learning_sessions, analysis_cache)

### Fase 3–4. Shell, design system, transporte y selección
- ☑ Tokens nuevos (paleta, tipografía, radios 4–8, animaciones 120–240 ms, movimiento reducido)
- ☑ Shell: barra superior, transporte global, rail de herramientas, panel izquierdo, workspace central, inspector, timeline global inferior
- ☑ Layouts declarativos (overview, arrangement, deep, compare, sound, experiment, learning) persistentes; división horizontal/vertical
- ☑ Stores: project/song, analysis, selection, transport, mix, workspace, visualizations, experiments, learning, mcp

### Fase 5. Analizadores
- ☑ Registro con contrato (id, dimensión, pregunta, entradas, dependencias, algoritmo, parámetros, salidas, limitaciones, visualizaciones, versión)
- ☑ anatomy, layers, voices, harmony+, rhythm+, motifs+, sonority, register, energy, tension, transitions, negative-space, development

### Fase 6–7. Visualizaciones y laboratorios
- ☑ Registro de visualizaciones
- ☑ X-Ray, Exploded View, Musical Weave, Harmonic Atlas, Voice Flow, Rhythm Microscope, Motif DNA, Sound Lab, Frequency Habitat, Evolution Lab, Transition Microscope, Energy Landscape, Negative Space

### Fase 8. Experimentos
- ☑ Tipos, transformaciones puras, fuentes de reproducción, undo/redo/reset, snapshots

### Fase 9. Pedagogía
- ☑ Rutas A–J declarativas, sesiones, Learning Notebook

### Fase 10–11. Escenas y MCP
- ☑ AnalysisPresentation + validate/preview/save/restore/present
- ☑ Scene Orchestrator (aplicar, pausar, restaurar, guardar, repetir, deshacer; secuencias cancelables)
- ☑ Herramientas MCP 10.1–10.6, recursos 10.7, prompts

### Fase 12–15. Persistencia, pruebas, revisión visual, documentación
- ☑ Restauración del workspace por proyecto (paneles, foco, escena actual, pestaña); las rutas sin terminar se reanudan
- ◐ Tests por dimensión con verdad conocida (17 motor + 20 analizadores + 27 rutas); fixtures nuevos pendientes
- ☑ Pruebas MCP (descubrimiento, comandos, ack, ventana muda, escena inválida, sin ventana)
- ☑ Playwright: los 14 workspaces con análisis reales sin errores + escena por el bus aplicada y restaurada, con capturas
- ☐ Documentación

## Spec v3 — SynthMate Native Intelligence (recibida 2026-12-21, tras la v2)

Contrato: la fuente de verdad son los tipos de `SynthMate/packages/connect/src/` (protocol.ts, snapshot-types.ts,
manifest-types.ts, envelope.ts, ticks.ts), escritos en paralelo en SynthMate. `integration/musiclens-connect/schemas/`
y `examples/` están **vacíos**: la validación cruzada con JSON Schema queda pendiente hasta que existan. MusicLens no
modifica SynthMate. Puntos clave del contrato: PPQ de cable 960 (motor 480), permisos `read.structure`,
`capture.events`, `capture.audio`, `control.playback`, `experiment.temporary`, `apply.changes` (por defecto los dos
primeros), perfiles `symbolic|standard|deep`, modos `snapshot|live|capture`, estados de comando
`accepted|running|done|rejected|failed|cancelled|timeout`, `extensions.synthmate` para lo específico.

Lista (secuencia §25):
- [ ] V3-1 Auditoría y validación del contrato (Pydantic espejo + fixtures propios; schemas pendientes)
- [ ] V3-2 Gateway `/api/connect/v1/*` + WS, pairing con código, tokens de sesión, permisos, límites, revocación
- [ ] V3-3 Adaptador nativo snapshot → modelo unificado (proyecto sin duplicar, revisiones, datos originales)
- [ ] V3-4 Persistencia: eventos (dedupe/orden/gaps), assets WAV (sha256, sin rutas del cliente), revisiones
- [ ] V3-5 Sincronización temporal (tempo map, ticks↔segundos, modos follow/independent/historical/experiment)
- [ ] V3-6 Procedencia en datos y hallazgos (8 tipos)
- [ ] V3-7 Planificador de análisis por capacidades (sin separar/transcribir/estimar BPM si hay datos nativos)
- [ ] V3-8 Analizadores nativos: layer-ecology, loop-evolution, scene-architecture, synth-patch, composition-history,
      reference-bridge
- [ ] V3-9 Live Studio (barra de conexión, timeline vivo, panel de capas, inspector, 6 modos de observación)
- [ ] V3-10 Labs: Composition Blueprint, Layer Ecology, Loop Evolution, Scene Architecture, Synth Anatomy,
      Composition History, Reference Bridge; ampliar labs existentes con datos nativos
- [ ] V3-11 MCP: ~42 herramientas nativas (§15), recursos (manifiesto, protocolo, capacidades), 8 prompts
- [ ] V3-12 Remote Command Gateway (17 comandos, validación, confirmación real, estados, cancelación)
- [ ] V3-13 Experimentos nativos (15 tipos, hipótesis/variables), commit solo con autorización en SynthMate
- [ ] V3-14 Rutas pedagógicas nativas 1–10 y perfil de mentor SynthMate
- [ ] V3-15 Notebook ampliado (revisión, reflexión, biblioteca de técnicas)
- [ ] V3-16 Pruebas de contrato TS↔Python, integración, e2e; aceptación §24 requiere ambas apps reales
- [ ] V3-17 Biblioteca diferenciada por fuente, UI de procedencia, docs

## Punto de partida (auditoría, 2026-12-21)

- Unas 21.600 líneas. `make test` en verde: 96 pytest (4 necesitan ejecutarse fuera del sandbox por puertos), 13 vitest.
- Pipeline: decode → features → beats (Beat This!/librosa) → separation (Demucs) → transcription (Basic Pitch/YourMT3+) →
  harmony → structure → motifs → summary. Artefactos JSON por run; notas y pistas en filas.
- Features de la mezcla guardadas en `cache/<sha>/features.npz` (rms_db, onset, centroid, flux, chroma, band_low/mid/high).
  Los stems son WAV en caché; no hay features por stem.
- Frontend: 4 páginas (biblioteca, workspace, ejercicios, ajustes), stores `song`, `player`, `workspace`, `library`.
  Motor de audio con segmentos sobre un reloj; síntesis MIDI por osciladores.
- MCP: 19 herramientas en `tools.py` compartidas con el mentor; bus de interfaz `services/ui_bus.py` (SSE + ack 4 s).

## Registro de avances

- 2026-12-21 · Backend v2 (commit 9a82af0): taxonomía, 13 analizadores, catálogo, presentaciones, rutas, store, 108 tools MCP.
- 2026-12-21 · Frontend v2: tokens oscuros (Inter / JetBrains Mono locales), raíl de workspaces, LabHost con paneles
  declarativos, 13 laboratorios + piano roll sobre `/analyses`, inspector con pestañas (elemento, escena, experimento,
  ruta, cuaderno, estudio, mentor), orquestador de escenas con pila de restauración, secuenciador de escucha cancelable,
  motor de experimentos puro (transforms + plan, A/B, undo/redo/reset), filtro maestro y sustitución de notas en el
  motor de audio, bridge v2 con acks reales, mentor local activable, permiso de reproducción del mentor.
  Corregido en la revisión: `structuredClone` sobre proxies, espectrograma transpuesto, ostinato que tapaba la función
  principal (ahora secundaria salvo en pulsos). Verificado: ruff, 162 pytest, vue-tsc, eslint, 27 vitest, 6 e2e.

## Limitaciones conocidas

- La escucha de voces dentro de una pista polifónica suena por pista entera (el motor no aísla voces internas).
- `audition.notes` (notas sueltas sin región) no está implementado en la ventana: responde `failed` con el motivo.
- La comparación A/B de un experimento MIDI alterna a mano (A/B); la secuencia automática A→B solo existe para
  experimentos por pasos.
