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
| 2 · Flujo vertical | En curso | |
| 3 · Semántica | Pendiente | |
| 4 · Horizontal | Pendiente | |
| 5 · Vertical | Pendiente | |
| 6 · Lenguaje y sonido | Pendiente | |
| 7 · Aprendizaje y MCP | Pendiente | |
| 8 · Laboratorio | Pendiente | |
| 9 · Consolidación | Pendiente | |

## Decisiones

- El orden se adapta: el modelo semántico (fase 3) es una dependencia del flujo vertical, así que se construye su
  núcleo primero, en el motor y con pruebas sin pesos. La fase 2 lo consume.

## Bloqueos reales

- No hay ningún proyecto nativo real de SynthMate: se valida con fixtures conformes al contrato.
