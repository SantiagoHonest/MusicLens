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

Las de lectura son por defecto y devuelven unidades, procedencia, advertencias e ids de evidencia.

| Herramienta | Tipo | Notas |
|---|---|---|
| `list_projects` | lectura | |
| `get_song_overview` | lectura | Punto de partida |
| `get_tracks` | lectura | Funciones estimadas con razones |
| `get_section` | lectura | |
| `get_notes` | lectura | Máximo 120 s por consulta, con paginación |
| `get_chord_progression` | lectura | Grados, inversiones y alternativas |
| `compare_sections` | lectura | |
| `detect_motifs` | lectura | |
| `get_arrangement_events` | lectura | |
| `get_spectral_changes` | lectura | |
| `get_rhythm_analysis` | lectura | |
| `get_evidence` | lectura | |
| `get_selection` | interfaz | Qué está mirando el usuario |
| `highlight_region` | interfaz | No inicia reproducción |
| `solo_tracks` | interfaz | No inicia reproducción |
| `loop_region` | interfaz | No inicia reproducción |
| `seek` | interfaz | No inicia reproducción |
| `create_practice_exercise` | escritura | Sin `confirm=true` devuelve una vista previa |
| `save_annotation` | escritura | Sin `confirm=true` devuelve una vista previa |

Las acciones de interfaz viajan por un bus local, por sesión de ventana, con caducidad y confirmación de entrega en
4 s. Si la app está cerrada, responden «no disponible» en vez de fingir éxito.

Ninguna herramienta da acceso a shell ni a archivos. Títulos, artistas y anotaciones se marcan como datos no
confiables.

**Recursos:**

- `musiclens://projects/{id}/summary`
- `musiclens://projects/{id}/manifest`

**Prompts:** `analizar_arreglo`, `analizar_armonia`, `escucha_guiada` y `transferencia_creativa`.

## Pruebas

`packages/mcp-server/tests/test_mcp.py` usa el cliente del SDK sobre stdio y cubre:

- listado de herramientas, recursos y prompts;
- lecturas y límites de rango;
- confirmación de escritura;
- app cerrada y acceso desactivado;
- ida y vuelta del bus de interfaz contra uvicorn real;
- rechazo 401 del transporte HTTP.

**No probado aquí:** la conexión manual desde Claude Code. No se ejecutó `claude mcp add` para no modificar tu
configuración de usuario. El comando que imprime `make mcp-config` apunta a un ejecutable verificado.
