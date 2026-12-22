# Estado de implementación

Leyenda:

- **Probado:** implementado y cubierto por una prueba automática o una medición real.
- **Implementado:** el código existe y se usó en la app, pero sin prueba automática.
- **Degradado:** funciona con una limitación conocida.
- **Bloqueado:** no se pudo hacer.

| Requisito | Estado | Evidencia o nota |
|---|---|---|
| **Entrada y biblioteca** | | |
| Importar MP3, WAV, FLAC y M4A | Probado | `test_audio.py`: alineación de los cuatro formatos; E2E de importación |
| Importar MIDI (proyecto sintetizado) | Probado | E2E MIDI; aviso «Audio sintetizado…» |
| Grabación con micrófono (sin procesado, escuchar, guardar o descartar) | Implementado | `RecordDialog.vue`; sin prueba con micrófono real |
| Captura de audio de una pestaña (WAV PCM, sin ruido exterior), con reproductor embebido de YouTube, Spotify, SoundCloud o Internet Archive y apertura en ventana aparte | Implementado | `RecordDialog.vue`, `audio/pcmRecorder.ts`, `utils/embed.ts`; unitarias de WAV y enlaces. Sin prueba manual con una pestaña real |
| Biblioteca persistente con búsqueda, filtros, orden y edición | Probado | `test_library.py` y E2E; persiste tras reiniciar el servidor |
| Límites de tamaño, duración y disco; archivo corrupto; nombre malicioso | Probado | `test_library.py` |
| **Análisis** | | |
| Cola persistente, un worker y progreso por etapa con SSE | Probado | `test_security_and_jobs.py`; polling de respaldo |
| Cancelación real, recuperación tras caída y reintento por etapa | Probado | kill del grupo de procesos; estado `interrupted` |
| Perfiles ligero, estándar y profundo | Probado / Implementado | Ligero y estándar medidos; profundo sin medir en la app |
| Pulsos, downbeats y mapa de compases sin forzar 4/4 | Probado | Beat This! y regla de pulso claro (`no_pulse` muestra segundos) |
| Separación en stems | Probado | Demucs en MPS; SDR en TEST_REPORT |
| Transcripción por stem y de la mezcla, con fuentes alternativas | Probado | F1 en TEST_REPORT; selector de fuente por pista |
| Acordes, alternativas, bajo, inversión y grado; tonalidad global y local | Probado | `test_analysis.py`. **Degradado:** `ensemble` confunde la relativa (C mayor por A menor) |
| Secciones A/B/A′ con interpretación intro/outro | Probado | `aba`: F1 1,0. **Degradado:** `long_form`: recall 0,73 |
| Entradas, salidas, actividad y residuo de separación | Probado | `test_analysis.py` |
| Motivos con transposición y diferencias | Probado | `test_analysis.py` |
| Funciones base, colchón, pulso… con razones; desconocido | Probado | Reglas explicables; editables por API (`track.update`); sin editor visual de funciones |
| Caché por hash, modelo, versión y parámetros | Probado | Reanálisis instantáneo; caché compartida |
| Resultados parciales y manifest con procedencia | Probado | Inspector → Procedencia |
| Descarga de pesos con consentimiento y SHA-256 | Probado | Sin consentimiento → 422 |
| **Workspace** | | |
| Cabecera, transporte, timeline con regla, secciones, acordes y eventos | Probado | E2E y capturas |
| Filas de pista con M/S, volumen, fuente, advertencias y expandir (56 → 100 px) | Implementado | Capturas |
| Vistas Audio, MIDI y Composición | Implementado | Capturas |
| Zoom anclado al cursor; mapa de la canción; seguimiento del cursor | Probado | `workspace.test.ts` |
| Selección por arrastre y bucle A/B por la regla | Probado | E2E |
| Paneles redimensionables y persistentes; plegado a 1280 px; apilado en móvil | Implementado | Capturas a 1440, 1280 y 390 px |
| Virtualización vertical de filas | Degradado | No hace falta con menos de 20 pistas: cada fila es un canvas. Las bandas solo crean nodos para lo visible |
| **Detalle** | | |
| Piano roll con hover, edición, deshacer y rehacer, cuantización visual | Probado | E2E MIDI (añadir y deshacer) |
| Armonía: evidencia, chroma, alternativas, movimiento de voces y corrección | Probado | E2E |
| Ritmo: rejilla plegada, densidad, síncopa, curva de tempo, corrección de pulso | Implementado | Correcciones probadas por API |
| Textura con unidades y explicación | Implementado | |
| Comparar A/B (pulsos o segundos), alternar escucha, cuatro categorías | Probado | E2E |
| Notas ancladas a rango y pista | Probado | E2E |
| Texto alternativo y tabla de datos en los gráficos | Implementado | `DataTable` en piano roll, ritmo y textura |
| **Audio** | | |
| Un reloj, segmentos y fundidos; original y stems excluyentes; limitador | Probado | Sincronía de 0,02 ms (OfflineAudioContext) |
| MIDI sintetizado etiquetado como reconstrucción | Implementado | |
| Velocidad 0,5–0,9× conservando la altura | Probado | `test_results.py` (render con atempo) |
| Metrónomo; atajos que no actúan al escribir | Implementado | |
| **Mentor y estudio** | | |
| Mentor Ollama con streaming, herramientas, citas, cancelación e historial | Probado | Fake Ollama en pytest. Real: qwen3.5:9b y gemma4:12b |
| Sin Ollama: configuración, no un chat falso | Probado | E2E |
| Modo estudio en 6 pasos con explicación oculta | Implementado | Explicación basada solo en la comparación medida |
| Acciones Escuchar, Aislar, Comparar y Crear ejercicio | Implementado | En Contexto y Estudio; el chat del mentor no las repite |
| **MCP** | | |
| 184 herramientas y 53 prompts (por introspección), recursos versionados por stdio | Probado | `test_mcp.py` con el cliente del SDK |
| Streamable HTTP solo en loopback con Bearer | Probado | 401 sin token |
| Bus de interfaz con sessionId, caducidad y ack; app cerrada → no disponible | Probado | |
| Conexión manual desde Claude Code | Implementado | `make mcp-config`; no ejecutado para no tocar tu configuración |
| **Exportación** | | |
| MIDI con mapa de tempo, JSON versionado, Markdown y ZIP (audio opcional) | Probado | `test_results.py` y E2E (JSON) |
| Ejercicios originales con MIDI y `SynthMateExercise v1` | Probado | Compatibilidad con SynthMate **no verificada** |
| MIDI de referencia y métricas con tolerancias | Probado | `test_results.py` |
| **Seguridad y operación** | | |
| Loopback, Host y Origin, token 0600, sin telemetría | Probado | `test_security_and_jobs.py` |
| `make setup`, `dev`, `start`, `doctor`, `test`, `e2e`, `test-models`, `backup` | Probado | Ejecutados en el M5; `backup` probado contra una carpeta temporal |

| **SynthMate Connect (v3)** | | |
| Gateway, pairing, permisos, revocación, límites | Probado | `test_connect.py` (41) y `make connect-crosscheck` con el cliente real |
| Proyecto nativo con revisiones y análisis sin separar ni transcribir | Probado | `test_native.py`, `test_connect.py` |
| Comandos confirmados por SynthMate | Probado | cross-check: executed solo tras `done`; sin permiso → rejected |
| Live Studio, 7 labs nativos, experimentos nativos | Probado | `e2e/live.spec.ts` sin errores de consola |
| Interfaz de SynthMate contra MusicLens | No verificado | Requiere ambas apps en marcha |

| **Experiencia pedagógica (v4)** | | |
| Registro de 14 técnicas y Composition Insights con evidencias y feedback | Probado | `test_insights.py` con fixtures con verdad conocida |
| Relato de la pieza y relaciones entre capas | Probado | `test_insights.py`, E2E |
| Rigor: síncopas métricas, evolución del sonido en toda la región, editor de funciones | Probado | `test_analysis.py`, `test_studio.py`, `test_results.py` |
| Recorrido de 8 paradas, sesión de 10 minutos, reconocimiento, saltar y adaptar | Probado | `test_insights.py`, E2E |
| Invitación tras el primer análisis y Cuaderno por técnica con repaso | Implementado | Revisado en capturas |
| Escucha comentada: guiones, Attention Director, estilos, Flow/Focus, «Continuar escucha», narración | Probado | `attention.test.ts`, `companion.test.ts`, `test_insights.py`, E2E |
| Manual `/manual` con buscador, glosario, atajos, capturas reales y «Abrir herramienta» | Probado | `manual.test.ts`, E2E |
| Menú contextual musical, modo ayuda (?), F1 y ⇧F10 | Probado | `help.test.ts`, E2E |
| MCP pedagógico: 22 herramientas, comandos `listening.*`, 15 prompts, recursos | Probado | `test_insights.py`, `test_connect.py`, E2E con el bus real |
| Flujo pedagógico con la app SynthMate abierta | No verificado | Contrato probado con su cliente real; falta un proyecto nativo real |
| **Laboratorio de investigación** | | |
| Identidad de la obra (opcional, con procedencia) y propuestas del mentor; no invalida análisis | Probado | `test_identity.py` (11); E2E escenarios A y B en Chrome real |
| Sesión de investigación antes de la grabación, asociación explícita y varias sesiones por canción | Probado | `test_research.py`; E2E escenario B (mentor por MCP stdio real) |
| Contexto equivocado no altera el análisis independiente; el mentor puede contradecirlo | Probado | `test_research.py` (análisis idénticos antes y después; `tempo-check` y `key-check`) |
| Obra propia sin título/artista y audio sin pulso estable | Probado | `test_research.py` (escenario F, fixture `no_pulse`): `not-supported`, hipótesis no puede pasar a «respaldada» |
| Reanálisis selectivo con comparación | Probado / Degradado | Etapas del pipeline sobre canción completa; **sin** transcripción/separación por región |
| Hypothesis Lab con reglas de evidencia | Probado | `test_research.py`; E2E (revisión por el usuario) |
| Escucha de validación (A/B) preparada por el mentor; el sonido lo inicia el usuario | Probado | `test_research.py`; E2E escenario E (botón «Escuchar» de la escena) |
| Guion de escucha personalizado (`hypothesisIds`, `skipTechniques`, técnicas cubiertas en puntos de control) | Probado | `test_research.py` (fixture `pedagogy`); sin prueba E2E |
| Puntos de control pedagógicos con permiso, retomables y borrables | Probado | `test_research.py`; borrado por la API (sin E2E del botón) |
| Acceso al audio del cliente declarado (`unknown` por defecto) y guía `research-lab` coherente con las herramientas reales | Probado | `test_research.py` comprueba que toda herramienta citada en la guía existe |
| Estado compartido `research` en `get_workspace_state` | Probado | Test de herramienta con ventana simulada; el cliente real lo publica (E2E B/E indirectamente) |
| Botones de acción de una escena (`play_sequence`, `open_workspace`, `open_visualization`, `start_experiment`, `focus_region`, `restore`) | Implementado | **Corregido**: antes enviaban nombres que el orquestador no conocía. `next_step` y `save_finding` siguen sin acción en la ventana |
| Ejercicio SynthMate desde un descubrimiento y análisis del resultado con la app real | No verificado | Sin un SynthMate real; la compatibilidad del formato `SynthMateExercise` no está verificada |
| El mentor percibe audio directo | No verificable | Depende del cliente; MusicLens no envía audio por MCP, por eso el acceso por defecto es `unknown` |
| Cliente MCP real de terceros (Claude Desktop, etc.) recorriendo el flujo completo | No verificado | Se probó con el cliente oficial del SDK por stdio, no con un modelo real |
| **Rediseño: comprensión musical** | | Detalle en [contratos semánticos](SEMANTIC_CONTRACTS.md) y `docs/redesign/PROGRESS.md` |
| Navegación por intención (Composición, Voces, Lenguaje, Escucha, Laboratorio) y cinco niveles de detalle | Probado | `composition.spec.ts`; la canción abre en el mapa sin notas |
| Elementos ≠ pistas: agrupación conservadora, relaciones (unísono, octava, fuga, contenido en mezcla) y certeza | Probado | `test_semantic.py` (caso E), `test_semantic_cases.py` (B, D y límites) |
| Correcciones de elementos reversibles, persistentes y reconciliadas tras reanálisis, con conflictos | Probado | `test_composition.py` (incluye cambio de identidad) y E2E renombrar + ⌘Z |
| Mapa de composición con capas opcionales, zoom, teclado y cursor aislado | Probado | E2E (teclado: Intro y flechas sin mover el cursor de reproducción) |
| Comparación de regiones con escucha A/B y estados con «indeterminado» | Probado | `test_semantic.py`, `test_composition.py`, E2E |
| Voces: registro, actividad, coexistencia, figura/fondo como interpretación, carácter sonoro | Probado | `test_semantic.py`; vista verificada con «20:17» |
| Lenguaje: territorio tonal en 4 ponderaciones, armonía sin cruzar N, ideas con notas reales | Probado | `test_semantic.py`; vista verificada con «20:17» |
| Escucha contextual con una sola instantánea, «Volver al contexto anterior» y «Quedarme aquí» | Probado | E2E (mapa, escena del bus, companion) |
| Estado ligero en la URL y restauración tras recargar o con Atrás | Probado | `composition.spec.ts` |
| Escenas del mentor con `view` validado y herramientas MCP semánticas | Probado | `test_composition.py` (flujo de mentor externo), `orchestrator.test.ts` |
| Laboratorio por pregunta musical con encabezado de contexto y «Volver al mapa» | Probado | E2E `studio.spec.ts`, `composition.spec.ts` |
| Caso C («20:17») y grabación de 7:07 sin identificar | Implementado | Revisión manual sobre una copia de los datos; la de 7:07 no se renombró ni se tocaron sus metadatos |
| Validación con SynthMate nativo (caso A) | Bloqueado | No hay proyecto nativo real; fixture conforme al contrato. [Procedimiento](SYNTHMATE_VALIDATION.md) |
| Contraste WCAG AA del texto terciario en ambos temas | Probado | Medido: ≥ 4,6 : 1 sobre todos los paneles ([sistema de diseño](DESIGN_SYSTEM.md)) |

## Notas para reanudar

- Los entornos se recrearon con `make setup` (53 s) usando el Python 3.11 gestionado por uv en `~/.local/share/uv`.
  Después pasaron `make doctor`, `make test`, los E2E y una evaluación con modelos reales.
- Los pesos usados en las pruebas se descargaron a una carpeta temporal. En tu equipo, `make models` los descarga a
  `~/Library/Application Support/MusicLens/models`.
- Mejoras posibles:
  - medir el perfil profundo en la app;
  - virtualizar filas si una canción tiene más de 20 pistas;
  - probar el micrófono en un navegador real.

## Studio v1

Consulta la [matriz de cobertura y límites](STUDIO.md#cobertura-y-límites). Las pruebas de Studio utilizan fixtures. Quedan pendientes la escucha con un cliente multimodal externo, la hipótesis sobre una grabación identificada de Says y la transferencia a un proyecto SynthMate real.
