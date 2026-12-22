# Rediseño integral — registro de progreso

Checkpoint persistente. Si se pierde el contexto, retomar desde aquí. Requisitos: prompt de rediseño (fase 1) +
mandato de implementación autónoma (2026-12-22), [AUDIT.md](AUDIT.md), [PROPOSAL.md](PROPOSAL.md).

## Referencia inicial (2026-12-22, commit bb8a849)

- `make test`: ruff y eslint sin errores, vue-tsc correcto, pytest 298 passed, vitest 77 passed.
- Los tests que abren puertos y Chrome (Playwright) se ejecutan fuera del sandbox.

## Datos privados

- `docs/design/prototype/index.html`, `data-*.json` y `shots/` se generan en local (`build.py`) y están en `.gitignore`.
- Las capturas de la app con canciones reales van a `docs/redesign/shots-local/` (también ignorado). Las capturas
  versionadas usan fixtures sintéticos.

## Fases

| Fase | Estado | Notas |
|---|---|---|
| 1 · Auditoría y propuesta | Hecha | Aprobada |
| 2 · Flujo vertical | Hecha | Intenciones, mapa SVG, inspector, escucha enfocada, niveles 4–5, URL, «Volver al contexto anterior». Verificado con «20:17» en una instancia aparte sobre una copia de los datos |
| 3 · Semántica | Hecha | Motor `semantic/`, analizador `composition` v4, correcciones `element.*` con conflictos y reconciliación tras reanálisis (`test_composition.py`) |
| 4 · Horizontal | Hecha | `composition-compare` (permanece/cambia/aparece/regresa/desaparece/indeterminado) con escucha A/B; capas reales; zoom; acontecimientos con ausencia adaptativa (65 → 51 en «20:17») y texturas como menores |
| 5 · Vertical | Hecha | `composition-vertical`: registro, actividad, coincidencia/turnos/relevo, registro compartido ≠ identidad, movimiento entre ataques, figura/fondo como interpretación. Vista Voces |
| 6 · Lenguaje y sonido | Hecha | `composition-language` (4 ponderaciones, tonalidad por región, bloques sin cruzar N, ideas con notas reales de la representación que las detectó) y `composition-sound` (fuente explícita; silencio → indeterminado). Vista Lenguaje |
| 7 · Aprendizaje y MCP | Hecha | Escenas con `view` validado contra la lectura (mapa, Voces, Lenguaje; resalte y capas; se restauran). Focus del companion unificado con la instantánea de exploración. MCP: `get_composition_map`, `analyze_coexistence`, `analyze_material`, `compare_sound`; `compare_regions` ampliado. 174 herramientas por introspección. Flujo de mentor externo y caso nativo A probados |
| 8 · Laboratorio | Hecha | Rail con texto agrupado por pregunta musical (estructura, capas, material, sonido, investigar, en directo, escucha guiada). Encabezado común `LabContext` (región y elemento de la exploración, «Volver al mapa»). e2e adaptadas a la vista inicial «Composición»: 11/11 |
| 9 · Consolidación | Hecha | Casos B, D y límite (`test_semantic_cases.py`), recorridos E2E (`composition.spec.ts`), revisión visual con «20:17» y 7:07 en ambos temas, contraste AA de `--text-3`, rendimiento (60 fps al reproducir, sin tareas largas) y documentación |

## Decisiones

- El orden se adapta: el modelo semántico (fase 3) es una dependencia del flujo vertical, así que se construye su
  núcleo primero, en el motor y con pruebas sin pesos. La fase 2 lo consume.

- Las pruebas visuales con canciones reales no tocan la base de datos del usuario: se copia la base (`.backup`), los
  proyectos y la caché de la canción a la carpeta temporal de la sesión y se arranca otra instancia en el puerto 8790.
  La instancia del usuario (8765) no se toca.
- `listening.remember/restore` y la pila de escenas se unifican en la instantánea de exploración
  (`stores/exploration.ts`). El Focus del companion también (fase 7).
- Voces y Lenguaje muestran, hasta las fases 5–6, accesos reales a los labs que responden esa pregunta.

- Hallazgo con «20:17»: el tramo central de 0:08–0:48 del stem de piano está casi en silencio (−86.8 dB). La
  comparación de timbre lo declara indeterminado en vez de afirmar un cambio. Las ideas se leen en la
  representación que las detectó (YourMT3), no en el stem principal, porque sus notas no coinciden.

- Bugs encontrados por las e2e y corregidos en la fase 8: la lectura semántica se pedía durante el primer análisis
  (422); «Abrir herramienta» del manual volvía a «Composición» al limpiar la query; una escena del recorrido dejaba
  una instantánea que la escucha guiada heredaba (volvía a 0:00); la barra de vista desbordaba bajo el inspector.

- Fase 9: las pistas MIDI no tenían actividad medida y sus elementos salían sin apariciones; ahora se derivan de sus
  notas. Intro no seleccionaba un carril sin apariciones. Las flechas de un carril también movían el cursor ±5 s (los
  atajos globales ya respetan `defaultPrevented`). Con 9–12 elementos se ocultaba el subtítulo que distingue carriles
  homónimos.
- Grabación de 7:07 (sin identificar, metadatos intactos): 14 elementos (10 principales), 14 regiones, 8 ideas y 68
  acontecimientos, con pulso incierto. YourMT3 la reparte en varios programas que no se fusionan porque sus notas no
  coinciden: es coherente con la regla conservadora y queda a la corrección del usuario.

## Bloqueos reales

- No hay ningún proyecto nativo real de SynthMate: se valida con fixtures conformes al contrato.
