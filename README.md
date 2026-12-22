# MusicLens

Laboratorio privado para aprender composición a partir de grabaciones. Importas una canción (o grabas una idea),
MusicLens la analiza en tu Mac y te deja escuchar y leer cómo está construida: capas que entran y salen, forma
A/B/A′, acordes con su evidencia, motivos, ritmo y textura. Todo se procesa en local.

La canción se abre en un **mapa de composición**: regiones y elementos musicales, que no son lo mismo que las pistas
técnicas. Desde ahí bajas hasta las notas y la evidencia, comparas regiones, ves cómo conviven las voces y qué
material usa, y escuchas cualquier parte sin perder el sitio. El laboratorio reúne todas las herramientas técnicas,
agrupadas por pregunta. Guía de tareas en el [manual](docs/MANUAL.md) y reglas de la lectura en los
[contratos semánticos](docs/SEMANTIC_CONTRACTS.md).

![Workspace](docs/screenshots/workspace-1440.png)

## Requisitos

- Mac con Apple Silicon (probado en M5, 16 GB) y macOS reciente.
- [uv](https://docs.astral.sh/uv/) (instala Python 3.11 por su cuenta) y Node 22 o superior con npm.
- Unos 2 GB libres para los modelos y espacio para tus proyectos.
- Opcional: [Ollama](https://ollama.com) para el mentor local y Claude Code para el mentor por MCP.

No hace falta Docker, Rosetta ni GPU externa. FFmpeg se usa del sistema si existe; si no, el binario arm64 que trae
`imageio-ffmpeg`.

## Instalación

```bash
make setup      # entornos Python (app y modelos), dependencias web y compilación de la interfaz
make models     # descarga los pesos (~780 MB) tras pedir confirmación y verifica su SHA-256
make doctor     # comprueba arquitectura, memoria, disco, FFmpeg, modelos, MPS y Ollama
make start      # abre http://127.0.0.1:8765
```

`make models` es la única acción que usa internet. También puedes descargar cada modelo desde **Ajustes**.
Sin pesos la app funciona igualmente: usa alternativas (librosa, Basic Pitch) y lo indica en cada resultado.

### Abrirla sin terminal (Mac)

```bash
make app        # crea ~/Applications/MusicLens.app
```

Ábrela una vez con clic derecho → Abrir y arrástrala al Dock. Arranca los servicios, abre una ventana propia de
Chrome y lo cierra todo al cerrar la ventana. Usa la rama que tengas abierta en este repositorio. Si cambió el código
de la interfaz, la recompila al abrir. El botón ↻ de la barra lateral (con un punto cuando hay cambios nuevos) la
recompila y reinicia sin cerrar la ventana. El registro está en `~/Library/Application Support/MusicLens/logs/launcher.log`.

Para desarrollar: `make dev` (API, worker y Vite con recarga en http://127.0.0.1:5273).

Sin `make`: los objetivos del [Makefile](Makefile) son comandos de una línea que puedes ejecutar tal cual.

## Primera canción

1. **Importar canción** (o arrastra un archivo): MP3, WAV, FLAC, M4A o MIDI, hasta 500 MB y 30 minutos.
2. Elige el perfil:
   - **Ligero**: rápido, sin stems.
   - **Estándar**: stems y transcripción.
   - **Profundo**: además 6 stems y transcripciones alternativas.
3. El análisis corre en segundo plano. Los resultados parciales aparecen según termina cada etapa.
   Una canción de 3:30 tarda unos 60–70 s en perfil estándar.
4. En el workspace:
   - Pulsa una sección o arrastra en las pistas para seleccionar.
   - Usa **Espacio** para reproducir y **L** para repetir.
   - El panel inferior tiene piano roll, armonía, ritmo, textura, comparación y notas.
   - El panel derecho (inspector) tiene Elemento, Escena, Experimento, Aprender, Cuaderno y Mentor.
   - Si no sabes por dónde empezar: **Empezar el recorrido** (8 paradas) o **Sesión de 10 minutos**.
   - Los auriculares de la barra abren la **escucha comentada**: la canción entera con comentarios en el momento
     justo; **Investigar** abre la vista que lo explica y **Continuar escucha** te devuelve donde estabas.
   - **Clic derecho** sobre una sección, pista, acorde o descubrimiento: ¿Qué es esto?, escuchar, aislar, comparar,
     investigar, preguntar al mentor o guardar. **?** activa el modo ayuda. El **Manual** está en la barra lateral.

Atajos:

| Tecla | Acción |
|---|---|
| Espacio | Reproducir o pausar |
| L | Bucle de la selección |
| Esc | Quitar la selección |
| + / − / 0 | Acercar, alejar, ver toda la canción |
| ← / → | Mover 5 s |
| ⇧ ← / ⇧ → | Mover un compás |
| 1 / 2 / 3 | Vistas Audio, MIDI y Composición |
| ⌘Z / ⇧⌘Z | Deshacer y rehacer correcciones |
| ? / F1 | Modo ayuda / ayuda del elemento con foco |
| Clic derecho / ⇧F10 | Menú musical del elemento (⇧ + clic derecho: menú del navegador) |

## Mentor

- **Local (Ollama):** abre Ollama y descarga un modelo de 3–8 B, por ejemplo `ollama pull qwen3.5:9b`.
  MusicLens lo detecta y lo usa en la pestaña Mentor. No se descarga nada automáticamente.
  El mentor espera si hay un análisis en curso, para no competir por la memoria.
- **Claude Code por MCP:** `make mcp-config` imprime el comando exacto con rutas absolutas. Detalles en
  [docs/MCP.md](docs/MCP.md). Si usas un modelo remoto, los datos musicales que consulte salen de tu Mac. Puedes
  desactivar el acceso MCP en Ajustes.

## Datos, copia de seguridad y desinstalación

- Los datos viven en `~/Library/Application Support/MusicLens/` (o en `MUSICLENS_DATA_DIR`, ver
  [.env.example](.env.example)): base SQLite, proyectos, caché de análisis, modelos y registros.
- El archivo original nunca se modifica.
- `make backup` guarda en el Escritorio una copia comprimida de la base (copia consistente aunque la app esté abierta),
  los proyectos y la caché de análisis. Excluye los modelos, que se vuelven a descargar.
- Para actualizar: `git pull && make setup`. Las migraciones de la base se aplican solas al arrancar.
- Para desinstalar: borra la carpeta del repositorio y `~/Library/Application Support/MusicLens/`.

## Pruebas

```bash
make test         # ruff, eslint, typecheck, pytest y vitest (sin internet ni pesos)
make e2e          # Playwright contra un servidor real con datos temporales (ver nota)
make test-models  # modelos reales sobre los fixtures; escribe docs/model-evaluation.json
make manual-shots # capturas reales para el manual integrado (apps/web/public/manual/shots)
make connect-crosscheck  # cliente real de SynthMate (../SynthMate, Node 24) contra un MusicLens temporal
```

Nota sobre `make e2e`: Playwright necesita un navegador. Instala Chromium una vez con
`npx --prefix apps/web playwright install chromium`, o usa tu Google Chrome con `PW_CHANNEL=chrome make e2e`.

## Documentación

| Documento | Contenido |
|---|---|
| Manual en la app (`/manual`) | Guía visual con buscador, glosario, atajos y capturas reales |
| [MANUAL](docs/MANUAL.md) | El manual en texto |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Piezas, flujo de datos y decisiones |
| [MODELS](docs/MODELS.md) | Versiones, licencias, pesos y pruebas en ARM |
| [MCP](docs/MCP.md) | Servidor MCP y conexión con Claude Code |
| [DESIGN_SYSTEM](docs/DESIGN_SYSTEM.md) | Tokens, tipografía y componentes |
| [TEST_REPORT](docs/TEST_REPORT.md) | Resultados medidos, rendimiento y limitaciones |
| [IMPLEMENTATION_STATUS](docs/IMPLEMENTATION_STATUS.md) | Matriz de requisitos |
| [SYNTHMATE_EXERCISE](docs/SYNTHMATE_EXERCISE.md) | Contrato de ejercicios |
| [SEMANTIC_CONTRACTS](docs/SEMANTIC_CONTRACTS.md) | Elementos, regiones, ideas y acontecimientos: reglas y casos de validación |
| [SYNTHMATE_VALIDATION](docs/SYNTHMATE_VALIDATION.md) | Cómo validar la lectura con un proyecto real de SynthMate |

## Privacidad y licencias

- La app solo escucha en 127.0.0.1, valida Host y Origin, y exige un token local para cualquier cambio.
- No hay telemetría. La de ONNX Runtime está desactivada.
- Las canciones que analices pueden tener derechos de autor: los ZIP de proyecto solo incluyen audio si lo pides.
- Los pesos de YourMT3+ se entrenaron en parte con datos de uso no comercial: revisa [docs/MODELS.md](docs/MODELS.md)
  antes de redistribuir resultados o pesos.

## MusicLens Studio

Abre **Studio** desde una canción para experimentar con bajo y melodía, comparar interpretaciones o recuperar escenas del mentor. Consulta el [manual de Studio](docs/STUDIO.md) y el [prompt de configuración](docs/MENTOR_GUIDE.md).
