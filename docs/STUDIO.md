# MusicLens Studio v1

## Probarlo en dos minutos

Desde cualquier canción abre **Studio**, junto a las cinco intenciones. Pulsa **Experimentar**. Escucha el ejemplo. Alterna Do y La con el teclado, aísla bajo y melodía y pulsa **Juntas**. Cambia el eco y vuelve a cero. La melodía permanece igual. Prueba a escribir una segunda vuelta cambiando una sola nota de apoyo. Escape regresa a la canción.

Para trabajar con una propuesta, abre **Comparar**. A es la lectura con tus correcciones, B añade la propuesta. El ámbar representa A y el color de acento representa B. La gráfica recoge las notas afectadas. La escucha incluye el contexto cercano de las pistas correspondientes. Desmarca operaciones y pulsa **Aceptar selección**. Se crea una capa personal independiente. **Desactivar** recupera la lectura anterior a esa capa. **Original** omite también las correcciones clásicas. Las capas activas se eligen por ventana y se reinician al salir. Los datos se conservan.

Una escena se puede guardar antes de abrirla. **Descartar** la retira de la bandeja. La bandeja se actualiza al abrirse y cada 12 segundos con la ventana visible. Las escenas guardadas siguen disponibles al desconectar el cliente. La autorización de cambios de capa en vivo se reinicia al salir. El permiso de reproducción del mentor se gestiona aparte.

## Auditoría e integración

La base revisada fue 26d0928. El informe de las nueve fases describía el mapa y la enseñanza existentes. Las 174 herramientas ya incluían comparación de regiones, dirección con confirmación, guiones, identidad, hipótesis, investigaciones y checkpoints. El estado de escucha declarado de ResearchSession era global. Studio añade negociación por cliente y proyecto. Las escenas existentes permitían dos paneles registrados. El campo opcional interactive añade composición local y conserva la validación del resto de AnalysisPresentation.

La migración Alembic 0008 se ejecuta al arrancar. studio_records usa proyecto, tipo, clave y revisión como clave primaria, con borrado en cascada. El contenido de una escena permanece en Presentation. La bandeja registra estado y análisis asociado. La consulta recupera hasta 100 escenas y 100 revisiones recientes y omite las operaciones MIDI hasta abrir la comparación. Las revisiones de propuesta son inmutables. Una actualización envía el conjunto de operaciones de la nueva revisión y expectedRevision. El motor y los archivos originales permanecen intactos. Una carrera de escritura se rechaza por clave única. El hash de audio y el run marcan lecturas desactualizadas. Para reasignar, consulta los nuevos ids y crea una propuesta nueva citando parentLayerId.

Song resuelve correcciones, después las operaciones de las revisiones en orden. La cabecera x-musiclens-layers admite original o una lista de id@revision. Se rechazan referencias compartidas entre capas. La caché de analizadores incluye la selección. Los motivos de origen se ocultan al variar notas. El audio, el perfil acústico, la estimación tonal y los indicadores del pipeline conservan su procedencia. No se repite el pipeline. Las capas descriptivas se inspeccionan en la comparación. Los datos nativos provienen de Connect y el contexto documentado se enlaza por ResearchSession.

## Contrato MCP

Lee musiclens://schema/analysis-layer, musiclens://schema/presentation y musiclens://schema/interactive. El [prompt listo para usar](MENTOR_GUIDE.md) resume el método. Reemplaza PROJECT por el UUID devuelto por list_projects y las referencias por ids obtenidos en la misma canción.

1. Llama a get_analysis_capabilities con projectId, clientId y capabilities opcional. structured, audio, images, midi, search, generation y tools son booleanos o null. El identificador es declarado por el cliente y no prueba su identidad.
2. Usa get_analysis_catalog, get_project_context, analyze_region, get_analysis_evidence y get_notes. get_musical_excerpt recibe projectId, clientId, trackKey, start y end en segundos y format events, svg, midi o audio. Máximo 10 s y 512 notas. MIDI se entrega en base64, SVG contiene solo rectángulos generados localmente.
3. Para audio declara audio=true. Un recibo privado de cinco minutos queda pendiente hasta que el usuario autorice la pista y el intervalo en Studio. collect_audio_excerpt consume projectId y receipt una vez y entrega un bloque MCP audio/wav PCM16. Hasta dos canales a 96 kHz. Solo clientes capaces de leer ese bloque pueden aprovecharlo. El permiso se aplica también a stems y pistas nativas con audio disponible. No se comparte el archivo completo por defecto. El campo heard permanece falso. Solo tras analizar el material declara client-declared-audio en la capa.
4. save_analysis_layer valida y guarda. compare_analysis_layers sin layerId enumera revisiones. Con layerId y revision devuelve operaciones y diferencias paginadas mediante offset y limit. Para comparar dos propuestas añade compareToLayerId y, si corresponde, compareToRevision. activate_analysis_layer requiere seguimiento de capas autorizado. Sin layerId vuelve a la lectura personal, con original=true vuelve al análisis inicial.
5. get_presentation_catalog entrega el esquema y los límites. transform_musical_example valida o transforma un ejemplo. validate_presentation, prepare_presentation y present_analysis reciben el mismo objeto presentation. get_presentation_status consulta projectId y presentationId. prepared, delivered, opened, playing, completed, discarded y error se refieren a la experiencia. La entrega indica recepción en bandeja. El bus de dirección en vivo tiene su propia confirmación. restore_workspace devuelve el contexto de la escena.
6. Usa create_research_session y update_research_context para entrevistas, álbum, autor, instrumentación, técnicas y referencias con fuentes y limitaciones. Vincula sus ids en externalContextRefs y researchSessionId. El contexto no cambia ProjectIdentity.

## Ejemplos completos

Propuesta parcial con dos operaciones independientes para save_analysis_layer. Sustituye la pista y ambos ids. Usa validateOnly primero y repite con false para conservarla.

```json
{"projectId":"PROJECT","validateOnly":true,"draft":{"author":"Mentor","modelName":"cliente local","title":"¿Hay una duplicación de octava?","methodology":"Contrastar alturas y ataques en la misma pista","auditoryAccess":"structured","limitations":["La transcripción puede confundir parciales"],"operations":[{"domain":"notes","trackKey":"TRACK","op":"transpose","targets":["NOTE1"],"semitones":-12},{"domain":"notes","trackKey":"TRACK","op":"remove","targets":["NOTE2"]}]}}
```

Escena para prepare_presentation. Las duraciones y los inicios del ejemplo usan pulsos. Los huecos son silencios. El bajo cambia en la voz cero. Una variable enlaza teclado, sonido, texto y dibujo.

```json
{"presentation":{"projectId":"PROJECT","title":"¿Dónde descansa la melodía?","interactive":{"schemaVersion":1,"layout":"columns","variables":{"bass":36},"example":{"tempo":96,"notes":[{"beat":0,"duration":4,"pitches":[36],"instrument":"base"},{"beat":0,"duration":2,"pitches":[64,67],"voice":1},{"beat":2,"duration":2,"pitches":[67,71],"voice":1}]},"blocks":[{"type":"PianoRoll","span":2},{"type":"PianoKeyboard","bind":"bass","audition":true},{"type":"ChordDiagram"},{"type":"TextExplanation","text":"Bajo {bass}. Compara Do y La antes de decidir."},{"type":"ABComparison"}]}}}
```

Hipótesis de arpegio con delay para Says. El ejemplo es inventado. Cambia el intervalo por el investigado y sustituye los pulsos por los ataques principales que hayas justificado. Compara primero los eventos originales con la capa de notas principales y luego la mezcla con A y B. Una repetición escrita o una segunda voz también pueden explicar el patrón.

```json
{"presentation":{"projectId":"PROJECT","title":"¿Se repite el gesto o su eco?","region":{"start":2,"end":8},"interactive":{"layout":"comparison","variables":{"delay":0.35},"example":{"tempo":100,"repeats":2,"notes":[{"beat":0,"duration":0.35,"pitches":[60]},{"beat":1,"duration":0.35,"pitches":[67]},{"beat":2,"duration":0.35,"pitches":[64]}]},"blocks":[{"type":"PianoRoll","title":"Ataques principales hipotéticos"},{"type":"ABComparison","title":"Sin efecto y con efecto"},{"type":"ParameterSlider","title":"Eco en segundos","bind":"delay"},{"type":"ExerciseCard","text":"¿Se conserva la distancia entre ataque y respuesta?"}]}}}
```

## Seguridad y extensión

El intérprete admite 32 bloques y 512 notas expandidas. Los datos viajan como JSON validado. Los textos se interpolan en Vue. No se aceptan instrucciones ejecutables ni markup activo. Las primitivas y puntos XY usan coordenadas 0–100. Las curvas reciben valores muestreados. El teclado cubre Do a Do, MIDI 36–48. Las escenas con step comparten el estado entre pasos. El sintetizador usa scheduleNote y su propio contexto temporal para ejemplos independientes, pausa el transporte y libera recursos al cerrar.

Una futura extensión para algoritmos de composición podría implementar render(input: FrozenSnapshot, budget: Limits) → Interactive. El proceso aislado recibiría solo una copia autorizada y acotada, sin red, archivos, DOM, credenciales ni acceso al bus. El host limitaría tiempo, memoria y salida, cancelaría el proceso y volvería a validar el resultado antes de mostrarlo. No existe hoy un ejecutor de código externo.

## Cobertura y límites

- A, B, C, E, F y J tienen pruebas de contrato o navegador en test_interactive.py, interactive.test.ts, composition.spec.ts y research.spec.ts. La entrega de audio se prueba con una fuente sintética. Queda validar la percepción de un cliente multimodal real.
- D comprueba una simplificación y una variante de delay sintéticas. No se ha identificado ni analizado una grabación real de Says.
- G y H usan el comparador de regiones, las vistas de voces y bloques por pista. La prueba de escenas comprueba referencias y persistencia. El aislamiento acústico depende de los stems existentes.
- I sigue el flujo Connect sobre copias. Véase [validación nativa](SYNTHMATE_VALIDATION.md). Falta una transferencia musical con un proyecto real autorizado.
- La resolución directa cubre notas, pistas, acordes, secciones, tonalidad global, motivos, nombres de elementos y regiones, agrupaciones por pista y parte de los pulsos. Otros dominios admiten objetos descriptivos, referencias, atributos y curvas en la comparación. No todos sustituyen las salidas especializadas de cada laboratorio. Los cambios de notas no generan automáticamente nuevos motivos ni reestiman la tonalidad. El alcance complete expresa cobertura declarada y requiere operaciones explícitas.
- Las gráficas comparten primitivas. No hay editor de partitura, reconocimiento nuevo de acordes ni análisis espectral adicional en el navegador. El eco es una repetición filtrada. No se ha medido el rendimiento con modelos grandes ni en una sesión prolongada.
