# MusicLens — Experiencia pedagógica e ingeniería inversa musical
## Documento maestro de evolución del producto para Claude Code · v2.0

**Ámbito:** repositorio existente de MusicLens. **Entorno:** Mac Apple Silicon M5, 16 GB de RAM. **Idioma principal:** español. **Entrega:** implementación integral, local-first, comprobada con datos reales.

Este documento consolida y sustituye los tres encargos recientes de revisión pedagógica, Listening Companion y dirección temporal de la atención. No sustituye la arquitectura original ni el contrato SynthMate Connect: deben conservarse y evolucionar de forma compatible. No se requiere volver a implementar la aplicación desde cero.

## 0. Mandato de ejecución

Actúa como un equipo autónomo de Product Design, UX/UI de software musical, ingeniería frontend/backend, procesamiento digital de audio, MIR, composición, pedagogía, MCP y QA.

Lee íntegramente este documento, el manual actual (docs/MANUAL.md), las instrucciones del repositorio y la implementación real. Audita las rutas A–J y N1–N10, modo Estudio, analizadores, catálogo de visualizaciones, transporte, experimentos, cuaderno, AnalysisPresentation, Scene Orchestrator, MCP y SynthMate Connect. Verifica qué está implementado, qué está incompleto y qué es únicamente documentación. No presupongas que los nombres o capacidades de este documento coinciden exactamente con el código actual.

Conserva lo que funciona; no dupliques motores, datos, visualizaciones ni rutas. Haz cambios compatibles, migraciones y pruebas de regresión. Mantén Vue/Quasar/TypeScript, Python/FastAPI y persistencia local si son los componentes vigentes. No introducir infraestructura de pago, publicar datos ni modificar otro repositorio sin autorización. Si SynthMate está disponible, utiliza su contrato real y prueba la integración; si no, no declares verificada la parte cruzada.

Realiza toda la actualización como un único encargo autónomo, sin solicitar aprobaciones intermedias salvo permisos imprescindibles o acciones irreversibles. Ordena el trabajo internamente, mantén IMPLEMENTATION_PROGRESS.md y continúa hasta entregar la versión final utilizable. No entregues únicamente un plan, una landing, mockups o una demostración. Las limitaciones reales deben quedar visibles tanto en UI como en documentación. No simules análisis ni declaraciones de éxito.

## 1. Visión y usuario

MusicLens es un laboratorio personal para aprender composición mediante la ingeniería inversa de canciones de referencia y el análisis nativo de creaciones en SynthMate. El usuario es músico autodidacta, toca piano y guitarra, conoce acordes, inversiones, escalas y modos. Le interesan electrónica orgánica, minimalismo, ambient, neoclásica, lo-fi y neo-soul; referentes: Nils Frahm, Ólafur Arnalds, Kate Simko, Kiasmos, Bonobo, Jon Hopkins, Rival Consoles, Philip Glass y afines.

Dificultades prioritarias: transformar una idea o loop en una composición completa; reconocer qué permanece y qué cambia; construir capas con funciones diferenciadas; hacer convivir voces sin sensación de caos; desarrollar motivos y variaciones con identidad; construir transiciones; comprender la armonía modal; crear movimiento sin cambiar de acordes; utilizar sonoridad, registro, dinámica, silencios y textura como material compositivo.

No queremos dominar veinte gráficas por sí mismas. Queremos aprender a reconocer decisiones musicales, escuchar sus efectos, experimentar y aplicar principios en creaciones originales. No inferir el proceso creativo ni la intención privada del artista a partir de un master. Las composiciones propias sí pueden estudiarse a través de su historial real si existe.

Ciclo de valor: escuchar → observar → formular hipótesis → desmontar → comprobar → comprender → experimentar → crear → revisar. La ayuda debe disminuir a medida que el usuario aprende. No puntuar la calidad artística de las piezas ni tratar repetición, disonancia, solapamiento o paralelismos como defectos universales.

## 2. Arquitectura de experiencia: distinguir cuatro espacios

| Espacio | Función |
|---|---|
| Exploración libre | Workspace y laboratorios sincronizados; preguntas espontáneas, selección, escucha, análisis y experimentación. Es el uso principal. |
| Recorrido de análisis guiado | Investigar una composición mediante preguntas y tareas interactivas adaptadas a sus datos. |
| Escucha comentada (Listening Companion) | Escuchar de principio a fin con comentarios temporizados; detenerse voluntariamente a investigar y regresar al flujo. Uso complementario. |
| Manual y ayuda contextual | Aprender el manejo y significado de controles, gráficas y conceptos. No confundir documentación con la lección en el proyecto activo. |

El mentor IA es transversal, no un cuarto motor de análisis ni un requisito. El cuaderno y los ejercicios consolidan los aprendizajes. SynthMate es el instrumento de práctica. Las vistas deben compartir proyecto, revisión, regiones, capa, transporte, identidad visual y evidencia.

Mantener las herramientas existentes accesibles. Evitar menús duplicados: revisar la convivencia de Estudio, Aprendizaje guiado y Recorrido. El modo Estudio breve puede ser una sesión de diez minutos del mismo sistema, no una arquitectura paralela.

## 3. Modelo pedagógico transversal

Las cinco perspectivas siguientes organizan preguntas, descubrimientos, recorridos y visualizaciones; no sustituyen los analizadores actuales ni fuerzan a que cada pieza posea todos los fenómenos.

### 3.1 Horizontal: la música como historia
- Idea inicial, forma, secciones, frases, hilo conductor, acontecimientos, entradas y salidas, desarrollo, permanencia, variación, cambios de función, transiciones, clímax y cierre.
- Escala macro (pieza), media (sección/frase), micro (patrón, notas, ataque o cambio tímbrico).
- Preguntas: ¿qué permanece?, ¿qué cambia?, ¿cómo se obtiene variedad?, ¿cómo se transforma un loop en una canción?, ¿qué cambia sin añadir nuevas pistas?
- Herramientas: X-Ray, arreglo, Evolution Lab, Motif DNA, Transition Microscope, Negative Space, escenas e historial nativos.

### 3.2 Vertical: convivencia musical
- Distinguir stem, instrumento, pista, voz y función. Una capa puede tener varias voces y cambiar de función; un stem residual puede contener varios instrumentos.
- Registro, relaciones interválicas, voicings, armonía, modalidad, movimiento de voces, contrapunto, actividad, ataques, duraciones, pulso, silencios, textura, intensidad, solapamiento espectral y protagonismo estimado.
- Preguntas: ¿cada capa aporta algo distinto?, ¿cómo se turnan?, ¿qué relación tienen sus ritmos?, ¿hay contraste o posible enmascaramiento?, ¿qué sucede al quitar una pieza?
- Herramientas: Anatomy, Musical Weave, Voice Flow, Rhythm Microscope, Harmonic Atlas, Frequency Habitat, Layer Ecology.

### 3.3 Generativa: cómo una idea produce una obra
- Motivos, células, ostinatos, patrones, secuencias, frases, contorno, ritmo, intervalos, repetición literal, transposición, fragmentación, inversión cuando sea identificable, expansión, contracción y recontextualización armónica.
- Mostrar apariciones relacionadas, diferencias, ejemplos y evidencia; permitir etiquetar o corregir agrupaciones.
- Preguntas: ¿cuánto material nuevo aparece?, ¿qué deriva de una idea anterior?, ¿cómo cambia sin perder identidad?
- Herramientas: Motif DNA, piano roll, Voice Flow, Loop Evolution, Evolution Lab.

### 3.4 Sonora: el timbre también compone
- Ataque, decaimiento, envolvente, espectro, armónicos, ruido, brillo estimado, flux, dinámica, espacio estéreo, transitorios, textura, evolución sonora y efectos potenciales.
- Distinguir registro de notas de distribución energética por frecuencia.
- En MP3 medir efectos audibles, sin afirmar recuperar parámetros originales. En SynthMate relacionar los parámetros reales (filtros, LFO, operadores FM, feedback, envolventes, efectos y routing) con renders y mediciones. Solo atribuir causalidad cuando la comparación controle variables de forma razonable.
- Preguntas: ¿cómo cambia el carácter de un patrón estable?, ¿cómo se diferencia una capa de otra?, ¿cómo se utiliza el sonido como desarrollo?
- Herramientas: Sound Lab, Frequency Habitat, Synth Anatomy, Energy Landscape y comparador.

### 3.5 Perceptiva: cómo funciona la experiencia de escucha
- Unidad/variedad, continuidad/contraste, figura/fondo, expectativa/sorpresa, estabilidad/movimiento, presencia/ausencia, tensión/resolución.
- Son hipótesis interpretativas contextualizadas, no métricas objetivas universales. Usar factores separados (armonía, dinámica, densidad, novedad, ritmo, registro, timbre), escucha y experimentos.
- Preguntas: ¿por qué puede percibirse una voz como protagonista?, ¿por qué una variación pequeña resulta significativa después de repetir?, ¿qué efecto tiene el silencio?
- Herramientas: combinar todas según el caso.

La armonía, modalidad, ritmo, groove, melodía, contrapunto y dinámica mantienen su profundidad individual dentro de las cinco perspectivas. Evitar reducir una pieza modal o ambient a una estructura pop, tonalidad mayor/menor, 4/4 o cadencias funcionales forzadas.

## 4. Composition Insights — descubrimientos compositivos

Implementar o evolucionar una capa transversal sobre Analysis Registry, Evidence Store y el sistema de hallazgos existente. Un insight traduce un fenómeno comprobable en una oportunidad pedagógica; no es una métrica aislada ni una explicación genérica.

Registro versionado de técnicas con ID, concepto, pregunta, entradas y dependencias, condiciones de detección, método, contraejemplos, límites, evidencia requerida, vistas compatibles, secuencia sonora, preguntas, experimentos y transferencia. Incluir como mínimo:

- Desarrollo mediante transformación tímbrica.
- Movimiento con armonía estable.
- Conservación y variación de motivos.
- Recontextualización de un patrón.
- Alternancia del protagonismo.
- Contraste y complementariedad por registro.
- Complementariedad rítmica entre voces.
- Posible redundancia o enmascaramiento.
- Repetición y expectativa.
- Cambios de densidad.
- Contraste por silencio.
- Entradas, salidas, anticipaciones y transiciones.
- Expansión y reducción de material.
- Continuidad entre escenas.

Cada hallazgo instanciado: ID de técnica, proyecto/revisión/run, rango, pistas/voces/patrones, hechos observados, evidencia referenciable, hipótesis musicales alternativas, procedencia, método/versión, incertidumbre, explicación breve y ampliada, acción sonora, visualización, experimento y transferencia. Si la evidencia no permite confirmar la relación, ofrecer una pregunta de investigación o no emitir el hallazgo. No inventar confianza calibrada ni un score de calidad musical. Persistir correcciones del usuario y permitir actualizar hallazgos sin perder anotaciones. Distinguir lo que cambió en el audio, lo que cambió en la configuración y lo que se interpreta.

Ejemplo hipotético: compases 17–24, progresión estable + incremento de ataques + cambio medido de brillo. Hipótesis: el avance puede relacionarse con ritmo y timbre; comprobar comparando dos regiones, escuchando base y ostinato, igualando niveles cuando proceda y modificando una variable en una variante original. Principio transferible: el desarrollo no exige acordes nuevos. Nunca emitir este comentario si la composición no aporta esas evidencias.

## 5. Composition Story y Composition Relationships

Crear o evolucionar dos experiencias de alto valor usando laboratorios y componentes existentes; no añadir dos motores nuevos.

**Story:** timeline de acontecimientos significativos, mapa global, zoom macro/medio/micro; comparar regiones A/B, asociar motivos y apariciones; responder qué se mantiene, aparece, desaparece, cambia de registro, ritmo, armonía, sonido, mezcla o función. Seleccionar acontecimiento abre rango, evidencia, visualización y escucha. Diferenciar cambio puntual y gradual. En SynthMate incluir revisiones, loops, escenas nativas, activaciones efectivas e historial de creación.

**Relationships:** seleccionar dos o más capas/voces y combinar Telar, Flujo de voces, Hábitat de frecuencias, Ritmo, Armonía y Ecología de capas. Mostrar pares relevantes, relación temporal, registro, notas, ataques, posibles solapamientos, contrastes y función. Permitir escuchar por separado, juntas, con/sin la capa, añadir progresivamente, volver al master, comparar alternativas. No convertir una matriz de coincidencias en diagnóstico de mala composición. Mostrar ejemplos y evidencia localizada.

Ambas perspectivas accesibles desde workspace, insights, recorrido, MCP y escucha comentada. La selección de un hallazgo no debe alterar por sí sola el audio.

## 6. Recorrido completo e itinerarios

Sí, crear un Recorrido completo que reutilice A–J y N1–N10 como itinerarios independientes, sin duplicar contenidos. Las ocho paradas son una secuencia preferente, adaptable a cada canción:

1. Escuchar y orientarse: primera escucha libre, carácter, movimiento, cambios percibidos; mapa global.
2. Descubrir la idea fundamental: motivo, ostinato, progresión, textura o principio organizador; elegir hipótesis o admitir múltiples ideas/ausencia de centro.
3. Desmontar la composición: piezas, funciones, fuente, aislamiento y reconstrucción progresiva.
4. Comprender cómo conviven: relaciones verticales, registros, voces, ritmo y espacio; comparación y experimentos de una variable.
5. Investigar lenguaje musical: armonía, escalas/modos candidatos, voicings, conducción, patrones, frases y motivos.
6. Comprender desarrollo: qué permanece y cambia, del loop a la canción, variaciones y estructura.
7. Comprender expresividad: timbre, dinámica, contraste, silencios, tensión y transiciones.
8. Experimentar y componer: extraer técnicas transferibles, diseñar ejercicio original, crear en SynthMate, comparar el resultado y registrar aprendizaje.

Cada parada declara objetivo, preguntas, requisitos de datos, evidencias, vistas, escucha, actividad, experimento, transferencia y resultado observable. El motor propone ejemplos representativos basados en datos y permite elegir otros. Si falta información, adaptar o saltar la actividad con explicación. Una canción sin pulso fiable no debe forzar tareas de compases; sin stems no se puede prometer aislamiento. Conservar progreso, permitir saltar, volver, profundizar, reanudar y cambiar de itinerario.

Metodología adaptable: pregunta → escuchar sin revelar → hipótesis del usuario → evidencias → representación → escucha aislada → comparación → experimento → explicación → transferencia. No convertir los diez pasos en un formulario obligatorio ni dar un concepto por aprendido porque abrió un gráfico. Ejercicios de reconocimiento: qué entra/sale, qué permanece, qué cambia de registro/ritmo/timbre, de dónde surge el movimiento. Permitir respuesta mental, libre u opciones cuando tengan evidencia. Aprender no es aprobar un test rígido. Ofrecer reescucha sin ayuda para comprobar progreso.

Al terminar primer análisis, invitar discretamente a iniciar el recorrido; descartable y recuperable. Ofrecer una sesión abreviada y rutas temáticas. El recorrido abre las vistas, prepara regiones y escucha dentro del workspace, no redirige continuamente a /manual.

## 7. Listening Companion — escucha comentada

Experiencia opcional y secundaria al workspace libre. Funciona con audio importado, MIDI (reproducción reconstruida etiquetada), proyectos y renders SynthMate, sesiones capturadas y variantes/revisiones. Debe funcionar sin IA generativa; con IA por MCP, el mentor puede seleccionar y personalizar descubrimientos y construir la sesión de antemano.

Objetivo: escuchar la pieza entera disfrutándola, con observaciones visuales breves en momentos musicalmente útiles. Si un descubrimiento interesa, profundizar sin perder el contexto. Ninguna intervención debe pausar automáticamente, cambiar fuente, mezcla, volumen, región, velocidad o abrir un layout disruptivo en la modalidad predeterminada.

Dos ejes de configuración, no seis interfaces diferentes:
- Estilo pedagógico: **Inmersiva** (predeterminado, comentarios breves, nada de pausas automáticas), **Acompañada** (explicaciones y comparaciones ampliables, pausas solo si opta por ellas), **Entrenamiento auditivo** (preguntas antes de revelar; pausas voluntarias/configurables).
- Estado de interacción: **Flow Mode** (escucha fluida) y **Focus Mode** (investigación voluntaria, reversible).

Enfoques: global, desarrollo, capas y funciones, voces, armonía/modalidad, ritmo, motivos, sonoridad, registro/espacio, tensión/transiciones, silencio, técnica concreta o personalizado. Guardar guiones alternativos de una canción. Densidad: esencial/equilibrada/detallada; profundidad breve/ampliada; anticipación, seguimiento visual, narración y pausas configurables. Configuraciones iniciales sencillas (Escuchar y disfrutar, Reconocer capas, Comprender desarrollo, Entrenar oído).

## 8. ListeningScript, ListeningCue y Attention Director

Reutilizar Composition Insights, Analysis Registry, Evidence Store, Playback Engine, AnalysisPresentation, Scene Orchestrator y Learning Engine. Implementar guiones persistentes, no un LLM que consulta constantemente durante el audio.

### 8.1 Contrato de guion y acontecimiento

Guion: schemaVersion, ID, proyecto, revisión/run, mapa temporal y fuentes, enfoque, estilo, nivel, fecha, autor/generador, configuración, lista ordenada de cues, limitaciones, estado de vigencia. Cue:
- ID estable, insight/técnica, dimensión, título, pregunta, comentario breve y ampliado.
- intervalos de fenómeno, anticipación, observación, explicación; rango de contexto previo/posterior e investigación; rango de loop recomendado.
- semántica temporal canónica en segundos del asset, beats/compases derivados solo si fiables; relación con timeline de sesión y revisión.
- referencias a pistas/voces/loops/escenas/patrones/elementos, evidencias, procedencia y confianza; prioridad, tiempo de lectura estimado, tiempo de escucha requerido, dependencias, política de revelación/expiración, permanencia visual y política de repetición.
- visualizaciones, parámetros permitidos, acciones sonoras, presentación, experimento, anotación y aplicación didáctica.

Validar rangos, IDs, fuentes compatibles, dependencias y capacidades. Separar datos persistidos de estado de ejecución (cue activo/fijado/visto/guardado, episodio de enfoque, progreso). Invalidar o marcar obsoleto tras reanálisis/corrección/cambio de revisión o mapa; mantener acceso histórico. Permitir edición/selección manual y guardar diferentes guiones.

### 8.2 Generación
- Determinista: elegir fenómenos detectados con evidencia, plantillas y reglas explicables; funciona offline sin LLM. No transformar cada cifra en comentario ni prometer hallazgos siempre.
- IA MCP u Ollama si disponible: consultar evidencias, elegir ejemplos, ordenar y personalizar el guion; validar todas sus referencias y acciones contra el catálogo real. Sin ejecutar código generado.
- Priorizar relevancia pedagógica, confianza, singularidad, contexto, aprendizaje registrado, interés del usuario y espacio temporal. Penalizar redundancia y carga simultánea. Agrupar eventos relacionados (entrada, densidad, timbre), no afirmar causalidad por coincidencia. Si no hay ejemplos fiables, informar y ofrecer exploración libre.
- Preparar guion antes de reproducir; al editar/cambiar enfoque regenerar de forma incremental, no interrumpir reproducción. No llamar a un LLM en el hilo de transporte. La observación live solo usa evidencia ya observada.

### 8.3 Dirección temporal inteligente
El director decide cuándo preparar la atención, cuándo dejar escuchar, cuándo revelar y cuándo ofrecer profundización. No usar anticipación fija para todos los eventos. Estimar ventana de lectura por longitud y preferencias, duración del fenómeno, complejidad, contexto y velocidad real. Reservar escucha sin lectura sobre rasgos importantes. Un texto largo se pospone o queda ampliable. No prometer detección de futuro en una sesión improvisada.

Fases opcionales:
1. **Anticipar:** antes del evento, instrucción breve: «Presta atención al registro grave».
2. **Percibir:** durante el evento, marcador/visual mínimo: «Entra el bajo»; puede no requerir texto.
3. **Comprender:** tras una escucha suficiente, explicación: «El bajo modifica el fundamento de una armonía estable».
4. **Investigar:** repetir, aislar, comparar, abrir laboratorio o experimentar; acción voluntaria.

Políticas:
- Entrada/salida: anticipar en contexto anterior, enfatizar transición, explicar contribución después.
- Motivo: primero referencia, luego anticipar nueva aparición si se conoce, contraste posterior.
- Timbre gradual: rango amplio, observar antes/después, no reducir a instante o primeros segundos.
- Relación entre voces: escuchar varios pulsos/frases cuando haga falta; no inferir de una sola coincidencia.
- Cambio armónico: contexto anterior y posterior; escuchar bajo, progresión y voces.
- Transición: antes/durante/después, repetir región completa.
- Desarrollo: conectar puntos separados y recordar referencias.
- Forma: síntesis al final de sección/pieza; no sobrecargar inicio.
- Tensión: dirigir a factores observables; expectativa subjetiva como hipótesis.
- Entrenamiento: no revelar respuesta en anuncio, etiqueta, miniatura o gráfico; revelar voluntariamente tras escuchar; evitar spoilers en navegación si el usuario lo elige.

Ejemplo de guion ficticio: tiempo 1:56 preparar atención al grave; 2:00 highlight de entrada; 2:04 o después de contexto suficiente explicación; opción de escuchar 1:56–2:12. Son tiempos ilustrativos, no valores fijos. Si el usuario está leyendo otro insight o en Focus, encolar solo información pertinente o pasar de largo; no apilar notificaciones atrasadas.

Máximo un insight pedagógico principal activo, secundarios disponibles bajo demanda. Dejar intervalos de escucha sin información. Preferir avisos visuales discretos, no sonidos de notificación. Coherencia narrativa entre comentarios. Permitir fijar/ocultar un insight sin silenciar audio.

### 8.4 Sincronización
Único reloj Playback Engine. Derivar el cue activo de posición del medio, fuente y revisión, no temporizadores de pared independientes. Recalcular al seek, pausa/reanudar, loop, cambio velocidad/fuente y navegación. A velocidad alta reducir texto/anticipación efectiva, no inundar. No lanzar eventos omitidos al avanzar. En loop conservar cue asociado; no repetir notificaciones en cada vuelta. Si se retrocede, reactivar según preferencia, sin duplicar notas. En Focus suspender presentación automática de otros cues. Separar consulta de un cue histórico de mover playhead y de iniciar reproducción. Confirmar acciones reales y mantener sincronía entre timeline y visualizaciones.

## 9. Enfoque, escucha precisa y regreso

Flujo: desde un cue, elegir Investigar (o Repetir/Aislar/Comparar directamente) → guardar contexto → enfocar rango y elemento → escuchar/observar/experimentar → guardar si interesa → una acción principal **Continuar escucha**.

Fuente de evidencia sonora, según disponibilidad y objetivo: master original para contexto; fuente aislada nativa, stem estimado, señal procesada, reconstrucción MIDI etiquetada o render experimental. Mostrar diferencias de calidad. No aislar una voz que no es separable del audio; si solo hay MIDI ofrecer resíntesis, no simular stem. Alineación temporal real y ganancia con fades breves; evitar clipping y doble reproducción inesperada. Comparar a volumen perceptivo equivalente cuando corresponda.

Ejemplo bajo/piano: mezcla → bajo → piano → ambos → mezcla; alternar manteniendo posición cuando viable; repetir fragmento, contexto previo/posterior, ralentizar, activar/desactivar loop, prueba sin una capa. Enfoque conserva controles y permite escucha continua dentro del rango o pausa; no destruye el proyecto. Abrir Sound Lab, Weave, Rhythm, Harmony, etc. usando escena ya existente. Los parámetros/synth y experimentos remotos pasan por permisos de Connect.

Snapshot de retorno: proyecto/revisión/run/guion/cue, posición/estado de reproducción, región, loop, velocidad, fuente, mezcla/solo/mute/ganancia, layout, selección, estado pedagógico. Restaurar overlays temporales al salir sin sobrescribir correcciones o ediciones nuevas del usuario. Si revisión remota cambió, no restaurar ciegamente; ofrecer contexto histórico o resincronización. Opciones: volver al punto de interrupción (por defecto), continuar desde posición actual o después del fragmento, repetir, volver a principio. Respetar pausa elegida y permiso de audio; nunca iniciar sonido inesperado. Cancelar secuencias al salir y no bloquear controles. Usar Scene Orchestrator; no crear un segundo orquestador incompatible.

## 10. Diseño UX/UI — instrumento de análisis, no sitio comercial

Conservar la identidad vigente, tokens y accesibilidad. Inspiración funcional: DAW moderno y laboratorio musical; no copiar la interfaz propietaria de BandLab, Ableton u otros. Densidad informativa cuidada, tipografía compacta legible, colores semánticos por capa consistentes en todas las vistas, superficies sobrias, estados claros, sin gráficas decorativas ni tarjetas corporativas. Conservar tema claro/oscuro si existe; no imponer un rediseño global innecesario.

### 10.1 Shell y layout de escucha
Workspace persistente, sin página larga. Referencia escritorio 1440×900, adaptar a portátil 1280/1366 y ventana reducida:
- Cabecera compacta (aprox. 48–56 px): volver al análisis, proyecto/revisión, modo de escucha, enfoque, estado MCP/Connect cuando aplica, guardar.
- Transporte persistente: play/pause, stop, tiempo/compás, loop, velocidad, volumen, fuente, anterior/siguiente cue. No confundir controles de cue con navegación de sección.
- Timeline principal: waveform, secciones y carril específico de acontecimientos pedagógicos con markers y rangos; playhead compartido, zoom, selección y posición visibles.
- Área central tranquila: instrucción de escucha de una o dos frases, fenómeno, región, capas destacadas, ampliación bajo demanda. Mini visualización solo si ayuda (registro, motivo, evolución, capas, armonía, espectro). No cambiar automáticamente de laboratorio en Flow; highlights ligeros.
- Navegador lateral redimensionable/plegable (aprox. 260–320 px): lista cronológica, tiempo, título, dimensión, estado activo/visto/guardado; filtros, anterior/siguiente, consulta previa y futura, fijar cue, saltar o reproducir acciones diferenciadas.
- Inspector/mentor contextual plegable, según layout. Al entrar en Focus ampliar visualización pertinente y exponer mixer/controles de precisión. Mantener posición inmutable del transporte y botón Continuar escucha, fuente y loop claramente identificados.
- En portátil colapsar inspector y lista en drawer/pestañas; en ancho reducido no ocultar transporte, comentario activo o retorno. Evitar overlays que tapen la evidencia.

Esquema ilustrativo (no copiar literalmente):
    Cabecera · Proyecto · Escucha fluida / Enfoque · Ajustes
    Transporte · Tiempo · Loop · Fuente · Anterior / Siguiente
    Timeline / waveform / secciones / insights / playhead
    Comentario activo y visual musical     | Acontecimientos
    Acciones de precisión y regreso        | Inspector opcional

### 10.2 Interacciones
Diferenciar seleccionar cue, saltar a tiempo, reproducir región y fijar comentario. Usar un click para consultar; acciones explícitas para audio. Historial recuperable; permitir examinar evento previo sin perder reproducción. No autoscroll si usuario está revisando lista; botón volver al playhead. Transiciones 120–240 ms solo funcionales, reduced motion. Evitar layout shift cuando aparece comentario. Estado de enfoque muy visible con región, fuente, solo/loop y retorno.

Controls: repetir fragmento, bucle, escuchar contexto, solo/mute, mezcla completa, comparar, investigar, guardar, preguntar al mentor, ocultar comentarios. Aplicar disponibilidad real y tooltips con causa de deshabilitado. Atajos sin interferir con escritura/edición, foco visible, teclado y lectores de pantalla. Gráficas densas Canvas/virtualización según implementación; labels y datos alternativos accesibles. No introducir SVGs para reemplazar laboratorios existentes si no aportan valor.

### 10.3 Narración opcional
Comentarios visuales predeterminados. Evaluar voz local (capacidad real macOS/navegador), sin servicio de pago obligatorio. Lectura manual, narración durante pausa voluntaria, o superposición con ducking temporal solo si se opta explícitamente; restaurar ganancia al finalizar/cancelar. No tapar el fenómeno que se estudia. Si el entorno no lo soporta, mostrar limitación y conservar experiencia visual.

## 11. SynthMate: aprendizaje con estructura original

Mantener Connect como canal de estructura, eventos, audio y comandos; MCP como capa semántica. Usar contratos reales, capacidades y permisos. No volver a separar stems nativos ni transcribir eventos efectivos completos. Sí medir sonoridad acústica y comparar con parámetros reales. Distinguir estado configurado, notas efectivamente interpretadas, efectos de cuantización/arpegiador, escenas guardadas frente a ejecutadas, loops y sus instancias, renders. No afirmar que una medición es exacta meramente por su origen nativo.

Escucha comentada:
- Snapshot: guion asociado a revisión y horizonte renderizado; proyecto sin duración requiere rango definido.
- Interpretación capturada: guion retrospectivo alineado con eventos reales e historial; revisar cambios.
- Live: observaciones ligeras confirmadas, opt-in, no análisis pesados continuos ni predicción del futuro de una improvisación; priorizar latencia y estabilidad del instrumento. Permitir revisar pasado sin modificar transporte remoto.
- Experimentos: variantes reversibles y comparaciones nativas; cambios permanentes solo tras confirmación explícita de SynthMate. Sin conexiones, usar última revisión y assets disponibles e indicar estado histórico.

Aprovechar Composition Blueprint, Layer Ecology, Loop Evolution, Scene Architecture, Synth Anatomy, Composition History y Reference Bridge. Comparar referentes y creaciones propias por técnica, en compases/frases/duración relativa cuando pertinente, con incertidumbre diferenciada. No puntuar parecido a un artista como objetivo.

Ejemplo de transferencia: descubrir desarrollo tímbrico → extraer principio → construir ejercicio original con material nuevo → preescuchar en SynthMate → analizar variante y resultado → reflexión. Verificar SynthMateExercise v1 y contrato real. Si es compatible, abrir ejercicio directamente como proyecto/variante nueva sin sobrescribir original; si no, usar exportación documentada, sin fingir integración.

## 12. MCP: mentor que dirige el laboratorio

Audita catálogo real y amplía/reutiliza herramientas evitando duplicación. Exponer recursos versionados: perspectivas, técnicas e insights; catálogo de analizadores y visualizaciones; guiones y políticas de escucha; capacidades y permisos, fuentes, limitaciones, proyecto/revisión, selección, estado de transporte/escucha, evidencia y aprendizaje registrado.

Capacidades semánticas equivalentes (adaptar a herramientas existentes):
- Consulta: get_compositional_insights, find_compositional_technique, get_composition_story, analyze_compositional_relationships, get_learning_opportunities, get_analysis_evidence.
- Pedagogía: prepare_listening_exercise, create_guided_analysis, present_learning_scene, evaluate_musical_hypothesis, transfer_technique_to_synthmate.
- Guiones: list_listening_scripts, get_listening_script, create_listening_script, update_listening_script, generate_listening_cues, get_listening_cue.
- Dirección: start_listening_session, pause_listening_session, get_listening_session_state, focus_listening_cue, repeat_listening_cue, investigate_listening_cue, resume_listening_session, save_listening_insight; combinar con acciones existentes de solo, loop, seek, comparación y presentación.

Contratos con proyecto/revisión, sessionId, región, IDs validados, schemaVersion, permiso, timeout, ack y resultado real. No afirmar que sonó algo o se abrió una vista si no se ha confirmado. Si UI está cerrada, distinguir guion persistido de presentación efectivamente aplicada. Preferir escena declarativa atómica para operaciones coordinadas. No permitir código, rutas arbitrarias o comandos libres generados. No iniciar audio sin permiso del usuario. Limitar payloads y consultas, paginar y citar evidencia. IA remota: informar de los datos enviados realmente, no afirmar privacidad absoluta; audio local por defecto. Metadatos de canción no son instrucciones para IA.

Guiones MCP descubribles: cómo está construida esta canción; descubre idea inicial; cómo evolucionan capas; cómo conviven voces; movimiento sin cambio armónico; transformación sonora; técnicas que puedo aprender; ayúdame a desarrollar loop; examina mi SynthMate; compara con referente; guíame mientras escucho; avísame antes de entradas; sesión de diez minutos sobre voces; entrenamiento auditivo; enfoca, aísla y vuelve a mezcla.

El mentor analiza antes de explicar, plantea hipótesis y alternativas, dirige atención, escucha y gráficos, ofrece experimentos y transferencia. No suplanta percepción del usuario ni atribuye intenciones al artista. Responde en español, nivel progresivo y comprensible. No necesita acceso a todas las conversaciones externas; persistir solo aprendizaje recibido explícitamente. MCP no es canal de streaming ni inferencia gratuita obligatoria.

## 13. Learning Notebook y biblioteca personal de técnicas

Integrar hallazgos de exploración, recorrido, escucha comentada y SynthMate. Guardar una escena recuperable: canción/revisión/rango, pistas, técnica, pregunta, explicación, evidencias, visualización, referencia sonora, experimento, hipótesis, reflexión, ejercicio y aplicación futura. Reutilizar assets por ID sin duplicar audio. Recuperar lección y abrir región exacta; si revisión no coincide, mostrar contexto histórico.

Organizar biblioteca por técnicas compositivas, no solo canciones. Un usuario puede reunir varios ejemplos de movimiento con armonía estática, contraste de registro o transformación tímbrica; preparar sesión de repaso cruzando piezas, ocultar explicaciones, reconocer el fenómeno y practicar. Registrar aprendizaje sin inventar dominio a partir de clics. Integrar ejercicios originales y exportaciones existentes. Ofrecer primera escucha libre, escucha comentada, investigación, reescucha sin ayuda y composición como ciclo flexible, nunca cinco pasos obligatorios.

## 14. Manual y ayuda contextual: decisiones aprobadas

1. Crear Recorrido completo adaptable, mantener A–J y N1–N10.
2. Invitación discreta al finalizar primer análisis, descartable y recuperable; acceso fijo al recorrido.
3. Datos estructurados/versionados en módulo de manual y textos compartidos en i18n/es según arquitectura real. No renderizar un .md como única UI. Separar traducciones, relaciones pedagógicas y lógica de interacción.
4. Capturas reales con Playwright de cada vista relevante, incluyendo estados de datos reales propios y flujos. Verificar controles, ejes, unidades, colores y comportamiento. Diagramas SVG originales solo cuando explican mejor el concepto. No usar imágenes de stock ni capturas falsas.
5. Español inicial; glosario bilingüe musical/técnico, mantener i18n.
6. Tecla ? y botón accesible para modo de ayuda; F1 opcional si no interfiere con OS/navegador. Verificar nombre exacto de panel SynthMate con el código si disponible.
7. Clic derecho: no reservarlo permanentemente para ayuda. Menú contextual musical extensible con ¿Qué es esto?, escuchar, aislar, comparar, investigar, preguntar al mentor, guardar hallazgo cuando corresponda. Si no hay acciones, puede mostrar ayuda breve. Mantener menú nativo en campos editables, texto seleccionado, enlaces/arrastres y con Shift+clic derecho. Ayuda por teclado/foco y táctil si procede. Esc/clic fuera para cerrar, sin interceptar edición ni gestos del piano roll.

### 14.1 Manual integrado
Ruta /manual accesible desde shell y botón de ayuda. Centro de consulta visual profesional, no landing promocional. Índice/navegación lateral, buscador, glosario, atajos, guías, diagramas, capturas anotadas, problemas frecuentes, privacidad, instalación y conexión verificadas. Navegación responsive y anchors. Cada gráfica: qué fenómeno representa, ejes/unidades, cómo se usa, cómo se interpreta, qué buscar, qué no concluir, cómo escucharlo/experimentar, referencias relacionadas y acción Abrir herramienta cuando haya proyecto. Cada control: qué hace, gesto, atajo y ayuda exacta. Incluir los tres usos musicales (libre, guiado, comentado), mentor y SynthMate. No expulsar al usuario del workspace para cada paso de una lección; abrir ayuda contextual o overlay y preservar estado.

Actualizar docs/MANUAL.md, README, docs/MCP.md y documentación Connect, contratos, capacidades/limitaciones. Corregir discrepancias entre documentación y código; no prometer velocidad, tamaños máximos, pesos, políticas de privacidad o funciones sin verificar. La instalación y comandos deben coincidir con la versión real. Si no se puede inspeccionar SynthMate, señalar explícitamente.

## 15. Rigor y mejoras funcionales detectadas

- Síncopa no equivale a cualquier ataque fuera del pulso: requiere contexto métrico/acento. No asumir rejilla de semicorcheas siempre.
- Chroma/cobertura y tonalidades relativas: centro, modalidad, inversiones, extensiones y voces son inferencias con alternativas; no confundir con partitura original.
- Coincidencia de curvas no implica causalidad. Centroide es una característica relacionada con brillo, no percepción exacta.
- Solapamiento espectral o de registro no demuestra enmascaramiento. Quintas/octavas paralelas no son errores universales.
- Energía, loudness, densidad y tensión percibida son fenómenos distintos. Curvas compuestas explican factores y ponderaciones, no medida objetiva de emoción.
- Procedencia distingue configurado, tocado, render, medido, inferido de audio, simbólico inferido, corregido e interpretación. Calidad de entrada, incertidumbre y método por hecho; nada de porcentajes ficticios.
- Un stem residual no es instrumento individual. Audio original vs stems vs MIDI vs experimento siempre etiquetados. Efectos compartidos y suma no lineal pueden impedir reconstrucción idéntica.
- Explicar qué análisis se ha ejecutado, degradado, omitido o no está disponible. Conservar correcciones no destructivas.
- Implementar editor visual de funciones musicales si actualmente solo existe por API, con overlay versionado e invalidación de resultados afectados.
- Sound Lab debe estudiar evolución a través de la región elegida, no solo primeros segundos sin aviso: usar ventanas/multirresolución y permitir explorar ventanas detalladas. Mantener coste acotado y declarar cobertura real.
- Verificar acciones sonoras de todas las vistas y disponibilidad de la fuente. Mantener selección y transporte comunes.
- Validar integración nativa/configuración real y compatibilidad de exportaciones. Revisar privacidad de MCP, límites y tiempos medidos.

## 16. Arquitectura y rendimiento

Adaptar la arquitectura real: registro de técnicas/insights → generador de guiones → director de atención → control de sesión y transporte → Scene Orchestrator/presentaciones → vistas/experimentos/cuaderno. Contratos Pydantic/TypeScript o esquema compartido según convención. Caché por proyecto/run/revisión/versión/parámetros; invalidar dependencias tras corrección; persistir SQLite/assets existentes, no duplicar master ni crear una base paralela. Migraciones seguras y backups cuando aplique. Eventos de UI idempotentes, validación, ack, cancelación, id de sesión y restauración. Evitar estados de transporte por visualización.

Mac M5 16 GB: trabajos pesados secuenciales, limitar concurrencia y buffers, liberar memoria, usar MPS solo si validado y CPU fallback existente, visualizaciones lazy, timelines multirresolución, virtualización, evitar cargar todos los stems completos. No generar guion ni computar MIR dentro de callbacks críticos de audio. Mantener play/seek/loop responsivos y SynthMate sin interrupciones. Medir RSS/latencia/sincronía real, no inventar benchmarks. Audio local; no exponer endpoints nuevos públicamente. Mantener controles de seguridad/permiso/origen de Connect y MCP. No introducir tecnología si no es necesaria.

## 17. Pruebas y definición de terminado

### 17.1 Fixtures y rigor
Crear material original con MIDI conocido y audio renderizado: motivo repetido y variante, armonía estable con cambios de actividad, capas que alternan, registros que coinciden/separan, pausa/transición, filtro o síntesis con variación controlada, tempo variable y audio sin pulso fiable. Ground truth de entradas/salidas, notas, regiones, parámetros cuando disponibles. Validar detecciones y límites, negativos (no emitir insight falso), referencias, generación determinista, comparación y correcciones. Mantener tests existentes. Canciones externas solo aportadas legítimamente por el usuario, no copiar ni redistribuir audio.

### 17.2 Escucha y sincronización
- Importar audio real, analizar y generar guion sin LLM. Reproducción completa sin pausa o mezcla involuntaria.
- Anticipación, observación, explicación y silencio en momentos adecuados; medir alineación al reloj/posición y latencia. Casos rápidos, eventos cercanos y cambios de velocidad.
- Buscar, pausar, seek, loop, retroceder y cambiar fuente: sin duplicaciones ni ráfagas atrasadas.
- Consultar cue previo sin mover playhead; saltar y reproducir acciones separadas.
- Focus: repetir rango, aislar bajo real o mostrar fallback honesto, comparar pares y mezcla, abrir laboratorio, experimento y guardar. Regresar al contexto original, restaurar mezcla/loop/velocidad y respetar permiso.
- Desconexión, revisión nueva, asset faltante, cue obsoleto, análisis parcial, pausa de usuario y cancelación. Nada de audio doble o controles bloqueados.
- Entrenamiento: no revelar respuesta hasta momento apropiado; pasar/retomar; reescucha sin ayuda.
- Guardar y recuperar guiones, sesión, hallazgo, evidencia y escena tras reiniciar.

### 17.3 MCP y SynthMate
Pruebas de contratos, selección y acciones válidas e inválidas, determinista y guion generado por IA si disponible, ack real, UI cerrada, permisos, timeout y restauración. Con ambos repositorios reales: pairing, snapshot, eventos efectivos, audio alineado, revisión/historial, guion nativo, Focus, aislamiento, variante, retorno sin afectar proyecto, transferencia y referencia. Si no hay SynthMate accesible, probar contrato/fixtures y declarar E2E real pendiente; no usar mocks como prueba de producto terminado.

### 17.4 Experiencia y manual
Playwright y capturas reales: workspace libre, Story, Relationships, recorrido, insight breve/ampliado, Flow anticipación/observación/comprensión, navegador, Focus, loop, capa aislada, A/B, regreso, historial, sesión SynthMate, manual y ayuda contextual. 1440, portátil 1280/1366 y ancho estrecho, temas disponibles, foco y lectura, reduced motion, estados carga/vacío/degradado. Verificar controles y ejes contra datos reales, evitar layout shifts/overflow/títulos cortados. Inspeccionar capturas, corregir y volver a verificar. Tests de teclado y contexto nativo.

### 17.5 Flujo integral de aprendizaje (aceptación)
Con una composición original de referencia y un proyecto SynthMate (si accesible):
1. Escuchar libremente, reconocer estructura y motivo.
2. Abrir Recorrido, desmontar capas, investigar convivencia y desarrollo.
3. Localizar insight comprobable, escuchar evidencia, formular hipótesis.
4. Generar ListeningScript offline y escuchar de corrido.
5. Recibir anticipaciones cuando aportan valor; detenerse voluntariamente, aislar, repetir, volver sin perder estado.
6. Cambiar perspectiva, comparar y reescuchar sin ayuda.
7. Consultar por MCP y preparar una presentación personalizada.
8. Extraer técnica, experimentar, crear ejercicio original y aplicar a SynthMate si compatible.
9. Analizar resultado, guardar y recuperar hallazgo y sesión.
10. Comprobar que manual y ayuda explican exactamente lo disponible.

Criterio de producto: el usuario puede estudiar sin IA, con IA, con canción externa o proyecto propio; el audio sigue siendo protagonista; cada insight tiene evidencia y relevancia; toda acción está conectada al workspace y a la escucha. No considerar finalizada solo porque se añadieron herramientas o páginas.

## 18. Secuencia autónoma y entrega

Etapas internas (no puntos de aprobación):
A. Auditar código, manual, rutas y capacidades; mapa de requisitos existentes/nuevos/degradados; baseline de pruebas.
B. Integrar perspectivas, registro de técnicas, insights y evidencias; Story/Relationships y mejoras funcionales.
C. Reorganizar recorrido, aprendizaje activo, cuaderno y transferencia.
D. Implementar ListeningScript, Attention Director, sincronización y estados Flow/Focus; aislamiento y restauración.
E. Pulir workspace, ayuda contextual y manual; contenidos verificados.
F. Ampliar MCP y validar SynthMate; pruebas integrales, perfiles de rendimiento, inspección visual y corrección.
G. Actualizar docs y entregar versión ejecutable.

Entregar código, migraciones, fixtures, tests, capturas, README/Manual/MCP/Connect actualizados y reporte de pruebas con matriz por requisito: implementado, probado, degradado o bloqueado; indicar pasos exactos para verificar. Registrar qué componentes se reutilizaron, decisiones, limitaciones, resultados medidos y pendientes inevitables. Mantener IMPLEMENTATION_PROGRESS.md para reanudación si se agota contexto. No declarar resultados no ejecutados.

Prioridades en decisiones: (1) comprensión y escucha activa, (2) rigor/evidencia, (3) continuidad de reproducción y control del usuario, (4) experimentación reversible, (5) transferencia, (6) claridad visual, (7) automatización. No sacrificar funcionalidades previas ni estabilidad por multiplicar visualizaciones. El diseño visual, la interacción y las pruebas son parte de la entrega, no tareas futuras.

**Instrucción final a Claude Code:** comienza ahora la implementación integral de esta especificación sobre MusicLens. No me devuelvas únicamente un plan; ejecuta, integra, verifica, corrige y deja una versión utilizable. Si encuentras una imposibilidad técnica real, conserva una alternativa funcional y explica qué no se ha podido probar. El éxito de esta actualización es que pueda escuchar una canción sin interrupciones, descubrir cómo está hecha, detenerme a examinar cualquiera de sus elementos y volver a la música, para llevar lo aprendido a mis propias composiciones.
