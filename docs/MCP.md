# Servidor MCP

Permite que Claude Code (u otro cliente MCP) consulte el análisis y mueva la selección en la app abierta. Usa el SDK
oficial de Python (`mcp` 2.4, servidor de bajo nivel) y las mismas herramientas que el mentor local (`tools.py`).

## Conectar Claude Code

```bash
make mcp-config
```

Imprime el comando con rutas absolutas comprobadas, por ejemplo:

```bash
claude mcp add --scope user musiclens -- "/ruta/a/MusicLens/.venv/bin/musiclens-mcp"
```

Después, en Claude Code: «Usa musiclens para explicarme qué cambia entre A y B en mi última canción».
Para que puedan funcionar las herramientas de interfaz, la app tiene que estar abierta (`make start`).

## Conectar Claude Desktop

Añade esto a `~/Library/Application Support/Claude/claude_desktop_config.json` (dentro de `mcpServers`) y reinicia con ⌘Q:

```json
"musiclens": {
  "command": "/ruta/a/MusicLens/.venv/bin/python",
  "args": ["-c", "from musiclens_mcp.server import main; main()"]
}
```

No uses `.venv/bin/musiclens-mcp` como `command`. Es un script con `#!/bin/sh`, y si el repositorio está en
`~/Documents` macOS impide que Claude Desktop lo ejecute (`/bin/sh: …/musiclens-mcp: Operation not permitted` en
`~/Library/Logs/Claude/mcp-server-musiclens.log`). Lanzar el intérprete directamente evita el bloqueo. Claude Code no
tiene este problema.

**Privacidad.** Claude Code usa un modelo remoto: lo que consulte (acordes, notas, secciones, títulos) sale de tu Mac.
El audio nunca se envía. Desactiva el acceso en **Ajustes → Acceso MCP**: el servidor responde entonces que está
desactivado.

**Coste.** MCP no da inferencia gratis: el uso depende de tu plan de Claude Code.

## Transportes

| Transporte | Uso | Seguridad |
|---|---|---|
| stdio (por defecto) | Claude Code y clientes de escritorio | Proceso local lanzado por el cliente |
| Streamable HTTP (`musiclens-mcp --http`) | Clientes que solo hablan HTTP | Solo `127.0.0.1:8766` y `Authorization: Bearer <token local>` (el archivo `<datos>/token`); sin token responde 401 |

ChatGPT web o Claude web no pueden acceder a `localhost`.

## Herramientas

Hay 184 herramientas (y 53 prompts), contadas por introspección. Las de lectura son por defecto y devuelven unidades, procedencia, advertencias e ids de
evidencia. ⁱ = actúa sobre la ventana abierta; ʷ = escribe y necesita `confirm=true` (sin él devuelve una vista
previa). La lista sale del registro real (`musiclens_api.tools.TOOLS`).

**Básicas y SynthMate Connect** (41): `list_projects`, `get_song_overview`, `get_tracks`, `get_section`, `get_notes`, `get_chord_progression`, `compare_sections`, `detect_motifs`, `get_arrangement_events`, `get_spectral_changes`, `get_rhythm_analysis`, `get_evidence`, `get_selection`ⁱ, `highlight_region`ⁱ, `solo_tracks`ⁱ, `loop_region`ⁱ, `seek`ⁱ, `create_practice_exercise`ʷ, `save_annotation`ʷ, `get_chords`, `list_native_projects`, `get_native_project`, `get_native_snapshot`, `list_native_revisions`, `compare_native_revisions`, `get_semantic_manifest`, `get_native_events`, `list_native_experiment_types`, `get_synthmate_command_status`, `get_live_state`ⁱ, `synthmate_transport`ⁱ, `synthmate_layer`ⁱ, `synthmate_audition`ⁱ, `synthmate_render_audio`ⁱ, `synthmate_preview_experiment`ⁱ, `synthmate_cancel_experiment`ⁱ, `synthmate_request_commit`ⁱ, `synthmate_show_annotation`ⁱ, `synthmate_restore_state`ⁱ, `synthmate_cancel_command`ⁱ, `synthmate_request_resync`ⁱ

**Consulta y análisis** (32): `get_project_context`, `get_available_analyses`, `get_analysis_catalog`, `get_stems`, `get_musical_voices`, `get_musical_roles`, `get_sections`, `get_patterns`, `get_motifs`, `get_events`, `get_audio_features`, `get_learning_session`, `get_analysis_evidence`, `analyze_dimension`, `analyze_region`, `analyze_layer_relationships`, `analyze_voice_relationships`, `analyze_harmony`, `analyze_rhythm`, `analyze_motifs`, `analyze_sonority`, `analyze_register`, `analyze_density`, `analyze_transitions`, `analyze_development`, `compare_regions`, `compare_tracks`, `find_similar_patterns`, `find_musical_events`, `identify_learning_opportunities`, `list_experiment_types`, `list_learning_paths`

**Dirección de la interfaz** (56): `open_workspace`ⁱ, `open_visualization`ⁱ, `set_workspace_layout`ⁱ, `focus_region`ⁱ, `select_tracks`ⁱ, `select_voices`ⁱ, `select_motif`ⁱ, `highlight_elements`ⁱ, `annotate_region`ⁱ, `set_visualization_mode`ⁱ, `set_visualization_parameters`ⁱ, `show_comparison`ⁱ, `expand_anatomy`ⁱ, `collapse_anatomy`ⁱ, `reveal_elements`ⁱ, `clear_highlights`ⁱ, `restore_workspace`ⁱ, `play_region`ⁱ, `pause_playback`ⁱ, `stop_playback`ⁱ, `mute_tracks`ⁱ, `set_track_gain`ⁱ, `set_playback_speed`ⁱ, `set_playback_source`ⁱ, `play_notes`ⁱ, `play_chord`ⁱ, `play_motif`ⁱ, `play_voice`ⁱ, `audition_frequency_band`ⁱ, `play_comparison`ⁱ, `play_layer_sequence`ⁱ, `restore_mix`ⁱ, `cancel_sequence`ⁱ, `get_command_status`ⁱ, `get_workspace_state`ⁱ, `get_playback_state`ⁱ, `create_experiment`ⁱ, `configure_experiment`ⁱ, `preview_experiment`ⁱ, `apply_experiment`ⁱ, `compare_experiment`ⁱ, `reset_experiment`ⁱ, `save_experiment`ʷ, `start_learning_path`ⁱ, `create_learning_session`ʷ, `create_learning_step`ʷ, `present_learning_step`ⁱ, `next_learning_step`ⁱ, `previous_learning_step`ⁱ, `save_learning_finding`ʷ, `finish_learning_session`ʷ, `validate_presentation`, `preview_presentation`, `present_analysis`ⁱ, `save_presentation`ʷ, `restore_presentation`ⁱ

**Pedagogía y escucha comentada** (22): `get_compositional_insights`, `find_compositional_technique`, `get_composition_story`, `analyze_compositional_relationships`, `evaluate_musical_hypothesis`, `present_learning_scene`ⁱ, `prepare_listening_exercise`ⁱ, `transfer_technique_to_synthmate`ʷ, `save_listening_insight`ʷ, `list_listening_scripts`, `get_listening_script`, `get_listening_cue`, `create_listening_script`ʷ, `update_listening_script`ʷ, `generate_listening_cues`ʷ, `start_listening_session`ⁱ, `pause_listening_session`ⁱ, `get_listening_session_state`, `focus_listening_cue`ⁱ, `repeat_listening_cue`ⁱ, `investigate_listening_cue`ⁱ, `resume_listening_session`ⁱ

**Laboratorio de investigación e identidad** (19): `propose_project_metadata`ʷ, `create_research_session`ʷ, `list_research_sessions`, `get_research_session`, `update_research_context`ʷ, `attach_project_to_session`ʷ, `record_user_observation`ʷ, `declare_audio_access`ʷ, `request_musical_investigation`ʷ, `request_reanalysis`ʷ, `get_investigation_result`, `get_analysis_progress`, `create_musical_hypothesis`ʷ, `attach_hypothesis_evidence`ʷ, `update_musical_hypothesis`ʷ, `get_musical_hypotheses`, `prepare_auditory_validation`ⁱ, `save_learning_checkpoint`ʷ, `link_to_research_session`ʷ

**Lectura semántica** (4, más `compare_regions` ampliada): `get_composition_map`, `analyze_coexistence`,
`analyze_material` y `compare_sound`.

### Lectura semántica: la misma que ve el usuario

El mapa de composición, Voces y Lenguaje leen los analizadores `composition*` ([contratos](SEMANTIC_CONTRACTS.md)).
Las herramientas devuelven los mismos ids que la interfaz (`el-N`, `region-N`, `idea-N`), así que el mentor puede
citar un elemento y mostrarlo.

| Herramienta | Qué hace | Garantías |
|---|---|---|
| `get_composition_map` | Elementos (con representaciones, certeza y funciones estimadas), regiones, ideas, acontecimientos y métrica | Las correcciones del usuario ya aplicadas; los conflictos se listan aparte |
| `analyze_coexistence` | Cómo conviven los elementos en un tramo: juntos, turnos, relevo, registro compartido, movimiento y figura/fondo | La figura es una interpretación, o ninguna si el margen es pequeño |
| `analyze_material` | Territorio tonal en cuatro ponderaciones, tonalidad por región, bloques armónicos e ideas con notas reales | Los bloques nunca se unen a través de un acorde desconocido |
| `compare_sound` | Timbre y nivel de un elemento (o de la mezcla) entre dos regiones | Dice qué fuente midió; con silencio responde «indeterminado»; si no hay cambio, «no lo descarta» |
| `compare_regions` | Ahora incluye `elements`: permanece, cambia, aparece, regresa, desaparece o indeterminado | Sin notas, `undetermined` |

`present_analysis` acepta `view` (`intent` composition, voices o language; `depth` 1–5; `elementIds`; `regionId`;
`compare`; `ideaId`; `layers`). Los ids se validan contra la lectura actual. Con `view`, `workspace` se ignora con un
aviso. La escena se restaura con «Volver a la vista anterior».

### Laboratorio de investigación

El mentor investiga; MusicLens mide. Evidencia, contexto e interpretación van separados, y el contexto externo
nunca es evidencia del audio. Detalle de flujos y ejemplos para el cliente: recurso `musiclens://guide/research-lab`.

| Herramienta | Qué hace | Garantías |
|---|---|---|
| `create_research_session`ʷ | Prepara una línea de estudio, con o sin grabación (sin ella, «esperando grabación») | La asociación con un proyecto la elige el usuario al importar o grabar; lo esperado llega como propuestas |
| `request_musical_investigation`ʷ | Ejecuta un analizador registrado y lo anota en el registro | El servidor decide el origen: `independent`, `specific` o `context-assisted`; la lectura asistida devuelve también la independiente |
| `tempo-check`, `key-check` (analizadores) | Contrastan un tempo o tonalidad candidatos con el audio | No sustituyen la lectura base; `not-supported` no significa que el dato externo sea falso |
| `request_reanalysis`ʷ | Relanza etapas del pipeline (requiere `confirm=true`) | Conserva la pasada anterior y las compara al terminar; solo canción completa |
| `create_musical_hypothesis`ʷ, `attach_hypothesis_evidence`ʷ, `update_musical_hypothesis`ʷ | Hypothesis Lab con siete estados | Sin confianza numérica; «respaldada» exige evidencia independiente y ninguna en contra; «revisada por el usuario» exige su observación |
| `prepare_auditory_validation`ⁱ | Escena de escucha (A/B) con pregunta y sin explicación | `heard: false`; el sonido solo empieza por el usuario; `presented` solo si la ventana confirmó |
| `declare_audio_access`ʷ | El cliente declara qué percibe: `unknown`, `descriptors` o `direct-audio` | MusicLens no puede verificarlo; hasta declararlo es `unknown` y el mentor no debe decir «he escuchado» |
| `save_learning_checkpoint`ʷ | Guarda dónde va el estudio (aprendido, técnicas cubiertas, preguntas abiertas, ideas, siguiente paso) | Necesita `confirm=true`; el usuario puede borrarlo; los guiones de la sesión omiten las técnicas cubiertas |
| `link_to_research_session`ʷ | Referencia guiones, presentaciones, experimentos, hallazgos o sesiones de aprendizaje | Solo guarda el id: no duplica |

`create_listening_script` acepta además `hypothesisIds`, `skipTechniques` y `sessionId` (prioriza lo investigado y
omite lo estudiado; no añade comentarios sin evidencia). `get_workspace_state` incluye `research`.

### Pedagogía y escucha comentada

| Herramienta | Qué hace | Garantías |
|---|---|---|
| `get_compositional_insights` | Técnicas que la canción usa de verdad, con hechos, evidencias, pregunta y escucha | Paginada; incluye `skipped` y `notFound`; nunca inventa ejemplos |
| `find_compositional_technique` | Busca en el registro de técnicas por id o palabras, y dónde aparece en una canción | |
| `get_composition_story` | Relato de la pieza: secciones, retornos, capas que entran y salen | |
| `analyze_compositional_relationships` | Cómo conviven pares de capas | |
| `evaluate_musical_hypothesis` | Contrasta una afirmación del usuario: `supported`, `not-found` o `insufficient` | La ausencia de detección nunca se presenta como refutación |
| `present_learning_scene`ⁱ | Abre un descubrimiento como escena | Se guarda aunque la ventana esté cerrada; `presented` solo si la ventana confirmó |
| `prepare_listening_exercise`ⁱ | Pregunta y escucha preparada, sin explicación | El sonido solo empieza si el usuario permitió que el mentor reproduzca |
| `transfer_technique_to_synthmate`ʷ | Convierte un descubrimiento en un ejercicio original | Compatibilidad con SynthMate **no verificada**: lo dice en `synthmate.status` |
| `save_listening_insight`ʷ | Guarda un descubrimiento en el Cuaderno | |
| `list_listening_scripts`, `get_listening_script`, `get_listening_cue` | Lee guiones y comentarios | Avisa si el guion está desactualizado |
| `create_listening_script`ʷ, `update_listening_script`ʷ, `generate_listening_cues`ʷ | Crea (reglas deterministas), edita o regenera guiones | Los comentarios se validan como en la ventana |
| `start_listening_session`ⁱ, `pause_listening_session`ⁱ | Abre un guion en la Escucha comentada o pausa | `persisted` y `delivered` por separado |
| `focus_listening_cue`ⁱ, `repeat_listening_cue`ⁱ, `investigate_listening_cue`ⁱ | Muestra, repite (prepara el bucle sin permiso) o investiga un comentario en Focus | Un comentario desconocido no llega a la ventana |
| `resume_listening_session`ⁱ | «Continuar escucha» con una de cinco opciones de retorno | Sin permiso, restaura el estado pero no reanuda el sonido |
| `get_listening_session_state` | Guion, modo (flow/focus), comentario activo y fase | |

Equivalencias con los nombres de la especificación, para no duplicar: `get_learning_opportunities` →
`identify_learning_opportunities`; `create_guided_analysis` → `start_learning_path` (`recorrido` o
`estudio-breve`); `get_analysis_evidence` ya existía.

Las acciones de interfaz viajan por un bus local, por sesión de ventana, con caducidad y confirmación (4 s; 10 s
para escenas y escucha). Si la app está cerrada responden «no disponible» en vez de fingir éxito. Comandos de la
escucha: `listening.start`, `listening.pause`, `listening.cue`, `listening.resume`.

Ninguna herramienta da acceso a shell ni a archivos. Títulos, artistas, anotaciones e hipótesis del usuario se
marcan como datos no confiables.

**Recursos:** `musiclens://schema/project`, `musiclens://catalog/dimensions`, `musiclens://catalog/visualizations`, `musiclens://capabilities/interaction`, `musiclens://capabilities/sound`, `musiclens://taxonomy/functions`, `musiclens://guide/pedagogy`, `musiclens://guide/mentor`, `musiclens://limitations/models`, `musiclens://schema/presentation`, `musiclens://techniques`, `musiclens://listening/policies`, `musiclens://connect/protocol`, `musiclens://connect/provenance`, `musiclens://guide/synthmate-mentor`, `musiclens://guide/research-lab`, `musiclens://capabilities/client-audio`, más `musiclens://projects/{id}/summary` y `musiclens://projects/{id}/manifest`.

**Prompts (53):** los cuatro originales (`analizar_arreglo`, `analizar_armonia`, `escucha_guiada`,
`transferencia_creativa`), uno por ruta de aprendizaje (`ruta_…`, incluidos `ruta_r_recorrido` y
`ruta_10_estudio_breve`), los de SynthMate (`sm_…`) y quince de experiencia pedagógica: `como_esta_construida`,
`idea_inicial`, `evolucion_capas`, `convivencia_voces`, `movimiento_sin_cambio_armonico`, `transformacion_sonora`,
`tecnicas_para_aprender`, `desarrollar_loop`, `examinar_synthmate`, `comparar_con_referente`, `guiame_escuchando`,
`avisame_entradas`, `sesion_diez_minutos_voces`, `entrenamiento_auditivo` `enfoca_aisla_vuelve` y cuatro de investigación: `investigar_obra`, `preparar_antes_de_grabar`,
`comprobar_hipotesis_de_oido` y `contraste_contexto`.

## Pruebas

`packages/mcp-server/tests/test_mcp.py` usa el cliente del SDK sobre stdio y cubre:

- listado de herramientas, recursos y prompts;
- lecturas y límites de rango;
- confirmación de escritura;
- app cerrada y acceso desactivado;
- ida y vuelta del bus de interfaz contra uvicorn real;
- rechazo 401 del transporte HTTP.

Las herramientas pedagógicas se prueban en `apps/api/tests/test_insights.py` (paginación, hipótesis, confirmación,
ventana abierta y cerrada, comandos no enviados si el comentario no existe) y en `apps/web/e2e/manual.spec.ts`
(ida y vuelta real: el mentor abre un guion y la respuesta refleja la confirmación de la ventana).

**No probado aquí:** la conexión manual desde Claude Code. No se ejecutó `claude mcp add` para no modificar tu
configuración de usuario. El comando que imprime `make mcp-config` apunta a un ejecutable verificado.

## Studio interactivo

Consulta los [contratos y ejemplos](STUDIO.md) y el [prompt del mentor](MENTOR_GUIDE.md). Las diez herramientas nuevas son get_analysis_capabilities, save_analysis_layer, compare_analysis_layers, activate_analysis_layer, get_musical_excerpt, collect_audio_excerpt, get_presentation_catalog, transform_musical_example, prepare_presentation y get_presentation_status. La validación y la dirección en vivo siguen usando validate_presentation y present_analysis. Los recursos musiclens://schema/analysis-layer y musiclens://schema/interactive describen los esquemas nuevos.
