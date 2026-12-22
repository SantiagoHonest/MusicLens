# Auditoría previa al rediseño integral

Fecha: 2026-12-22 · Rama `rediseno-integral` · Revisado en código y con datos reales, no solo en documentos.

Caso de referencia: «20:17» (Ólafur Arnalds), 6:09, perfil profundo, run `4378001d`. Es el único proyecto analizado
completo con capas. Los otros dos son una pestaña sin título (7:07) y una grabación de SynthMate de 17 s en estado
`partial`. **No hay ningún proyecto nativo de SynthMate** en la biblioteca.

## 1. Qué existe realmente

| Capacidad | Dónde | Estado real |
|---|---|---|
| Pipeline `decode → features → beats → separation → transcription → harmony → structure → motifs → summary` | `musiclens_engine/pipeline.py` | Funciona; caché por modelo/versión/pesos |
| Pistas = stems + transcripciones de la mezcla | `pipeline._separation`, `_transcribe_*` | Funciona, pero es la raíz del problema semántico (§3) |
| Funciones estimadas con razones (15 funciones, 9 familias) | `roles.py`, `taxonomy.py`, `functions.py` | Funciona; editables por `track.update` |
| Overlay versionado de correcciones | `services/overlay.py` | Funciona; base natural para el refinamiento semántico |
| 24 visualizaciones («labs») en catálogo validado | `studio/catalog.py`, `components/labs/*` | Funcionan; organizadas por analizador |
| 25 espacios de trabajo (7 modos, 12 herramientas, listen, 6 live) | `catalog.WORKSPACES`, `WorkspaceRail.vue` | Navegación por ~20 iconos |
| Composition Story (eventos macro/meso/micro + mapa por sección) | `studio/story.py` | Funciona; reutilizable como fuente del mapa |
| Composition Relationships, Insights (14 técnicas) | `studio/analyzers.py`, `insights.py` | Funcionan |
| AnalysisPresentation (escena declarativa validada) | `studio/presentation.py`, `studio/orchestrator.ts` | Funciona; base de las escenas pedagógicas |
| Attention Director + Listening Companion | `studio/attention.ts`, `components/companion/*` | Funciona; reloj único del reproductor |
| Restauración de contexto | `listening.remember/restore`, `studio.sceneStack` | Existe en dos mecanismos separados |
| Motor de audio (segmentos, stems, MIDI sintetizado, velocidad, filtro) | `audio/engine.ts`, `stores/player.ts` | Funciona; solo/mute manual por pista |
| ResearchSession, Hypothesis Lab, Investigations, ProjectIdentity | `studio/research.py`, `hypotheses.py`, `services/identity.py` | Funcionan y tienen pruebas |
| SynthMate Connect + 7 labs nativos | `connect/*`, `labs/native.ts` | Contrato probado; **sin proyecto nativo real** |
| MCP (≈170 herramientas, recursos, prompts) | `tools.py`, `musiclens_mcp/server.py` | Funciona. ARCHITECTURE dice 170 y STATUS dice 151: hay que reconciliar |

## 2. Lo que dicen los datos reales de «20:17»

| Hallazgo | Dato | Consecuencia para el diseño |
|---|---|---|
| Pulso no estable | `pulse.clear = false` (62 % de pulsos regulares) | El eje debe ir en minutos; no se pueden dibujar compases |
| Tonalidad | Mi♭ mayor 0,90 · Sol m 0,77 · Do m 0,72 | Mostrar candidatos y ambigüedad relativa |
| **Mismo piano, cuatro filas** | `stem:piano` (730 notas), `mix:yourmt3:0` «Acoustic Grand Piano (candidato)» (1263), `mix:basic-pitch` (1239) y `stem:other` (1291) | Problema 5 confirmado: hay que agrupar antes de simplificar |
| Etiqueta engañosa | `stem:guitar` «Guitarra (experimental)», función estimada `base`, mediana MIDI 51, registro Sol2–Fa4 dentro del piano | Necesita un nombre neutral y una hipótesis revisable |
| Fuentes vacías | Batería y voz: `presence = silent` | Ocultarlas del mapa e indicarlas como «no detectado» |
| Ruido de eventos | 160 eventos en Story: 60 entradas, 54 salidas | El parpadeo de actividad no es un acontecimiento musical: hay que filtrar por duración mínima |
| Segmentación | 12 secciones, `A B B′ … B″″″″ C … D`; una sola sección de 138 s | Etiquetas ilegibles y granularidad irregular: hacen falta regiones compositivas (agrupación) y subdivisión fiable |
| Motivos duplicados | 28 motivos: 8 en «Otros», 8 en YourMT3+, 5 en Piano, 5 en «Notas de la mezcla», 2 en Bajo | La identidad de motivo hay que calcularla sobre elementos, no sobre pistas |
| Transformación tímbrica | Entre 0:08–0:48 y 3:58–5:04: centroide 1102 → 1037 Hz, bandas iguales (±0,7 dB) | No hay cambio medible: la interfaz debe decirlo, no ilustrarlo |

## 3. Problemas de producto confirmados

1. **La unidad visible es la pista técnica**, no el elemento musical. `TrackOut` mezcla en una sola lista fuentes
   (stems), transcripciones alternativas e instrumentos candidatos.
2. **La navegación es un catálogo de analizadores**: 20 iconos en `WorkspaceRail`, cada uno con un nombre técnico
   («Radiografía», «Hábitat», «Telar»).
3. **No hay nivel «composición»**: el timeline clásico empieza con formas de onda y notas (nivel 4) y los labs empiezan
   con métricas (nivel 5).
4. **Escuchar algo concreto cuesta varios pasos**: elegir fuente, solo/mute, bucle y reproducir. El contrato
   `ListenStep` ya resuelve esto, pero solo lo usan el mentor y las escenas.
5. **Hay dos mecanismos de restauración** (`listening` y `sceneStack`) que no cubren vista, selección y granularidad.
6. **La documentación está desfasada**: DESIGN_SYSTEM.md describe el tema claro editorial anterior, pero los tokens
   actuales son de tema oscuro con acento violeta.

## 4. Mapa de reutilización

| Pieza | Decisión | Notas |
|---|---|---|
| Motor de análisis, modelos y caché | **Conservar** | Sin cambios |
| `story.py` (`_section_map`, eventos) | **Adaptar** | Fuente de las regiones y de qué permanece o cambia; filtrar el parpadeo |
| `layers`, `register`, `development`, `voices`, `motifs_lab` | **Conservar** como analizadores | Pasan a consumir elementos además de pistas |
| `overlay.py` | **Extender** | Nuevas correcciones `element.*` (renombrar, agrupar, separar, ocultar, confirmar) |
| `taxonomy.py`, funciones | **Conservar** | Funciones por elemento; colores por elemento |
| AnalysisPresentation | **Extender** | Añadir `view`, `granularity`, `elementIds`, `regionId`, `visibleLayers`, `return` |
| `orchestrator.ts`, `attention.ts`, companion | **Conservar y reconectar** | Se dibujan sobre el mapa en lugar de sobre labs |
| `player` + `listening` | **Refactorizar** | Un único `usePlaybackFocus` (escucha contextual + instantánea + volver) |
| `sceneStack` + `listening.remember` | **Unificar** | Una sola instantánea de contexto |
| Timeline clásico (`TimelineView`, `TrackLane`) | **Reorganizar** | Pasa a Laboratorio › Arreglo (nivel 4) |
| 24 labs | **Reorganizar y evolucionar** | Laboratorio con cabecera común (qué, para qué, región, leyenda, escuchar, limitaciones) |
| `WorkspaceRail` | **Sustituir** | Por la navegación de cinco intenciones |
| Mentor, MCP, Research, Hypothesis, Identity, Connect | **Conservar** | Nuevas lecturas semánticas en herramientas existentes cuando se pueda |
| Capa de elementos e ideas | **Crear** | Analizador `elements` + overlay (§ PROPOSAL 4) |
| Mapa de composición, inspector musical y componentes de gramática | **Crear** | SVG/DOM, pocos nodos |
| Coincidencia de notas entre fuentes | **Investigar** | Necesaria para proponer agrupaciones con evidencia |
| Subdivisión de secciones largas | **Investigar** | La sección de 138 s necesita una segmentación jerárquica |
| Validación con SynthMate nativo | **Bloqueada** | Falta un proyecto nativo real (caso A) |
