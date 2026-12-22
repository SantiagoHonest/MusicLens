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
| 3 · Semántica | Núcleo hecho | Motor `semantic/` (17 pruebas), analizador `composition` v2, correcciones `element.*` con conflictos (pruebas de API). Falta: fixture de reanálisis |
| 4 · Horizontal | En curso | Analizador `composition-compare` y comparación A/B hechos; capas opcionales reales. Falta: ajuste de densidad de acontecimientos |
| 5 · Vertical | Pendiente | |
| 6 · Lenguaje y sonido | Pendiente | |
| 7 · Aprendizaje y MCP | Pendiente | |
| 8 · Laboratorio | Pendiente | |
| 9 · Consolidación | Pendiente | |

## Decisiones

- El orden se adapta: el modelo semántico (fase 3) es una dependencia del flujo vertical, así que se construye su
  núcleo primero, en el motor y con pruebas sin pesos. La fase 2 lo consume.

- Las pruebas visuales con canciones reales no tocan la base de datos del usuario: se copia la base (`.backup`), los
  proyectos y la caché de la canción a la carpeta temporal de la sesión y se arranca otra instancia en el puerto 8790.
  La instancia del usuario (8765) no se toca.
- `listening.remember/restore` y la pila de escenas se unifican en la instantánea de exploración
  (`stores/exploration.ts`). Pendiente: el Focus del companion (fase 7) aún guarda su propia instantánea.
- Voces y Lenguaje muestran, hasta las fases 5–6, accesos reales a los labs que responden esa pregunta.

## Bloqueos reales

- No hay ningún proyecto nativo real de SynthMate: se valida con fixtures conformes al contrato.
