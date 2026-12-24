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

Contrato: los JSON Schema de `SynthMate/integration/musiclens-connect/schemas/` copiados en
`apps/api/musiclens_api/connect/schemas/` (`scripts/sync_connect_contract.py`, CONTRACT.sha256) y sus 20 ejemplos como
fixtures. MusicLens no modifica SynthMate: el cross-check importa su cliente real en solo lectura.

Lista (secuencia §25):
- [x] V3-1 Contrato validado con JSON Schema (Draft 7 + registry); los 20 ejemplos de SynthMate validan
- [x] V3-2 Gateway `/api/connect/v1/*` + WS, pairing con código de un uso, tokens con hash, permisos, límites, revocación
- [x] V3-3 Adaptador nativo: un proyecto por `projectId`, revisiones deduplicadas, snapshot original guardado
- [x] V3-4 Eventos (dedupe, orden, huecos → resync), assets WAV (sha256, nombres propios, solo lectura), revisiones
- [x] V3-5 Tempo map ticks↔segundos a PPQ 960; posición extrapolada en el Live Studio
- [x] V3-6 Procedencia en datos y hallazgos (8 tipos) con `ProvenanceBadge`
- [x] V3-7 Pipeline nativo: sin separación, transcripción ni estimación de pulso
- [x] V3-8 Seis analizadores nativos (dimensión `native`)
- [x] V3-9 Live Studio: barra de conexión, capas en vivo, 6 modos (workspaces `live*`, solo para proyectos SynthMate)
- [x] V3-10 Siete labs nativos; funciones configuradas como hechos (`basis: native`) en los labs existentes
- [~] V3-11 MCP: 21 herramientas Connect + 8 prompts + recursos (protocolo, procedencia, guía del mentor). Las ~42 de §15
      se cubren en parte con `analyze_dimension` y las genéricas; no hay una herramienta por cada una
- [x] V3-12 Comandos del manifiesto con confirmación real (executed solo con `done` de SynthMate), timeout, cancelación
- [~] V3-13 Experimentos nativos: 9 tipos `sm_*` con hipótesis y variables (no 15); commit siempre confirmado en SynthMate
- [x] V3-14 Rutas N1–N10 y perfil de mentor SynthMate
- [x] V3-15 Cuaderno con biblioteca de técnicas (agrupa por concepto entre canciones)
- [x] V3-16 Pruebas: 41 de contrato/gateway, cross-check con el cliente real (10/10), vitest de live y store, e2e Live Studio
- [x] V3-17 Biblioteca con insignia de SynthMate y revisión, UI de procedencia, docs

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

- 2026-12-21 · Spec v3 (commits 067bbe4, 8142480, 587ee0a y siguientes): gateway Connect, adaptador nativo, analizadores
  y labs nativos, Live Studio, experimentos nativos, rutas N1–N10, biblioteca de técnicas. Corregido: historia con una
  sola revisión (ahora estado vacío con limitación, no error) y carrera de migraciones entre API y worker al arrancar con
  una base nueva (bloqueo de fichero). Verificado: ruff, 209 pytest, vue-tsc, eslint, 32 vitest, 7 e2e, cross-check 10/10.

- 2026-12-21 · Revisión tras probar Ajustes: las claves de permiso con punto (`read.structure`) se leían como rutas de
  vue-i18n y salían sin traducir; auditoría de todas las claves dinámicas contra el catálogo (parámetros, opciones,
  estados y fuentes que faltaban). Orígenes de confianza para SynthMate publicado en https, con aviso de intentos
  rechazados. Ajustes se refresca cada 5 s. E2E que falla si aparece una clave i18n sin traducir.

- 2026-12-24 · Auditoría UI/UX y bugs (capturas reales a 1440, 1024 y 390). Corregido: «(None)» en el texto de pulso
  (analizador `composition` v5); temporizador de «Alternar A/B» que seguía vivo al cerrar el panel o cambiar regiones;
  nombre de región unificado en `composition/labels.ts` (antes «A·2» y «A′» a la vez); Voces pasa al modo overview
  (transporte abajo como Composición y Lenguaje); chevron en todos los `<details>` y límites vacíos ocultos; pestañas
  en una línea; estado vacío del piano roll sin pistas con notas; plurales («1 canciones»); textos fijos de Composición
  a i18n; botón Studio con contador y descripción, colores y radios desde tokens. Pendiente: `StudioInbox.vue` sigue
  con textos fijos y estilo compacto, merece una refactorización propia.

## Limitaciones conocidas

- `state.patch` no se aplica: MusicLens pide un snapshot nuevo (resync), que es correcto pero más pesado.
- Si un re-análisis nativo falla, `audio_sha256` queda apuntando al native.json nuevo (el análisis anterior se conserva).
- La aceptación §24 completa requiere las dos apps reales en marcha; aquí se ejecutó con el cliente real de SynthMate
  contra el gateway, no con la interfaz de SynthMate.

- La escucha de voces dentro de una pista polifónica suena por pista entera (el motor no aísla voces internas).
- `audition.notes` (notas sueltas sin región) no está implementado en la ventana: responde `failed` con el motivo.
- La comparación A/B de un experimento MIDI alterna a mano (A/B); la secuencia automática A→B solo existe para
  experimentos por pasos.

---

# v4 · Experiencia pedagógica (MusicLens_Prompt_Maestro_Experiencia_Pedagogica_v2.md)

Inicio: 2026-12-21. Línea base: ruff/eslint/vue-tsc OK, 219 pytest, 35 vitest.

## Auditoría (fase A)

- Ya existe y se reutiliza: registro de analizadores (`studio/analyzers.py`, caché por run+versión+params+correcciones),
  hallazgos por analizador (solo `layers`, `harmony` y nativos emiten), `AnalysisPresentation` + validación, Scene
  Orchestrator (`studio/orchestrator.ts`, pila de escenas), secuenciador de escucha (`stores/listening.ts`), rutas A–J y
  N1–N10 (`studio/learning.py`), cuaderno (`Finding`), experimentos, bus de interfaz con ack, Connect.
- Solo documentación (no código): Recorrido de 8 paradas, ayuda contextual, landing de manual (docs/MANUAL.md v0).
- Duplicación detectada: Modo estudio (`StudyPanel.vue`) es un motor paralelo de 6 pasos fuera del Learning Engine.
- Rigor: «Síncopas candidatas» = cualquier ataque fuera del pulso; Sound Lab corta a 45 s desde el inicio de la
  región; funciones de pista solo editables por API; textos de enmascaramiento/paralelas como posibles defectos.
- SynthMate (../SynthMate) disponible: el vínculo está en Ajustes → Laboratorio → MusicLens Connect y el indicador
  «MusicLens» de la barra superior («Vincular con MusicLens»). SynthMate no importa `SynthMateExercise`.

## Decisiones

- Insights = analizador `insights` del registro (misma caché e invalidación). Técnicas versionadas en
  `studio/techniques.py`; detectores en `studio/insights.py`. Sin confianza calibrada: certeza categórica + texto.
  Correcciones del usuario sobre insights en tabla `insight_feedback` (id estable por técnica+rango+elementos).
- Story y Relationships = analizadores `story` y `relationships` + dos labs nuevos y dos workspaces; reutilizan
  los demás labs en el segundo panel.
- Recorrido = ruta `recorrido` (8 paradas) del mismo Learning Engine, con adaptación por datos (sin pulso, sin stems,
  sin motivos). Sesión de 10 minutos = ruta `estudio-breve`; el Modo estudio deja de ser un motor aparte.
- ListeningScript persistido (tabla `listening_scripts`), generado de forma determinista desde insights + story.
  Director de atención en TS puro (`studio/attention.ts`) derivado de `player.position`: sin temporizadores propios.
  Flow/Focus en `stores/companion.ts`; el retorno usa `studio.snapshot()` + estado de mezcla del reproductor.
- Manual integrado en `/manual` con datos en `src/manual/` y textos en `i18n/es.ts` (`manual.*`, `help.*`).
  Menú contextual musical global (`v-context`), tecla `?` para modo ayuda.

## Plan por fases

- [x] B1 Técnicas + insights + feedback (migración 0004) + rutas + tests positivos/negativos con fixture nuevo
- [x] B2 Story + Relationships (analizadores, labs, workspaces)
- [x] B3 Rigor: síncopa con contexto métrico, Sound Lab por ventanas, editor visual de funciones, textos
- [x] C  Recorrido completo + sesión breve + invitación + actividades de reconocimiento + cuaderno ampliado
- [x] D  ListeningScript + Attention Director + Flow/Focus + retorno + narración opcional (guiones deterministas por fenómeno, tres estilos, foco con «Continuar escucha» de cinco modos, narración con atenuación; 4 pytest + 11 vitest)
- [x] E  Manual /manual + menú contextual + modo ayuda + capturas Playwright (datos en `src/manual/`, textos en `i18n/manual.ts`, 24 gráficas con fenómeno/ejes/lectura/qué no concluir, buscador sin acentos, glosario bilingüe, «Abrir herramienta» vía `?tool=`; menú musical extensible en `src/help/` con menú nativo en campos, enlaces, texto seleccionado y ⇧; `?`, F1 y ⇧F10; 16 capturas reales con `make manual-shots`; Focus amplía la vista pertinente; corregida una carrera en la caché de analizadores; texto de vinculación SynthMate verificado contra su código)
- [x] F  MCP (insights, story, relaciones, guiones, sesión de escucha, prompts) + pruebas SynthMate (22 herramientas en `studio/tools_pedagogy.py`; reutilizadas sin duplicar: get_analysis_evidence, identify_learning_opportunities ≈ get_learning_opportunities, start_learning_path ≈ create_guided_analysis; comandos `listening.*` del bus con ack real y sin sonido sin permiso; recursos `musiclens://techniques` y `musiclens://listening/policies`; 15 prompts nuevos; corregido `UiState`, que rechazaba el estado de la escucha. SynthMate: `make connect-crosscheck` con el cliente real pasa; flujo con la app SynthMate abierta (vincular desde su UI, Focus en un guion nativo, variante) **pendiente de verificar a mano**: el fixture nativo es de 4 s y no tiene material para técnicas)
- [x] G  Docs (MANUAL, README, MCP, Connect, STATUS, TEST_REPORT) — también ARCHITECTURE (sección «Experiencia pedagógica»). Verificación final 21/12/2026: `make test` (ruff, eslint, vue-tsc, 260 pytest, 64 vitest), `make e2e` (12 + 1 omitida), `make manual-shots` y `make connect-crosscheck` pasan. Pendiente manual: flujo con la app SynthMate abierta y un proyecto nativo real.

---

# v5 · Laboratorio de investigación dirigido por IA

Inicio: 2026-12-21. Línea base: ruff/eslint/vue-tsc OK, 260 pytest, 64 vitest. Sin commits (regla del usuario).

## Auditoría (resumen)

- Ya existía y se reutiliza: registro de analizadores con caché por run+versión+parámetros+correcciones, 151 herramientas
  MCP, `AnalysisPresentation`, guiones de escucha, bus de interfaz con ack, `Finding`, `Experiment`, `LearningSession`,
  SynthMate Connect, `get_workspace_state`.
- Huecos: `LearningSession.project_id` obligatorio (no hay sesión sin audio), `evaluate_musical_hypothesis` sin estado,
  sin contexto externo con procedencia, sin registro de investigaciones, `Project` sin identidad de la obra.
- Tiempos medidos (fixture MIDI de 54 s, sin caché): todos los analizadores de estudio tardan < 0,2 s. Lo lento es el
  pipeline (separación, transcripción), que ya corre como trabajo persistente con progreso y cancelación.

## Decisiones

- **Identidad = tabla aparte** (`project_identity`, 1:1, creada bajo demanda; migración 0005). `Project.title` queda como
  nombre interno; `displayTitle` = título de la obra o nombre del proyecto. Nada de la identidad entra en claves de caché.
- **Procedencia por campo**: solo existe `confirmed` (el usuario lo escribió o aceptó una propuesta). Las sugerencias del
  mentor van a `proposals` y no cambian nada hasta que el usuario las acepta (`propose_project_metadata`, con `confirm`).
- **Origen e integridad de captura**: el cliente informa de `import_source` (archivo, micrófono, pestaña); la integridad
  queda `unknown` salvo que el cliente la informe. No se inventa.
- Quasar solo activa eventos de puntero en un `div` hijo directo de `q-dialog`: un `<form>` como raíz deja el diálogo
  sin clics (el antiguo `ProjectEditDialog` tenía ese fallo latente; sustituido por `IdentityDialog`).

## Hitos

- [x] **Hito 1 · Identidad y contexto del proyecto**: tabla `project_identity`, rutas `GET/PATCH /projects/{id}/identity` y
  propuestas, `propose_project_metadata`, identidad en `get_project_context` y `get_song_overview`, `IdentityDialog`
  (cabecera y biblioteca), búsqueda por título de la obra. Verificado: 11 pytest nuevos (271 en total), 71 vitest,
  E2E `research.spec.ts` escenario A en Chrome real (importar sin contexto → completar identidad → análisis intacto).
- [x] **Hito 2 · Investigación dirigida**: `ResearchSession` (tabla, migración 0006) con `project_id` nullable y estado
  «esperando grabación»; registro de investigaciones; Hypothesis Lab; reanálisis selectivo. Verificado: 16 pytest
  (`test_research.py`) + 1 por stdio real (`test_mcp.py`), `make test` (290 pytest, 71 vitest) y E2E escenarios A y B
  en Chrome real, con el mentor simulado por el protocolo MCP (`scripts/mentor_call.py`).
  - Decisiones: la sesión solo **coordina** (enlaces por id en `links`, `Investigation.session_id`,
    `Hypothesis.session_id`); contexto externo con `category: external-context` (nunca evidencia del audio).
  - Origen de cada investigación decidido **en el servidor**: `independent` (lectura base sin parámetros),
    `specific` (región/parámetros/hipótesis) y `context-assisted` (candidato externo o contexto citado). La corrección
    validada (D) es el overlay que ya se aplica a toda lectura; se anota con el número de correcciones activas.
  - Dos analizadores nuevos que ponen un candidato al audio **sin sustituir** la lectura independiente: `tempo-check`
    (autocorrelación de ataques vs. tempo candidato, medio/doble y mapa de pulsos) y `key-check` (perfil tonal de la
    región, posición del candidato entre 24 tonalidades, relativa).
  - La hipótesis no admite confianza numérica y el servidor rechaza «respaldada» sin evidencia a favor que no dependa
    del contexto, o con evidencia en contra adjunta; «revisada por el usuario» exige una observación suya.
  - Asociación explícita: elegir sesión en Importar/Grabar (nunca por defecto); lo esperado se rellena visible en el
    formulario y el resto de campos llega como **propuestas** que el usuario acepta o descarta en la identidad.
  - Herramientas de trabajo del mentor (sesiones, hipótesis, investigaciones) son `kind=write` **sin `confirm`**, igual
    que `create_learning_session` (el flag `confirm` solo existe donde se toca algo del usuario o se gasta CPU:
    `propose_project_metadata`, `request_reanalysis`).
  - Reanálisis: reutiliza el job existente (`services/queueing.py`); la pasada anterior se conserva y se compara al
    terminar (`studio/run_compare.py`). **Limitación**: solo por etapas y de canción completa; no hay transcripción o
    separación por región (habría que recortar el audio para los modelos). Solo se fuerzan las etapas listadas.
  - Aviso: el panel «Investigar» consulta cada 5 s porque el mentor escribe por MCP (el bus actual solo lleva comandos
    de interfaz, no cambios de datos).

- [x] **Hito 3 · Mentor interactivo**: `prepare_auditory_validation` (escena A/B con pregunta y sin explicación; registra la
  validación en la hipótesis y enlaza la presentación a la sesión), estado compartido `research` en `UiState` y
  `get_workspace_state`, `create_listening_script` con `hypothesisIds`/`skipTechniques`/`sessionId`, `link_to_research_session`,
  `declare_audio_access` (por defecto `unknown`), guía `musiclens://guide/research-lab`, recurso
  `musiclens://capabilities/client-audio`, 4 prompts de investigación e `INSTRUCTIONS` del servidor. Verificado: 23 pytest en
  `test_research.py` (incluye comprobar que toda herramienta de la guía existe), E2E escenario E en Chrome real.
  - **Bug previo corregido**: los botones de acción de una escena enviaban `play_sequence`, `open_workspace`… como
    comandos y el orquestador no los conocía (solo `console.warn`). `ScenePanel.vue` ahora los traduce; `next_step` y
    `save_finding` quedan sin acción en la ventana.
  - **Bug del arnés E2E corregido**: `mentor()` no pasaba `MUSICLENS_PORT`, así que las herramientas de interfaz iban al
    puerto por defecto (una app real, si estuviera abierta). Ahora apunta al servidor de prueba.
- [x] **Hito 4 · Continuidad creativa (parcial)**: `save_learning_checkpoint` (migración 0007, exige `confirm`, borrable por el
  usuario en «Investigar»); los guiones de la sesión omiten las técnicas ya cubiertas; otra conversación retoma con
  `list_research_sessions` y `get_research_session`. **No verificado**: ejercicio SynthMate con la app real (la compatibilidad
  de `SynthMateExercise` sigue sin comprobarse).
- [x] **Hito 5 · Robustez (parcial)**: escenario F a nivel de herramienta (obra propia sin título, audio sin pulso, hipótesis
  que no puede pasar a «respaldada»). Pendientes: flujo completo de 21 pasos con un cliente real, E2E de refinamiento selectivo (D)
  y de F en la interfaz, y los problemas de fiabilidad del motor del caso «Says» (no hay audio real de la pieza en el entorno).
