# Manual de MusicLens

> **Versión en texto.** El manual principal está dentro de la app, en **Manual** (ruta `/manual`): índice,
> buscador, glosario bilingüe, atajos, capturas reales y el botón **Abrir herramienta**. Sus textos viven en
> `apps/web/src/i18n/manual.ts` y su estructura en `apps/web/src/manual/`; la ayuda contextual (tecla **?**, F1 y
> «¿Qué es esto?» del clic derecho) usa esas mismas entradas. Este documento resume lo mismo para leerlo fuera de
> la app.

---

## 1. Qué es MusicLens y para qué sirve

MusicLens es un laboratorio privado para **entender cómo está construida una canción** y **aprender técnicas para
componer las tuyas**. No es un editor de audio ni un separador de stems comercial: es una lupa para escuchar, leer y
experimentar.

Todo se procesa en tu Mac. Nada sube a internet (salvo la descarga de modelos si tú la confirmas).

### Tres maneras de usarlo

| Camino | Qué haces | Qué obtienes |
|---|---|---|
| **A. Con un archivo de audio** | Subes una canción (tuya o de referencia) | MusicLens la separa en capas, transcribe notas, detecta forma, acordes y ritmo |
| **B. Con SynthMate** | Conectas SynthMate y MusicLens lo analiza *mientras compones* | Datos exactos (no estimados) de tus capas, loops y escenas, y análisis en directo |
| **C. Con IA (mentor)** | Conectas Claude (por MCP) o un modelo local (Ollama) | Alguien que consulta el análisis, te explica y te guía por las vistas |

Los tres se combinan. La IA es **opcional**: todo el análisis funciona sin ella.

### Qué puedes analizar (las «dimensiones»)

Una canción se puede mirar desde ocho ángulos. El **Recorrido guiado** (sección 7) los ordena de lo general a lo
particular:

1. **Forma**: qué partes tiene y cuándo cambia.
2. **Capas**: qué instrumentos suenan y qué función cumple cada uno.
3. **Armonía**: sobre qué acordes se apoya.
4. **Ritmo y movimiento**: qué hace que avance.
5. **Melodía y motivos**: qué ideas se repiten y cómo se transforman.
6. **Sonido**: timbre, brillo, espacio que ocupa cada capa.
7. **Tensión y transiciones**: cómo se construye y se libera la energía; cómo se pasa de una parte a otra.
8. **Transferencia**: cómo llevarlo a tu música (experimentos, ejercicios, cuaderno).

---

## 2. Antes de empezar

### Instalación y arranque (una vez)

1. `make setup` instala todo (entornos Python, dependencias web, compilación).
2. `make models` descarga los modelos de IA musical (~780 MB). Pide confirmación y verifica cada archivo.
   También puedes descargarlos desde **Ajustes → Modelos de análisis**.
3. `make start` abre la app en `http://127.0.0.1:8765`, o `make app` crea `MusicLens.app` para abrirla desde el Dock
   sin terminal.

Si algo falla: `make doctor` revisa tu Mac y te dice qué falta.

### Qué pasa si faltan modelos

La app **no inventa resultados**. Si un modelo no está instalado, esa etapa usa una alternativa real (por ejemplo
librosa o Basic Pitch) y lo indica de forma visible en el resultado («Degradado» o «Omitido»).

### Privacidad en una frase

La app solo escucha en tu propio ordenador, no envía telemetría y exige un token local para cambiar datos. Si
conectas Claude por MCP, los **datos musicales que consulte** (acordes, secciones, títulos) salen de tu Mac; **el
audio nunca**. Puedes cortar ese acceso en **Ajustes → Acceso MCP**.

---

## 3. Camino A: analizar un archivo de audio (sin SynthMate)

### Paso 1. Importa la canción

1. En **Biblioteca**, pulsa **Importar canción** (o arrastra el archivo a la ventana). Formatos: MP3, WAV, FLAC, M4A
   o MIDI. Hasta 500 MB y 30 minutos.
2. Escribe el título y, si quieres, el artista.
3. Elige el **perfil de análisis**:

| Perfil | Qué hace | Cuándo usarlo |
|---|---|---|
| **Ligero** | Mide pulso, acordes y notas de la mezcla. No separa instrumentos. | Probar rápido o equipos justos de memoria |
| **Estándar** | Separa batería, bajo, voz y otros, y transcribe cada capa | **Recomendado**: casi todo el análisis por capas lo necesita |
| **Profundo** | Añade guitarra y piano, y transcripciones alternativas. Más lento | Cuando necesites comparar transcripciones |

4. Pulsa **Importar y analizar**. También puedes **Grabar** una idea con el micrófono (se pide permiso, puedes
   escucharla y guardarla o descartarla).

### Paso 2. Espera (o empieza ya)

El análisis corre en segundo plano. Una canción de 3:30 tarda unos 60–70 segundos en perfil estándar. Los resultados
**parciales** aparecen según termina cada etapa: puedes abrir la canción antes de que acabe. Si una etapa falla,
verás el motivo y un botón **Reintentar** para esa etapa.

### Paso 3. Ábrela y mira el mapa

Al abrir la canción entras en **Composición**: el mapa de la pieza, con sus regiones (A, B, A′…), sus elementos
musicales y su energía. Las notas aún no aparecen: primero la estructura, y el detalle cuando lo pidas. Las tareas
habituales están en la sección 3 bis. La sección 4 explica la pantalla del laboratorio, con todas las herramientas
técnicas.

### Paso 4. Elige cómo seguir

- **Para empezar** → pulsa **Escuchar el cambio** si el mapa propone un punto de escucha. Para seguir un itinerario, abre **Escucha y aprendizaje**.
- **Con una pregunta concreta** → usa las herramientas de la barra izquierda (sección 6) o pregunta al mentor.
- **Solo escuchar** → pulsa Espacio y selecciona partes arrastrando sobre las pistas.

### Paso 5. Guarda lo que aprendas

Escribe **notas** ancladas a un rango, guarda **hallazgos** en el Cuaderno y crea **ejercicios** originales (sección
10). Exporta lo que necesites (sección 11).

> **Importante:** el archivo original nunca se modifica. Tus correcciones se guardan aparte y sobreviven si vuelves
> a analizar la canción.

---

## 3 bis. Tareas: entender una canción

Arriba tienes cinco **intenciones**. Cada una responde a una pregunta:

| Intención | Pregunta |
|---|---|
| **Composición** | ¿Cómo está construida y cómo evoluciona? |
| **Voces** | ¿Cómo conviven sus elementos: quién lleva la figura, quién acompaña, quién se turna? |
| **Lenguaje musical** | ¿Con qué material: centro tonal, armonía, ideas y motivos? |
| **Escucha y aprendizaje** | Escuchar con comentarios, el Recorrido y los itinerarios |
| **Laboratorio** | Investigar algo concreto con todas las herramientas técnicas |

**Un elemento no es una pista.** Un mismo material puede tener varias representaciones (un stem y una transcripción).
MusicLens las agrupa solo cuando coinciden de verdad. Un doblaje a la octava o al unísono es una *relación* entre dos
elementos, no uno solo. Los nombres son neutrales («Figura de registro medio · posible piano») mientras no haya un dato
nativo o lo cambies tú.

### Ver la estructura general
Lee el mapa de izquierda a derecha. Las letras indican partes con material similar. Cada fila de color muestra
cuándo suena un elemento. Las rayas resumen la altura en cada tramo de esa fila. La curva de energía bajo las letras
muestra los cambios de intensidad. Púlsala para ir a ese momento.

Si hay varias partes, **Escuchar el cambio** reproduce unos segundos antes y después de la marca.
Intenta responder a la pregunta de oído. Pulsa **Ver qué cambia** para contrastarlo con el análisis
o usa las flechas para probar otro punto.

**Resumen** abre una lectura general. **Capas y guía** permite mostrar ideas, densidad, registro,
acontecimientos, armonía y elementos secundarios. Pulsa **Vista sencilla** para recuperar las capas iniciales.
Para ampliar una parte, selecciónala y usa las lupas. También puedes usar ⌘ + rueda.

### Escuchar algo concreto sin perder el sitio
Pulsa un carril o un bloque. **Seleccionar no detiene la música.** En el inspector, «Escuchar» o «En bucle»
reproducen esa aparición, y puedes elegir la fuente (elemento aislado, stem o mezcla). Al terminar aparece
**Volver al contexto anterior** en el transporte: recupera la posición, la mezcla y la vista. «Quedarme aquí» lo
descarta.

### Comparar dos momentos
Pulsa una región y elige «Comparar con la anterior» o «con la siguiente». Para cada elemento verás si **permanece**,
**cambia** (con lo medido: densidad, registro, alturas), **aparece**, **regresa**, **desaparece** o queda
**indeterminado**. «Escuchar A y después B» los reproduce seguidos. Que algo «permanezca» significa que no se midió
ningún cambio, no que sea idéntico.

### Bajar hasta las notas y la evidencia
Con un elemento seleccionado, «Notas →» muestra sus notas en ventanas de 30 s y «Evidencia →» muestra de dónde sale:
representaciones, por qué se agrupan, instrumento según los modelos y límites. Las migas de arriba te devuelven a
cualquier nivel.

### Corregir la lectura
En el inspector: **Renombrar**, pasar a principal o secundario, «Es un solo elemento», «No estoy seguro», **Separar**
una representación o unir una sugerencia. Todo se deshace con ⌘Z, se guarda con el proyecto y sobrevive a un
reanálisis. Si tras reanalizar el material ya no se reconoce, la corrección aparece como conflicto y no se aplica a
otra cosa.

### Ver cómo conviven los elementos (Voces)
Elige una región. Verás el registro de cada elemento, su actividad, qué pares suenan juntos o se turnan, y una
interpretación de figura y fondo, si el margen la sostiene. «Carácter sonoro» compara el timbre de un elemento entre
dos regiones y dice qué fuente midió.

### Ver el material (Lenguaje musical)
Cada barra del teclado reúne una nota en todas sus octavas. Pasa el cursor por una tecla para ver su porcentaje o púlsala para oír una referencia sintetizada. La canción conserva su posición. La barra más alta indica el mayor peso según la medida elegida, que puede corresponder a una nota distinta de la tónica.

El territorio tonal se muestra de cuatro maneras (cuántas notas, cuánto duran, cuáles se acentúan y en cuáles
terminan las frases), porque lo frecuente no siempre es lo importante. Debajo están la armonía por bloques (nunca se
une a través de un tramo desconocido) y las ideas con sus notas reales.

### Ir al laboratorio y volver
«Laboratorio» agrupa las herramientas por pregunta. Arriba verás el contexto (región y elemento) y **Volver al mapa**.

### Compartir o retomar un punto exacto
La dirección de la página guarda la intención, el nivel y la selección. Recargar o usar Atrás y Adelante te devuelve
al mismo punto.

---

## 4. Recorrido por la pantalla del workspace

```
┌────────┬────────────────────────────────────────────────┬──────────────┐
│ Barra  │ Cabecera: volver · título · estado · exportar   │              │
│ lateral├────────────────────────────────────────────────┤  Inspector   │
│ (Biblio│ Transporte: ▶ ■ posición · bucle · velocidad ·  │              │
│ teca,  │ volumen · metrónomo · fuente de escucha         │  Elemento    │
│ Ejerci-├────────────────────────────────────────────────┤  Escena      │
│ cios,  │ Mapa de la canción + línea de tiempo            │  Experimento │
│ Manual,│  secciones · acordes · eventos · pistas        │  Aprender    │
│ Ajustes├──────┬─────────────────────────────────────────┤  Cuaderno    │
│   ?)   │ Rail │ Vistas de análisis (labs) y panel de    │  Mentor      │
│        │ de   │ detalle (piano roll, armonía, ritmo…)   │              │
│        │ herr.│                                          │              │
└────────┴──────┴─────────────────────────────────────────┴──────────────┘
```

### La línea de tiempo

- **Regla**: segundos y, si hay pulso fiable, compases. Pulsa en la regla para mover el cursor. Si no hay pulso
  claro (música libre, ambient) verás solo segundos: es lo correcto, no un error.
- **Bandas de secciones y acordes**: pulsa una sección para seleccionarla; pulsa un acorde para ver su evidencia.
- **Pistas**: una fila por capa (original, stems o MIDI). Cada fila tiene **M** (silenciar), **S** (solo), volumen y
  selector de **fuente** (qué transcripción se usa). Puedes ampliar la fila.
- **Selección**: arrastra sobre las pistas para marcar un rango. Seleccionar **no** es reproducir.
- **Zoom**: `+`, `−` y `0` (toda la canción). El zoom se ancla al cursor.
- **Vistas**: `1` Audio · `2` MIDI · `3` Composición (agrupa las capas por función estimada).

### El transporte (reproducción)

- **Escuchar**: Original / Stems / MIDI. Original y stems **nunca suenan a la vez**. MIDI es una **reconstrucción
  sintetizada** (suena a sintetizador porque lo es), no el audio original.
- **Bucle A/B**: arrastra en la regla o selecciona un rango y pulsa `L`.
- **Velocidad** 0,5×–0,9× conservando la altura (la primera vez el servidor prepara la copia).
- **Metrónomo** si hay pulsos fiables.

### El panel de detalle (inferior)

Piano roll · Armonía · Ritmo · Textura · Comparar · Notas. Cada gráfico tiene una tabla de datos accesible.

### El panel derecho

- **Elemento**: qué se mide en la selección (capas activas, progresión, motivos, eventos) y de dónde sale cada dato.
- **Escena**: lo que preparó una escena (tuya, de un descubrimiento o del mentor): hechos, hipótesis, preguntas y
  **Volver a la vista anterior**.
- **Experimento**: pruebas A/B sobre la región.
- **Aprender**: el Recorrido, la sesión de 10 minutos y los itinerarios (sección 7).
- **Cuaderno**: tus hallazgos y la biblioteca de técnicas (sección 10).
- **Mentor**: chat con IA si la tienes configurada (sección 8).

### La barra de herramientas (rail)

Columna a la izquierda del laboratorio. Agrupa los espacios de trabajo por la pregunta que responden:

| Pregunta | Herramientas |
|---|---|
| ¿Cómo está construida? | Visión general · Arreglo · Relato de la pieza · Anatomía · Comparar · Descubrimientos |
| ¿Cómo conviven las capas? | Capas · Voces · Relaciones entre capas |
| ¿Con qué material? | Armonía · Motivos · Notas |
| ¿Cómo suena, respira y late? | Diseño sonoro · Energía · Ritmo |
| Investigar y probar | Análisis profundo · Experimentar · Aprendizaje guiado |
| Escuchar con guía | Escucha comentada · Recorrido |

Con un proyecto de SynthMate aparece además «SynthMate en directo».

---

## 5. Camino B: con SynthMate (Connect y Live Studio)

### Qué cambia respecto al camino A

Cuando analizas un audio, MusicLens **estima** qué instrumentos hay y qué notas suenan. Con SynthMate no hace falta
estimar: SynthMate le dice **exactamente** qué capas, loops, escenas, sonidos y notas tienes. Por eso:

- Las notas y la estructura son **datos**, no hipótesis (se marcan como *Configurado* o *Tocado*).
- No se separa ni se transcribe nada: el análisis es mucho más rápido y más fiable.
- Puedes ver **lo configurado frente a lo que de verdad suena** (por ejemplo, una capa que llamaste «pad» y que el
  análisis lee como «pulso»).
- Puedes analizar **en directo** mientras tocas y probar variantes que SynthMate construye y reproduce por ti.

### Dos cosas que no hay que confundir

```
SynthMate  ←── Connect ──→  MusicLens  ←── MCP ──→  IA (Claude Code / Claude Desktop)
 (tu música)  (pareja de     (el análisis)  (consulta   (el mentor)
               confianza)                    y dirige)
```

- **Connect** une SynthMate con MusicLens, en tu Mac.
- **MCP** une una IA con MusicLens. Son independientes: puedes usar uno sin el otro.

### Paso a paso: vincular SynthMate

1. Abre MusicLens y ve a **Ajustes → MusicLens Connect · SynthMate**.
2. Elige qué podrá hacer SynthMate (los permisos, ver tabla). Por defecto vienen marcados los cuatro seguros.
3. Pulsa **Crear código**. Aparece un código de 6 caracteres (por ejemplo `ABC-123`) que **caduca en 5 minutos**, es de un solo uso y se anula tras unos pocos intentos fallidos. Crear un código nuevo anula el anterior.
4. En SynthMate pulsa el indicador **«MusicLens: …»** de la barra superior y, en **«Vincular con MusicLens»**,
   escribe el código (antes de 5 minutos). Usa la dirección que MusicLens muestra en
   «Dirección para SynthMate».
5. Si abres SynthMate publicado en la web (no en tu Mac), MusicLens te mostrará un aviso «SynthMate intentó
   conectarse desde…» con un botón **Permitir**. El navegador puede pedir además acceso a la red local.
6. Cuando se vincule, aparecerá en **Instrumentos vinculados**. Desde ahí puedes **Revocarlo** cuando quieras.

| Permiso | Qué permite | Nota |
|---|---|---|
| Leer la estructura del proyecto | Ver capas, loops, escenas, tempo | Base de todo |
| Recibir lo que tocas en directo | Notas y eventos en tiempo real | |
| Recibir audio renderizado | Master y stems renderizados por SynthMate | |
| Controlar la reproducción y la mezcla temporal | Play/stop, solo/mute temporales | |
| Probar variantes sobre una copia | Experimentos que no tocan tu proyecto | **Sensible** |
| Pedir cambios permanentes | Proponer guardar una variante | **Sensible**: SynthMate pregunta cada vez |

Además hay un interruptor aparte: **Permitir que el mentor haga sonar SynthMate**. Desactivado, la IA puede leer y
proponer, pero **nada suena** sin que tú lo inicies.

### Paso a paso: usar el Live Studio

1. En la **Biblioteca**, tu proyecto de SynthMate aparece con la etiqueta «SynthMate · rev. N». Ábrelo.
2. Arriba verás la **barra de Live Studio**: estado de conexión («SynthMate en directo»), revisión, tempo, posición
   (compás y tiempo) y botones de reproducir/detener en SynthMate.
3. Elige un modo de trabajo:

| Modo | Para qué sirve |
|---|---|
| **Monitor** | Ver el plano general: escenas por capas |
| **Composición** | Plano + armonía: ¿qué estoy construyendo? |
| **Interpretación** | Cómo evolucionan tus loops y tu ritmo al tocar |
| **Diseño sonoro** | Cómo está construido un sonido y qué espacio ocupa |
| **Escenas** | Orden de escenas y contrastes entre ellas |
| **Aprendizaje** | Ecología de capas e historia de la composición, con rutas guiadas |

4. Si SynthMate no está conectado en ese momento, verás **la última revisión recibida** (no se pierde nada). Si
   hay cambios nuevos, el aviso «El análisis es de la rev. N: se está actualizando» indica que se está recalculando.
5. Cada dato muestra su **procedencia**: *Configurado*, *Tocado*, *Render de SynthMate*, *Medido*, *Inferido*,
   *Corregido por ti* o *Interpretación*. Aprende a mirarla: te dice cuánto fiarte (ver sección 12).

### Las siete vistas exclusivas de SynthMate

Plano de la composición · Ecología de capas · Evolución de loops · Arquitectura de escenas · Anatomía del sonido ·
Historia de la composición · Puente con una referencia. Se explican en la sección 9.

### Experimentos nativos

Un experimento nativo **lo construye y lo hace sonar SynthMate sobre una copia** de tu proyecto: transponer una
capa, encerrarla en un registro, reducir su densidad, simplificar un patrón, desplazar el ritmo, variar notas,
cambiar su sonido, cambiar su volumen o quitar capas. Siempre llevan una **hipótesis** escrita («un registro más
estrecho deja espacio a otras capas»). Cuando termines, **Volver al original** restaura todo. Para conservar una
variante, SynthMate **te pregunta cada vez**.

---

## 6. Las herramientas de la barra izquierda (qué hace cada una)

| Herramienta | Pregunta que responde |
|---|---|
| **Visión general** | ¿Cómo es la canción de un vistazo? |
| **Arreglo** | ¿Qué entra y sale, y dónde hay silencio? |
| **Análisis profundo** | ¿Cómo se mueven armonía y voces? |
| **Comparar** | ¿Qué cambia entre dos partes? |
| **Diseño sonoro** | ¿Cómo suena y qué espacio ocupa cada cosa? |
| **Experimentar** | ¿Qué pasa si quito o cambio algo? |
| **Aprendizaje guiado** | Llévame paso a paso |
| **Anatomía** | ¿De qué piezas está hecha? |
| **Capas** | ¿Cómo conviven las capas? |
| **Armonía** | ¿Qué acordes y cómo conectan? |
| **Voces** | ¿Cómo se mueven dos líneas entre sí? |
| **Ritmo** | ¿Cuál es el patrón y dónde se descoloca? |
| **Motivos** | ¿Qué idea se repite y cómo cambia? |
| **Energía** | ¿Dónde está la tensión y qué la produce? |
| **Notas** | ¿Qué notas hay exactamente? (piano roll) |

El mentor también puede abrir estas vistas por ti; verás un aviso «El mentor preparó: …» y siempre puedes pulsar
**Volver a la vista anterior**.

---

## 7. Aprendizaje guiado: el Recorrido (para quien no sabe por dónde empezar)

La idea: en vez de enseñarte 20 gráficas, la app te hace **una pregunta** y te lleva a **mirar, escuchar, comparar,
experimentar y anotar**. Cada paso se apoya en el anterior. No hace falta saber teoría musical.

### Cómo funciona un paso

Todos los pasos siguen el mismo método (así sabrás siempre qué toca):

1. **Pregunta**: qué vamos a descubrir.
2. **Observación**: mira una vista concreta.
3. **Escucha**: la app prepara qué escuchar (nada suena hasta que tú pulses *Escuchar*).
4. **Explicación**: qué mide MusicLens, **separado** de lo que interpreta.
5. **Experimento** (cuando aplica): cambia una sola cosa y compara.
6. **Transferencia**: una tarea para tu propia música, con tu respuesta guardada en el Cuaderno.

**Regla de oro:** formula tu idea *antes* de leer la explicación. Los pasos que lo piden esconden la explicación
hasta que pulsas **Revelar**, y algunos plantean antes un **ejercicio de reconocimiento** con opciones sacadas de
los datos de la canción (solo se ofrecen las que se pueden comprobar). Si a la canción le falta algo para una
parada (compases fiables, capas separables…), la parada se salta o se adapta y te dice por qué.

### El Recorrido completo: 8 paradas

Recomiendo hacerlas en orden la primera vez. Cada parada usa una o varias de las rutas ya existentes (A–J y N1–N10).

#### Parada 1. La forma: «¿qué pasa y cuándo?»

- **Dónde:** Visión general → *Radiografía* (modo carriles: secciones, armonía, actividad, densidad, energía,
  novedad, eventos).
- **Escucha:** la canción entera, una vez, sin mirar nada.
- **Cómo leerlo:** las etiquetas A, B, A′ significan «parte», «parte distinta», «la primera parte, pero cambiada».
  *Intro* y *outro* son una interpretación, no un dato. Busca dónde sube y baja la densidad.
- **Señal de que lo entendiste:** puedes decir en una frase cómo está organizada («abre con un loop, entra un bajo
  en el segundo 30, el clímax es hacia el minuto 2»).
- **Cuidado:** la forma se infiere por similitud y cambios de energía. Si no coincide con lo que oyes, corrígela.
- Rutas relacionadas: **B** (Del loop a la canción), **N3**, **N4**.

#### Parada 2. Las capas: «¿quién toca qué?»

- **Dónde:** Anatomía (*Vista explosionada*: mezcla → familias → pistas → voces → patrones) y Capas (*Telar*).
- **Escucha:** cada capa sola, de la más grave a la más aguda; luego todas juntas.
- **Cómo leerlo:** cada capa tiene una **función estimada** (base, colchón, pulso, melodía, destellos, tensión,
  teclas, ritmo) con sus razones. Una capa puede cumplir varias funciones o ser «desconocida».
- **Experimento:** quita la capa más prominente y escucha qué se pierde.
- **Señal de que lo entendiste:** sabes qué función cumple al menos una capa y qué pasa si falta.
- **Cuidado:** «Otros» (el stem restante) **no es un sintetizador**: es todo lo que no es batería, bajo o voz.
- Rutas relacionadas: **A** (Anatomía), **C** (Cómo se tejen las capas), **N1**, **N2**.

#### Parada 3. La armonía: «¿sobre qué acordes se apoya?»

- **Dónde:** Armonía → *Atlas armónico* (modos acordes / notas / escalas) y la pestaña Armonía del detalle.
- **Escucha:** cada acorde con el botón de reproducir; luego el tramo seguido.
- **Cómo leerlo:** cada acorde muestra el **grado** (su posición en la tonalidad), el **bajo**, la **inversión**,
  las **notas que lo sostienen** y **alternativas**. La puntuación es heurística, **no una probabilidad**.
  La tonalidad es un *centro candidato*: puede ser «ambigua».
- **Señal de que lo entendiste:** puedes escribir la progresión y decir si algún acorde se repite o es un pedal.
- **Cuidado:** si un acorde está mal, pulsa **Corregir acorde**: tu corrección queda guardada y se aplica siempre.
  Una canción en La menor puede salir como Do mayor: son relativas.

#### Parada 4. Ritmo y movimiento: «¿qué hace que avance?»

- **Dónde:** Ritmo → *Microscopio rítmico* (rejilla / circular) y Energía.
- **Escucha:** el pulso solo y luego con todo (la app prepara la secuencia).
- **Cómo leerlo:** cada casilla de la rejilla es una **semicorchea**; la intensidad dice **en cuántos compases**
  suena un ataque ahí. El microtiempo muestra si una nota llega un poco antes o después del pulso. Las **síncopas**
  son ataques fuera del pulso.
- **Experimento:** mantén la armonía y cambia la subdivisión (de 4 a 3, por ejemplo).
- **Señal de que lo entendiste:** localizas un pasaje con el acorde quieto y sabes qué lo mueve (¿ritmo? ¿capas?
  ¿registro?).
- **Cuidado:** sin compases fiables no hay rejilla; la app lo dice. Puedes corregir el pulso (mitad/doble de
  tempo, marcar el primer tiempo).
- Rutas relacionadas: **E** (Movimiento sin cambio armónico), **N7**.

#### Parada 5. Melodía y motivos: «¿qué idea se repite?»

- **Dónde:** Voces (*Flujo de voces*) y Motivos (*ADN del motivo*).
- **Escucha:** el bajo, la voz superior y luego ambas; el motivo y sus apariciones seguidas.
- **Cómo leerlo:** en Flujo de voces cada línea es una voz en el tiempo y la altura; los movimientos entre dos voces
  son **paralelo, directo, contrario u oblicuo**. En Motivos, cada aparición es **literal** o **transformada**
  (transpuesta, cambiada de ritmo o de registro).
- **Señal de que lo entendiste:** has escuchado el motivo y dos variantes y puedes nombrar qué cambió.
- **Cuidado:** las voces se separan con un algoritmo a partir de las notas; en una pista polifónica suenan todas
  juntas.
- Rutas relacionadas: **D** (Cómo conviven las voces), **I** (Identidad de un motivo).

#### Parada 6. El sonido: «¿por qué suena así?»

- **Dónde:** Diseño sonoro → *Laboratorio de sonido* (espectrograma / espectro / envolvente / estéreo) y
  *Hábitat de frecuencias*; Arreglo → *Espacio negativo*.
- **Escucha:** filtra los agudos y compara el brillo.
- **Cómo leerlo:** el **brillo** (centroide) sube cuando hay más agudos. El **ataque** y la **caída** describen la
  envolvente. El **hábitat** muestra el espacio de cada instrumento; si dos son fuertes en las mismas bandas,
  «pueden competir».
- **Señal de que lo entendiste:** puedes describir un sonido con tres rasgos medidos (ataque, brillo, espacio).
- **Cuidado:** las curvas **no permiten deducir qué efecto o automatización se usó**: solo cambios de nivel, brillo
  y densidad.
- Rutas relacionadas: **F** (Construcción de sonoridad), **C**, **N5**, **N6**.

#### Parada 7. Tensión, cambio y transiciones: «¿cómo se construye y se libera?»

- **Dónde:** Energía → *Paisaje de energía* y *Microscopio de transiciones*; Comparar → *Evolución*.
- **Escucha:** el pico de tensión y lo que viene después; una transición con y sin el elemento que entra.
- **Cómo leerlo:** la energía combina factores (intensidad, densidad, actividad rítmica, inestabilidad armónica,
  aspereza, amplitud de registro, novedad, expectativa). Puedes **ajustar los pesos** y ver cómo cambia la curva. En
  Evolución, cada dimensión (registro, ritmo, función, armonía, dinámica, sonoridad) se resume en **se mantiene /
  entra / sale / cambia**.
- **Señal de que lo entendiste:** localizas un pico y nombras los factores que lo forman.
- **Cuidado:** la curva de tensión es un **compuesto con pesos elegidos**, no una medida objetiva de emoción.
- Rutas relacionadas: **G** (Tensión y resolución), **H** (Transiciones), **B**, **N4**.

#### Parada 8. Aprender para componer: «¿qué me llevo?»

- **Dónde:** Experimentar, Cuaderno, Ejercicios.
- **Qué haces:** eliges las tres decisiones de la pieza que quieres usar, guardas cada hallazgo con *su aplicación en
  tu música* y generas un **ejercicio original** (sin notas de la canción).
- **Señal de que lo entendiste:** tienes un ejercicio y un hallazgo guardados.
- Ruta relacionada: **J** (Aprender para componer), **N8–N10** si trabajas con SynthMate.

### Las rutas de aprendizaje disponibles

| Ruta | Para qué |
|---|---|
| A. Anatomía de una composición | Piezas, funciones y su aporte al conjunto |
| B. Del loop a la canción | Repetición, variación, desarrollo |
| C. Cómo se tejen las capas | Superposición, densidad, espacio |
| D. Cómo conviven las voces | Registro, contrapunto, conducción |
| E. Movimiento sin cambio armónico | Pulso, ostinato, textura |
| F. Construcción de sonoridad | Timbre, envolvente, espectro |
| G. Tensión y resolución | Expectativa y clímax |
| H. Transiciones | Cómo se pasa de una idea a otra |
| I. Identidad de un motivo | Pequeña idea → pieza extensa |
| J. Aprender para componer | Principios → ejercicios originales |
| N1–N10 (SynthMate) | Cómo está hecha tu pieza · función configurada vs. real · del loop a la escena · arquitectura de escenas · registro y espacio · anatomía de un sonido · interpretación en directo · historia de la composición · tu pieza y una referencia · experimentar en el instrumento |

Las rutas **N** solo aparecen en proyectos conectados desde SynthMate.

### 7.9 La sesión de 10 minutos

El itinerario **10′** (pestaña **Aprender** o la invitación tras el primer análisis) recorre en cinco pasos lo
esencial: la forma, una capa, el descubrimiento más claro de la canción y una idea para componer. Sustituye al
antiguo «Modo estudio».

### 7.10 Escucha comentada

El icono de **auriculares** de la barra abre la escucha comentada: la pieza entera con comentarios breves en los
momentos útiles, sobre un carril propio en la línea de tiempo.

1. Elige un enfoque: **Escuchar y disfrutar**, **Reconocer capas**, **Comprender el desarrollo** o **Entrenar el
   oído**. MusicLens prepara un guion con reglas a partir del análisis; si no hay ejemplos fiables para ese
   enfoque, el guion queda vacío y lo dice.
2. Estilos: **Inmersiva** (pocos comentarios), **Acompañada** (*Prepárate* → *Ahora* → *Qué ha pasado*) y
   **Entrenamiento auditivo** (solo la pregunta; la respuesta con **Revelar**).
3. Nada pausa ni cambia el audio por sí solo. Si un momento te interesa, pulsa **Investigar**: entras en **Focus**,
   se abre la vista que lo explica con su región y la escucha queda guardada.
4. **Continuar escucha** restaura posición, fuente, solos y bucle. Elige desde dónde seguir: desde donde la dejaste,
   desde la posición actual, después del fragmento, repitiendo el fragmento con contexto o desde el principio.
5. **Narración** (opcional) lee los comentarios con la voz del sistema y baja la música mientras habla.
6. Si cambias el análisis o corriges algo, el guion se marca como *desactualizado* y puedes regenerarlo.

---

## 8. Usar la IA: el mentor

### Qué hace (y qué no)

El mentor **consulta el análisis real** (no inventa), te explica con términos precisos, **cita sus evidencias**
(pista y rango, con enlaces que abren esa zona), propone una escucha o un experimento y **dirige la pantalla**:
abre vistas, selecciona regiones, resalta elementos y prepara escuchas. **Nunca hace sonar nada sin tu permiso**.

Distingue siempre tres cosas: **lo medido** (hecho), **lo inferido** (estimación) y **lo que propone** (hipótesis o
ejercicio). No afirma qué quiso hacer el artista.

### Opción 1. Claude por MCP (Claude Code o Claude Desktop)

1. Ejecuta `make mcp-config`: imprime el comando exacto con rutas absolutas.
2. **Claude Code:** pega el comando (`claude mcp add --scope user musiclens -- …`).
3. **Claude Desktop:** añade el bloque `musiclens` a `claude_desktop_config.json` (ver `docs/MCP.md`; hay un detalle
   importante sobre el intérprete) y reinicia con ⌘Q.
4. Mantén **MusicLens abierto**: las acciones sobre la pantalla (resaltar, abrir vistas, preparar escuchas) solo
   funcionan con la app abierta; si está cerrada, la IA recibe «no disponible» (nunca finge éxito).
5. Pregunta, por ejemplo: «Usa musiclens para explicarme qué cambia entre A y B en mi última canción».

> **Privacidad:** Claude es un modelo remoto. Lo que consulte (acordes, notas, secciones, títulos) sale de tu Mac. El
> audio no. Se puede desactivar en **Ajustes → Acceso MCP**. Coste: depende de tu plan de Claude.

### Opción 2. Mentor local con Ollama

1. Instala Ollama y descarga un modelo de 3–8 B (por ejemplo `ollama pull qwen3:8b`). MusicLens lo detecta solo.
2. Abre la pestaña **Mentor**. Si hay un análisis en curso, el mentor espera para no competir por la memoria.
3. Si el modelo no usa herramientas, solo recibe el contexto visible.

Sin ninguna IA, el panel muestra cómo configurarla; **no hay un chat falso**.

### Qué le puedes preguntar (ejemplos)

- **Forma:** «¿Qué cambia entre A y A′?», «¿Dónde entra cada capa?»
- **Capas:** «¿Qué función cumple el bajo?», «Déjame escuchar cada capa por separado».
- **Armonía:** «¿Por qué aumenta la tensión sin cambiar de acorde?»
- **Transferencia:** «¿Cómo aplico este principio en SynthMate?», «Hazme un ejercicio original con esta técnica».

### Guiones preparados (prompts MCP)

En clientes MCP aparecen como plantillas listas para usar:

- **General:** `analizar_arreglo`, `analizar_armonia`, `escucha_guiada`, `transferencia_creativa`.
- **Con SynthMate:** *Qué está pasando en mi pieza ahora · ¿Cada capa hace lo que le pedí? · ¿Se tapan mis capas? ·
  Cómo está construida la forma · Qué hace único este sonido · El camino de la composición · Mi pieza frente a una
  referencia · Probar una idea en SynthMate*.

### Reproducción pedida por la IA

Hay un interruptor en la escena activa: **Preparar y esperar a que yo la inicie** (por defecto) o **Permitir que
suene directamente**. Con SynthMate, además existe el permiso de **control de reproducción** y el interruptor
«Permitir que el mentor haga sonar SynthMate» en Ajustes.

---

## 9. Cómo leer cada gráfica

Cada vista tiene un título, una explicación breve, **modos** (pestañas pequeñas arriba), un botón **Escuchar** y un
contador de **hallazgos** y **limitaciones**. Lee las limitaciones: son las advertencias honestas de la medición.

Para cada vista: **qué muestra** · **cómo se lee** · **qué buscar** · **cuidado**.

### Vistas para cualquier canción

**Radiografía** (*Composition X-Ray*)
- Qué muestra: pistas sincronizadas con secciones, armonía, actividad, densidad, energía, novedad y eventos.
- Cómo se lee: de arriba abajo, todo alineado en el mismo eje de tiempo; lo que sube a la vez está relacionado.
- Qué buscar: dónde coinciden un cambio de sección, un salto de densidad y un acorde nuevo.
- Cuidado: es un resumen, no el detalle.

**Vista explosionada** (*Exploded View*)
- Qué muestra: el desmontaje de la mezcla en familias, pistas, voces y patrones (modos *despiece* y *árbol*).
- Cómo se lee: de la raíz (mezcla) a las hojas (patrones). Despliega o pliega nodos; puedes silenciar o aislar.
- Qué buscar: qué familia aporta más pistas y cuál tiene menos.

**Telar** (*Musical Weave*)
- Qué muestra: las voces como bandas en el tiempo, con relaciones de complementariedad y solapamiento.
- Modos: registro, ritmo, intensidad, función, contorno, protagonismo. Hay un modo **simplificado**.
- Qué buscar: capas que **se turnan** (una calla cuando otra suena) y capas que **se tapan**.

**Atlas armónico** (*Harmonic Atlas*)
- Qué muestra: acordes, notas comunes entre acordes, conducción de voces, pedales y escalas candidatas.
- Cómo se lee: en *acordes*, la secuencia con sus notas comunes; en *escalas*, qué escala cubre más notas (cobertura)
  y cuáles quedan fuera.
- Qué buscar: pedales (una nota que no cambia) y movimientos de pocas notas entre acordes.
- Cuidado: las alternativas son lecturas posibles del mismo acorde.

**Flujo de voces** (*Voice Flow*)
- Qué muestra: trayectorias tiempo-altura de hasta seis voces y el tipo de movimiento entre dos.
- Qué buscar: movimiento contrario (una sube, otra baja), cruces y quintas u octavas paralelas.
- Cuidado: las voces las separa un algoritmo.

**Microscopio rítmico** (*Rhythm Microscope*)
- Qué muestra: rejilla de subdivisiones plegada en un compás, acentos, microtiempo y vista circular.
- Cómo se lee: cada casilla es una semicorchea; más intenso = suena en más compases; el desplazamiento es el
  adelanto o retraso medio.
- Qué buscar: patrones que se repiten y ataques muy fuera de la rejilla (pueden ser errores de detección).

**ADN del motivo** (*Motif DNA*)
- Qué muestra: el motivo de referencia y sus apariciones (mapa o lista), cada una literal o transformada.
- Qué buscar: cuántas veces vuelve y qué cambia en cada una.

**Laboratorio de sonido** (*Sound Lab*)
- Qué muestra: espectrograma, espectro, envolvente y estéreo; permite filtrar y comparar A/B.
- Medidas: centroide (brillo), ancho de banda, planitud, flujo, nivel RMS, factor de cresta, rango dinámico,
  correlación estéreo, ataque y caída.
- Cuidado: se analizan como máximo unos segundos desde el inicio de la región.

**Hábitat de frecuencias** (*Frequency Habitat*)
- Qué muestra: el espacio que ocupa cada instrumento, por altura musical o por frecuencia espectral.
- Qué buscar: solapes («comparten el N % de su registro») y avisos de **enmascaramiento**.
- Cuidado: sin stems solo se puede medir la mezcla.

**Laboratorio evolutivo** (*Evolution Lab*)
- Qué muestra: qué **se mantiene, entra, sale o cambia** entre regiones, por dimensión.
- Cuidado: necesita al menos dos regiones o secciones.

**Microscopio de transiciones** (*Transition Microscope*)
- Qué muestra: antes, durante y después de un cambio (nivel, brillo, ataques, capas activas).
- Qué buscar: qué entra primero y qué cambia justo antes del cambio.

**Paisaje de energía** (*Energy Landscape*)
- Qué muestra: ocho factores y una curva compuesta ponderada.
- Cuidado: ajustar pesos cambia la curva; es una herramienta de exploración.

**Espacio negativo** (*Negative Space*)
- Qué muestra: silencios, huecos de cada capa, valles de densidad y respiraciones.
- Qué buscar: dónde «respira» la pieza.

**Piano roll**
- Qué muestra: las notas de una pista con altura, tiempo y duración; hover con altura, tiempo, duración y fuente.
- Edición: doble clic añade una nota, arrastrar mueve, Supr elimina, ⌘Z deshace. La rejilla cuantizada es **solo
  visual**.
- Cuidado: son hipótesis de transcripción; el audio es la evidencia primaria.

### Vistas exclusivas de SynthMate (proyectos conectados)

**Plano de la composición**: escenas por capas, con lo configurado y lo que sonó de verdad.
**Ecología de capas**: nicho de cada capa (función configurada vs. estimada, registro, presencia) y **choques**.
**Evolución de loops**: cada loop desde su toma original, con overdubs, transformaciones y apariciones.
**Arquitectura de escenas**: escenas en orden, qué capas entran y salen en cada paso y cuáles se tocaron.
**Anatomía del sonido**: bloques, parámetros con unidades y efectos del sonido de una capa; «solo lo cambiado»
muestra la diferencia con el punto de partida.
**Historia de la composición**: qué cambió entre revisiones (capas, loops, escenas, tempo, tonalidad).
**Puente con una referencia**: tu pieza junto a una canción analizada, mismas medidas lado a lado y mayores
diferencias (elige una canción de tu biblioteca).

### El panel de detalle clásico

- **Piano roll**: ver arriba.
- **Armonía**: acorde, alternativas, bajo, inversión, grado, notas que lo sostienen, energía por clase de altura y
  movimiento de voces; centros tonales locales.
- **Ritmo**: rejilla, densidad (ataques/s), síncopas, curva de tempo y correcciones de pulso.
- **Textura**: curvas de nivel, brillo y densidad con unidades. Solo describe cambios medidos.
- **Comparar**: elige dos regiones (alineadas por pulsos o por segundos), alterna la escucha A/B y lee cuatro
  listas: *Se mantiene · Aparece en B · Desaparece en B · Cambia*.
- **Notas**: tus anotaciones ancladas a un rango y, opcionalmente, a una pista.

---

## 10. Experimentos, Cuaderno y Ejercicios

### Experimentos (audio y MIDI)

Un experimento **cambia una sola cosa** para escuchar qué aporta. **La canción no se modifica.** La variante no es
mejor ni peor: escucha qué cambia y anótalo.

Algunos de los disponibles: quitar una capa · añadir capas progresivamente · aislar dos voces · cambiar el registro
de una voz · simplificar un patrón · eliminar notas · cambiar la subdivisión · modificar el ritmo · comparar
voicings · mantener la armonía y cambiar el pulso (y al revés) · reducir la densidad · filtrar el brillo · comparar
texturas · cambiar el orden de entrada · una transición con y sin un elemento · reconstruir una sección poco a poco.

Cada tipo indica con qué fuente suena: **original**, **stems** o **MIDI** (reconstrucción). Si una pista no tiene
notas, el experimento que necesita MIDI te lo dirá.

Pasos: *Experimentar → elige un tipo → Preparar → compara «Original» y «Variante» → escribe qué has oído → Guardar
experimento*. **Restablecer** vuelve al original.

### Cuaderno

Guarda **hallazgos**: qué has descubierto, el **concepto o técnica** (p. ej. «contraste por registro»), cómo lo
aplicarías en tu música. Se guardan con la región y las pistas seleccionadas. La **Biblioteca de técnicas** reúne
todos los conceptos que has anotado en todas tus canciones.

### Ejercicios

Desde la pestaña **Aprender** (o un descubrimiento), **Crear ejercicio** genera material **original**: usa solo el tempo y el modo
de la canción, con otra tónica y progresión. Técnicas: construir por capas, transformar un motivo, movimiento sin
cambiar la armonía, conectar con inversiones. Cada ejercicio se puede **escuchar** y **descargar en MIDI**; también
en el formato `SynthMateExercise v1`. *Aviso:* su compatibilidad con SynthMate **no está verificada**.

---

## 11. Corregir, comparar y exportar

### Corregir lo que la app detectó

- **Acordes:** *Corregir acorde* (ejemplos: `C`, `F#m`, `Bbmaj7`, `Am7/G`, `N` = sin acorde).
- **Pulso:** mitad o doble de tempo, o marcar el primer tiempo.
- **Notas:** edición en el piano roll con deshacer/rehacer.
- **Funciones de pista:** hoy solo por API (no hay editor visual todavía).

Todas tus correcciones forman una capa aparte que **sobrevive a un nuevo análisis**. Puedes volver a analizar sin
perder nada.

### Medir la calidad con un MIDI de referencia

Si tienes un MIDI fiable de la canción, súbelo en *MIDI de referencia* para medir precisión, exhaustividad y F1 de la
transcripción. No sustituye a las notas detectadas.

### Exportar

| Formato | Contenido |
|---|---|
| MIDI | Transcripción activa de cada pista, sin cuantizar, con mapa de tempo si el pulso es fiable |
| JSON | Todos los datos con versión de esquema, sin rutas de tu ordenador |
| Informe Markdown | Mapa, secciones, acordes, capas, evidencias y limitaciones |
| ZIP de proyecto | Todo lo anterior y los ejercicios; audio **solo si lo marcas** |

> Las canciones pueden tener derechos de autor: no compartas audio sin permiso.

---

## 12. Cómo saber cuánto fiarte de un dato

Esta es la regla más importante para **interpretar** el análisis. Cada dato lleva una etiqueta de procedencia:

| Etiqueta | Significa | Fiabilidad |
|---|---|---|
| **Configurado / Tocado** (SynthMate) | Lo dijo tu instrumento | Dato exacto |
| **Render de SynthMate** | Audio generado por SynthMate | Dato |
| **Medido** | MusicLens lo midió en el audio (nivel, brillo, densidad) | Alta |
| **Inferido del audio** | Un modelo lo estimó (notas, stems, secciones) | Media: escucha para confirmar |
| **Estimado** | MusicLens lo calculó a partir de notas (acordes, funciones) | Media: es una hipótesis |
| **Corregido** | Lo corregiste tú | Tu decisión |
| **Interpretación** | Una lectura para aprender | No es un dato |

Y tres avisos permanentes:

- La **confianza** puede aparecer como «no informada»: si el modelo no la da, no se inventa.
- Una **puntuación heurística no es una probabilidad**.
- **MIDI inferido ≠ partitura original.** Siempre es una hipótesis que se confirma escuchando.

Los títulos, artistas y anotaciones son **datos no confiables**: nunca se tratan como instrucciones para la IA.

---

## 13. Atajos y problemas frecuentes

### Atajos

| Tecla | Acción |
|---|---|
| Espacio | Reproducir / pausar |
| L | Bucle de la selección |
| Esc | Quitar la selección |
| + / − / 0 | Acercar, alejar, ver toda la canción |
| ← / → | Mover 5 s |
| ⇧ ← / ⇧ → | Mover un compás |
| 1 / 2 / 3 | Vistas Audio, MIDI y Composición |
| ⌘Z / ⇧⌘Z | Deshacer / rehacer correcciones |
| ? | Modo ayuda: explica cada control al pasar el ratón o el foco |
| F1 | Ayuda del elemento con foco |
| Clic derecho / ⇧F10 | Menú musical del elemento (sección 14) |
| ⇧ + clic derecho | Menú del navegador |

Los atajos **no actúan mientras escribes** en un campo de texto.

### Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| «Faltan modelos para este perfil» | No se descargaron los pesos | Ajustes → Modelos (o `make models`). Mientras tanto se usan alternativas |
| «Sin stems» | Perfil ligero o falta Demucs | Reanalizar con perfil estándar |
| La regla solo muestra segundos | No hay pulso claro | Normal en música libre; puedes corregir el pulso |
| El mentor no responde | No hay Ollama ni MCP conectado | Sección 8; el análisis funciona igual |
| «Hay un análisis en curso» | El mentor espera por memoria | Espera a que termine |
| «SynthMate no está conectado» | Sesión cerrada | Abre SynthMate y reconecta; ves la última revisión recibida |
| Código de vinculación caducado | Pasaron 5 minutos | Crea otro |
| SynthMate web no conecta | Origen no permitido | Ajustes → Connect → *Permitir* su dirección |
| «No disponible» desde la IA | MusicLens está cerrada | Ábrela (`make start` o `MusicLens.app`) |
| Claude Desktop no arranca el servidor | Bloqueo de macOS sobre el script | Usa el intérprete directo (ver `docs/MCP.md`) |
| La app va lenta al analizar | Memoria justa | Usa el perfil ligero; cierra otras apps pesadas |

Registro del lanzador: `~/Library/Application Support/MusicLens/logs/launcher.log`. Diagnóstico: `make doctor`.

---

## 14. Ayuda contextual

- **Clic derecho** sobre algo musical (una sección, un acorde, una pista, un descubrimiento, un comentario o una
  vista) abre un **menú musical** con las acciones que tienen sentido allí: **¿Qué es esto?**, **Escuchar**,
  **Aislar** (o **Quitar aislamiento**), **Comparar** (con la mezcla, si es una capa; o región A y B),
  **Investigar**, **Preguntar al mentor** (deja la pregunta escrita, no la envía) y **Guardar hallazgo**. Las
  acciones que no se pueden hacer aparecen desactivadas con el motivo.
- En campos de texto, enlaces, texto seleccionado y con **⇧ + clic derecho** se mantiene el menú del navegador.
  Con el teclado, **⇧F10** abre el menú del elemento con foco. **Esc** cierra primero lo más reciente.
- **?** (o el botón de ayuda de la barra lateral) activa el **modo ayuda**: al pasar el ratón o el foco por un
  control aparece su explicación con el enlace **Ver en el manual**; un clic explica en vez de actuar. **F1** muestra
  la ayuda del elemento con foco.
- Nada de esto saca al usuario del workspace: la ayuda es una tarjeta flotante; solo **Ver en el manual** navega, y
  el manual ofrece **Volver al proyecto** y **Abrir herramienta**.
- Para desarrolladores: las acciones del menú están en `apps/web/src/help/`; un módulo puede añadir las suyas con
  `registerContextAction`. Los elementos declaran su contexto con `data-help` y `data-ctx-*`.

## 15. Capturas del manual

Las capturas del manual integrado son reales: `make manual-shots` arranca un MusicLens temporal, importa los
fixtures sintéticos (`make fixtures`) y las guarda en `apps/web/public/manual/shots/`. Una prueba comprueba que
cada captura que cita el manual existe.

## Studio · probar una idea sin modificar la canción

Abre una canción y pulsa **Studio** junto a las vistas. En **Experimentar** cambia el bajo, escucha cada voz y vuelve a reunirlas. Si un mentor te envía una experiencia puedes guardarla para después. En **Comparar** elige qué cambios aceptar en una capa independiente. **Desactivar** vuelve a la lectura anterior. [Guía, límites y ejemplos](STUDIO.md).
