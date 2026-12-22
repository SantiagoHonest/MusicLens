# Arquitectura

```
Navegador (Vue 3 + Quasar)            127.0.0.1:8765
  ├─ REST /api/v1 + SSE  ───────────►  API FastAPI ──► SQLite (WAL)  ◄── worker (proceso aparte)
  ├─ audio por HTTP Range ─────────►   (sirve también la interfaz)          │ 1 trabajo pesado a la vez
  └─ bus de interfaz (SSE + ack) ◄──   ▲                                    ▼
                                       │                       run_job (grupo de procesos propio)
Claude Code / cliente MCP ── stdio ──► servidor MCP ── lee la base         │
                           ── HTTP (127.0.0.1:8766, Bearer) ─┘              ▼
Ollama (opcional) ◄── mentor (API) ── mismas herramientas     runners de modelos (venv aislado, subprocesos)
```

## Piezas

| Pieza | Responsabilidad | Por qué así |
|---|---|---|
| `music-engine` | Decodificación, features, ritmo, armonía, estructura, actividad, motivos, roles, comparación y exportación MIDI. Sin dependencias web. | Se prueba y reutiliza sola (scripts de evaluación, MCP). |
| `model-runners` | Un entorno con torch 2.16, demucs 4.1, beat-this 1.1, basic-pitch 0.4 (ONNX) y mt3-infer 0.2 + transformers 4.45.1. | Sus versiones chocan con las de la app (transformers, numpy, setuptools). Como subproceso, la memoria se libera al terminar y se puede cancelar con `killpg`. |
| API | Contratos Pydantic, persistencia, seguridad, streaming SSE, Range de audio, overlay de correcciones, exportaciones, mentor. | Una sola fuente de verdad para web, MCP y mentor. |
| Worker | Cola persistente en SQLite, un proceso por trabajo, medición de RSS, cancelación real, recuperación tras caída. | Si el worker muere, al arrancar marca el trabajo como `interrupted` y conserva el último análisis bueno. |
| Web | Biblioteca, navegación por intención, mapa de composición, motor de audio, laboratorio y paneles de detalle. | Canvas para lo denso (timeline, piano roll); SVG para las vistas semánticas de baja densidad; DOM accesible para lo navegable. |
| Connect | Gateway `musiclens-connect` 1.0 para SynthMate (`/api/connect/v1`, REST + WebSocket): pairing, sesiones, snapshots, eventos, assets y comandos confirmados. | Contrato validado con los JSON Schema de SynthMate; los datos nativos son hechos con procedencia, no estimaciones. |
| MCP | 184 herramientas y 53 prompts, contados por introspección (`len(tools.TOOLS)`, `len(server.PROMPTS)`), más recursos. | Comparte `tools.py` con el mentor local: mismas validaciones y límites. |

## Laboratorio de investigación

Capa **de coordinación**, no de duplicación. Todo vive en la misma base de datos y se lee por la API y por MCP.

- `ProjectIdentity` (`services/identity.py`): título de la obra, compositor, álbum, año, versión, autoría y referencias.
  Aparte de los datos técnicos observados y del nombre interno del proyecto. Cada campo guarda su procedencia
  (`confirmed`, aceptado de una propuesta…). El mentor solo **propone**; el usuario acepta. Editarla no invalida ningún
  análisis: la identidad no entra en ninguna clave de caché.
- `ResearchSession` (`studio/research.py`): objetivo, contexto externo (nunca evidencia), preguntas, plan, observaciones
  del usuario, puntos de control y `links` por id a guiones, presentaciones, experimentos, hallazgos y sesiones de
  aprendizaje. `project_id` es opcional: «esperando grabación» permite preparar antes de importar o grabar.
- `Investigation` (`studio/investigations.py`): registro de cada ejecución de un analizador. El origen
  (`independent`, `specific`, `context-assisted`) lo decide el servidor, y una lectura asistida conserva la independiente.
  El reanálisis selectivo reutiliza el job de la cola y compara pasadas (`studio/run_compare.py`).
- `Hypothesis` (`studio/hypotheses.py`): siete estados con reglas de evidencia en el servidor.
- Analizadores `tempo-check` y `key-check` (`studio/candidate_checks.py`): contrastan un candidato sin sustituir la
  lectura independiente.
- Estado compartido: la ventana publica `research` en `UiState`; el mentor lo lee en `get_workspace_state`. El panel
  «Investigar» consulta cada 5 s porque el bus lleva órdenes de interfaz, no cambios de datos.
- Honestidad sobre el oído del mentor: `declare_audio_access` (por defecto `unknown`) y `heard: false` en toda
  preparación de escucha.

## Capa semántica y experiencia por intención

La interfaz se organiza por **intención** (Composición, Voces, Lenguaje musical, Escucha y aprendizaje,
Laboratorio) y por **nivel de detalle** (pieza → región → elemento → notas → evidencia). Todo lee la misma lectura
semántica que el mentor ([contratos](SEMANTIC_CONTRACTS.md)).

```
pistas / stems / transcripciones / capas nativas
   └─► semantic/ (motor puro) ─► analizadores composition* (API, caché + overlay de correcciones)
          ├─► web: CompositionView · VoicesView · LanguageView (SVG)  ─┐
          └─► MCP: get_composition_map · analyze_coexistence ·          ├─ misma lectura, mismos ids (el-N, region-N, idea-N)
               analyze_material · compare_sound · compare_regions       ─┘
```

Decisiones:

- **SVG para el mapa, Voces y Lenguaje.** Pintan decenas de bloques, no miles de notas. El SVG da foco, roles ARIA y
  `<title>` en cada bloque sin capa extra. El cursor de reproducción es un componente aparte (`MapPlayhead`), así que
  la reproducción no repinta el mapa. La timeline y el piano roll siguen en canvas.
- **Una sola instantánea temporal** (`stores/exploration.ts`). La escucha enfocada, las escenas del mentor y el Focus
  del companion guardan el mismo contexto: mezcla, posición, navegación, capas, zoom y estado del estudio. «Volver al
  contexto anterior» lo restaura y «Quedarme aquí» lo descarta. Se guarda el primer punto de interrupción, y empezar
  una actividad nueva (una escucha guiada) acepta el contexto que hubiera abierto. Restaurar nunca deshace
  correcciones, y seleccionar nunca detiene la música.
- **Estado ligero en la URL** (`useExplorationUrl`): `v`, `lvl`, `el`, `rg`, `idea`, `ap` y `cmp`. Cambiar de
  intención o de nivel crea una entrada del historial; cambiar la selección la reemplaza.
- **Escenas con `view`.** `present_analysis` acepta `view: {intent, depth, elementIds, regionId, compare, ideaId,
  layers}`. Los ids se validan contra la lectura actual antes de presentar.
- **Laboratorio por pregunta musical.** El rail agrupa las herramientas por pregunta: estructura, capas, material,
  sonido, investigar, en directo y escucha guiada. `LabContext` muestra la región y el elemento de la exploración y
  vuelve al mapa.
- **La lectura espera a que haya un análisis terminado** (`song.loadedRun`). Durante el primer análisis no se piden
  analizadores derivados.

## Flujo de un análisis

1. **Importación.** Se valida la extensión, el tamaño, la duración y el espacio libre. El original se guarda en solo
   lectura y se calcula su SHA-256.
2. **Etapas.** `pipeline.py` ejecuta `decode → features → beats → separation → transcription → harmony → structure →
   motifs → summary`. Cada etapa escribe su resultado parcial a través de un `Sink`, que en la API es
   `DatabaseSink`. La interfaz lo recibe por SSE y refresca solo esa parte.
3. **Caché.** Va en `cache/<sha[:32]>/`. Cada resultado de modelo se identifica por modelo, versión, SHA de pesos y
   parámetros. Reanalizar con el mismo perfil es casi instantáneo, y dos proyectos con el mismo audio comparten caché.
4. **Persistencia.** Pistas y notas se guardan como filas indexadas, para consultar por rango. Pulsos, acordes,
   secciones, eventos y motivos se guardan como artefactos JSON por ejecución, con ids estables.
5. **Correcciones.** Son entradas versionadas, por ejemplo `note.update`, `chord.set` o `section.split`, con
   deshacer y rehacer. Se aplican al leer y se identifican por contenido (altura e inicio, tiempo), no por id, para
   que sobrevivan a un nuevo análisis.

## Modelos y alternativas

| Etapa | Principal | Alternativa real si falta |
|---|---|---|
| Pulso y compás | Beat This! | librosa beat tracking + regla de pulso claro |
| Separación | Demucs htdemucs (6 stems en perfil profundo) | Sin stems; se avisa |
| Transcripción | Basic Pitch por stem y YourMT3+ sobre la mezcla, como fuentes alternativas por pista | Basic Pitch sobre la mezcla |
| Armonía, tonalidad, estructura, motivos, roles | Algoritmos propios explicables (chroma CQT, Viterbi, Krumhansl, novedad, recurrencia) | — |

No se mezclan automáticamente notas de distintas fuentes: cada pista guarda todas sus fuentes y el usuario elige la
activa.

**Decisión:** se sustituyó All-In-One por Beat This!. All-In-One necesita madmom y natten, que no compilan de forma
fiable en ARM, y los modelos de madmom tienen licencia no comercial. Beat This! es MIT, funciona en MPS y midió
F1 0,97–0,995 en los fixtures con pulso. La segmentación la hace el motor propio (ver TEST_REPORT).

## Audio en el navegador

- Un único `AudioContext` a 44,1 kHz. La reproducción es una lista de **segmentos**, cada uno con la regla «el
  tiempo de canción `from` suena en el instante de contexto `startsAt`».
- Un seek o la vuelta de un bucle crean un segmento nuevo; todas las capas se programan contra el mismo segmento.
- El audio llega en trozos de 1 s (PCM16 por HTTP Range, caché LRU de 24) con fundidos de 6 ms.
- Las notas MIDI se sintetizan con osciladores, y la interfaz marca esa escucha como reconstrucción.
- Un limitador protege la salida maestra. Original y stems son modos de escucha excluyentes.
- Las velocidades 0,5–0,9× se sirven pre-renderizadas por el servidor con `atempo` de FFmpeg, que conserva la
  altura.
- Sincronía medida con `OfflineAudioContext`: menos de 0,1 ms entre audio y notas (ver TEST_REPORT).

## SynthMate Connect

- **Pairing**: MusicLens muestra un código de un uso (300 s, 5 intentos). El token se guarda como hash, ligado al
  Origin, y solo con los permisos pedidos ∩ concedidos al crear el código. Se revoca desde Ajustes (cierra los sockets).
- **Orígenes**: SynthMate en localhost (cualquier puerto) se acepta siempre. SynthMate publicado en la web (https) solo
  tras permitir su origen en Ajustes (`connect/origins.py`, guardado en preferencias); los intentos rechazados se
  muestran allí para permitirlos con un clic. Solo orígenes https sin ruta ni comodines.
- **Proyecto nativo**: un `Project` (`source_type = synthmate`) por `projectId`, con revisiones deduplicadas. El worker
  congela `native.json` (timeline en segundos desde el tempo map a PPQ 960) y el pipeline salta separación y transcripción.
- **Comandos**: solo los del manifiesto. Un comando cuenta como ejecutado únicamente con `done` de SynthMate; si no
  llega, queda `pending`, `expired` o `disconnected`. `experiment.commit` se confirma siempre en SynthMate.
- **Live Studio**: SSE `/api/v1/connect/live` → store `connect` → barra, capas y labs nativos.

## Experiencia pedagógica

- **Técnicas e insights** (`studio/techniques.py`, `studio/insights.py`): un registro versionado de 14 técnicas y
  detectores deterministas que solo emiten un descubrimiento si se cumplen sus condiciones, con hechos medidos,
  evidencias, procedencia, pregunta, escucha y experimento. Lo que no se puede comprobar queda en `skipped` (con el
  motivo) o `notFound`; nunca se inventa. El veredicto del usuario (confirmar, rechazar, dudar) es una capa aparte.
- **Story y Relationships** son analizadores más (`analyzers.py`), cacheados por ejecución, versión, parámetros y
  huella de correcciones como el resto. La caché tolera dos cálculos simultáneos de la misma clave.
- **Recorrido e itinerarios** (`studio/tour.py`, `studio/learning.py`): cada parada declara qué datos necesita; si
  faltan, se salta o se adapta y lo dice.
- **Escucha comentada**: el guion (`studio/listening_script.py`) se genera con reglas a partir de los insights y
  las secciones, con una política de tiempo por tipo de fenómeno (anticipar, percibir, comprender). Se guarda con la
  huella del análisis (`listening_store.py`) para marcarlo desactualizado. En la ventana, el **Attention Director**
  (`src/studio/attention.ts`, puro) deriva el comentario activo de la posición de reproducción: un solo reloj, el
  del reproductor. Focus guarda una instantánea (posición, fuente, solos, bucle) y «Continuar escucha» la restaura.
- **Ayuda y manual**: el manual son datos (`src/manual/`) y textos i18n (`src/i18n/manual.ts`); la ayuda contextual
  usa las mismas entradas. El menú contextual es un registro de acciones (`src/help/`) que reutiliza las stores; los
  elementos declaran su contexto con atributos `data-help` y `data-ctx-*`, así cualquier vista nueva lo hereda.
- **MCP**: `studio/tools_pedagogy.py` expone lo anterior y dirige la escucha con comandos `listening.*` por el mismo
  bus con confirmación que el resto de la interfaz.

## Seguridad

- `LocalOnlyMiddleware`: Host debe ser `127.0.0.1` o `localhost`, y Origin debe estar en la lista local, lo que
  impide el DNS rebinding.
- Toda mutación exige el token `x-musiclens-token`. Se guarda en un archivo de la carpeta de datos con permisos
  `0600`.
- Las rutas de archivo se construyen desde UUID validados y se rechaza cualquier escape de la carpeta.
- Los nombres de archivo subidos no se usan como rutas.
- El servidor MCP no expone shell ni archivos. Las acciones de interfaz no inician reproducción. Crear ejercicios o
  anotaciones exige `confirm=true`.

## Memoria (M5, 16 GB)

- Un solo trabajo pesado a la vez, y cada modelo en su propio proceso.
- Con menos de 4 GB disponibles se activa el modo de baja memoria: YourMT3+ procesa lotes de 1 en vez de 4.
- El pico medido fue 2,2 GB (Demucs sobre 3:31).
- El mentor rechaza conversar mientras hay un análisis en marcha.

## Studio interactivo

La [arquitectura de capas y escenas](STUDIO.md) amplía Song, AnalysisPresentation y el orquestador. SQLite mantiene las revisiones en studio_records. Los datos efectivos se resuelven por petición y se distinguen en la caché. Los ejemplos se sintetizan en el navegador. Los fragmentos WAV requieren una autorización local independiente del permiso de reproducción.
