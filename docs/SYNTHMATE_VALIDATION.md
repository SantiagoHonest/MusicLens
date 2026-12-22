# Validar la lectura semántica con un proyecto real de SynthMate (caso A)

Estado: **pendiente**. Ya existe la prueba con una fixture conforme al contrato `musiclens-connect` 1.0
(`apps/api/tests/test_connect.py::test_native_composition_keeps_layers_as_elements`). Todavía no hay ningún proyecto
nativo real en la biblioteca. Una fixture no se presenta como integración verificada.

## Qué se quiere comprobar

1. Cada capa nativa con notas es **un elemento** con certeza `native`, nombre nativo (`nameSource: native`) y una sola
   representación. No se infiere nada que el proyecto ya diga.
2. Las capas que suenan a la vez no se fusionan, aunque compartan notas: unísono y octava son relaciones.
3. Las regiones, los acontecimientos y las comparaciones usan la actividad nativa.
4. Las escenas del mentor (`present_analysis` con `view`) muestran el mapa, Voces o Lenguaje del proyecto nativo.
5. Las capas que el snapshot declara y no llegan como pista aparecen como ausencia y no se inventan. Observación
   previa: la capa «Extra» de la revisión 41 de la fixture no se analiza como pista.

## Procedimiento

1. En SynthMate, crea una composición corta (1–2 min) con estas capas: un ostinato que dure toda la pieza, una capa
   que entre a mitad, otra que se retire y regrese, y una que doble a otra a la octava.
2. Empareja MusicLens desde **Ajustes → Conectar SynthMate** y envía el proyecto. Comprueba que llega con
   `sourceType: synthmate`.
3. Espera a que el análisis termine y abre la canción en **Composición**.
4. Comprueba los puntos 1–3 en el mapa y en el inspector de cada elemento (Evidencia → «Representaciones técnicas»).
5. Desde Claude Code, con el servidor MCP:
   `get_composition_map` → `analyze_coexistence` sobre la región donde coinciden las capas dobladas →
   `present_analysis` con `view: {intent: "voices", regionId}`. La ventana debe mostrarlo y responder `presented`.
6. Vuelve con «Volver a la vista anterior» y comprueba que el contexto se restaura.
7. Anota el resultado en `docs/IMPLEMENTATION_STATUS.md` (fila «Validación con SynthMate nativo») y adjunta el id del
   proyecto, nunca su audio.

No hace falta modificar el repositorio de SynthMate para nada de esto.
