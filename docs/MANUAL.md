# Manual de MusicLens (borrador para revisión)

> **Estado:** borrador en texto plano. Cuando lo apruebes, este contenido se convierte en (1) la landing de manual
> dentro de la app y (2) los textos de ayuda del clic derecho. El texto de cada vista y de cada botón saldrá de
> `apps/web/src/i18n/es.ts` para que manual y ayuda contextual digan lo mismo.
>
> **Cómo revisarlo:** las partes entre `[verificar]` son detalles que hay que comprobar contra la interfaz real al
> implementarlo. Al final (sección 14) están las decisiones que necesito que tomes.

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

Al abrir la canción entras en el **workspace**. Lo primero que verás es la forma (secciones), los acordes y las
pistas. La sección 4 explica cada zona de la pantalla.

### Paso 4. Elige cómo seguir

- **Sin saber por dónde empezar** → ve a **Aprendizaje guiado** (sección 7). Te lleva paso a paso.
- **Con una pregunta concreta** → usa las herramientas de la barra izquierda (sección 6) o pregunta al mentor.
- **Solo escuchar** → pulsa Espacio y selecciona partes arrastrando sobre las pistas.

### Paso 5. Guarda lo que aprendas

Escribe **notas** ancladas a un rango, guarda **hallazgos** en el Cuaderno y crea **ejercicios** originales (sección
10). Exporta lo que necesites (sección 11).

> **Importante:** el archivo original nunca se modifica. Tus correcciones se guardan aparte y sobreviven si vuelves
> a analizar la canción.

---

## 4. Recorrido por la pantalla del workspace

```
┌────────┬────────────────────────────────────────────────┬──────────────┐
│ Barra  │ Cabecera: volver · título · estado · exportar   │              │
│ lateral├────────────────────────────────────────────────┤  Panel de    │
│ (Biblio│ Transporte: ▶ ■ posición · bucle · velocidad ·  │  contexto    │
│ teca,  │ volumen · metrónomo · fuente de escucha         │  ─ Contexto  │
│ Ejerci-├────────────────────────────────────────────────┤  ─ Estudio   │
│ cios,  │ Mapa de la canción + línea de tiempo            │  ─ Mentor    │
│ Ajustes)│  secciones · acordes · eventos · pistas        │              │
│        ├──────┬─────────────────────────────────────────┤              │
│        │ Rail │ Vistas de análisis (labs) y panel de    │              │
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

- **Contexto**: qué se mide en la selección (capas activas, progresión, motivos, eventos) y acciones rápidas
  (Escuchar, Aislar, Comparar, Crear ejercicio). La pestaña *Procedencia* dice de dónde sale cada dato.
- **Estudio**: la escucha guiada de seis pasos (sección 7.9).
- **Mentor**: chat con IA si la tienes configurada (sección 8).

### La barra de herramientas (rail)

Columna de iconos a la izquierda del workspace. Cada icono abre un **espacio de trabajo** (una disposición de una o
dos vistas). Siete son «modos» generales y el resto son herramientas concretas:

| Modos | Herramientas |
|---|---|
| Visión general · Arreglo · Análisis profundo · Comparar · Diseño sonoro · Experimentar · Aprendizaje guiado | Anatomía · Capas · Armonía · Voces · Ritmo · Motivos · Energía · Notas |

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
4. En SynthMate abre el **Panel Connect** y escribe el código. Usa la dirección que MusicLens muestra en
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

**Regla de oro del modo estudio:** formula tu idea *antes* de leer la explicación. Puedes ocultar la explicación y
revelarla con **Mostrar lo que mide MusicLens**.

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

### 7.9 El Modo estudio (panel derecho)

Una escucha de **seis pasos** sobre dos secciones de tu canción: *Observa el mapa → Escucha una capa → Formula una
hipótesis → Compara → Explica la técnica → Practica*. Es la versión corta del Recorrido, ideal para una sesión de
10 minutos.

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

Desde la pestaña Contexto o Estudio, **Crear ejercicio** genera material **original**: usa solo el tempo y el modo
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
| Clic derecho | Ayuda del elemento (ver sección 15) |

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

## 14. Decisiones que necesito de ti antes de implementar

1. **¿Un único «Recorrido completo» nuevo?** Hoy las rutas A–J son independientes. Propongo crear una ruta nueva
   que encadene las 8 paradas (sección 7) reutilizando los pasos existentes, y mantener A–J como rutas sueltas.
   Alternativa: solo ordenarlas y numerarlas en la interfaz.
2. **¿Dónde empieza un usuario novato?** Propongo que, tras el primer análisis, un banner ofrezca «¿Quieres que te
   guíe?» y abra la Parada 1. Alternativa: solo un botón fijo «Recorrido» en la cabecera.
3. **Fuente del contenido del manual.** Propongo datos estructurados en `apps/web/src/manual/` con textos en
   `i18n/es.ts` (misma fuente que la ayuda del clic derecho). Alternativa: renderizar este `.md` tal cual (más
   rápido, menos control del diseño).
4. **Capturas.** Propongo usar capturas reales de `docs/screenshots/` y esquemas SVG propios para los diagramas
   (sin dependencias nuevas). Si quieres capturas por cada vista, hay que generarlas con Playwright.
5. **Idioma.** Solo español, como el resto de la app. ¿Correcto?
6. **Sección SynthMate:** el paso 4 de «vincular» (dónde se escribe el código en SynthMate) lo tomo de los textos de
   la propia app («Panel Connect»). [verificar] el nombre exacto del panel en la versión actual de SynthMate: no se
   puede inspeccionar su repositorio.

---

## 15. Apéndice A: ayuda con clic derecho (diseño)

### Qué hace

Al hacer **clic derecho** sobre un elemento con ayuda, aparece una **pequeña tarjeta** junto al cursor con:

- **Título** (qué es).
- **Qué hace** (una frase).
- **Cómo se usa** (1–3 pasos o gestos).
- **Atajo** si lo tiene.
- Enlace «Ver en el manual» (abre la sección exacta).

Se cierra con Esc, clic fuera, desplazamiento o al pulsar otro elemento. Respeta «reducir movimiento».

### Dónde NO se activa (para no estorbar)

Hoy la app **no usa ningún clic derecho propio** (el menú de cada fila de la biblioteca se abre con clic normal), así
que no hay conflictos con acciones existentes. Para no romper hábitos del navegador, **se deja el menú nativo** en:

- campos de texto, áreas de texto, selectores y elementos editables (copiar y pegar);
- cuando hay texto seleccionado;
- enlaces y archivos arrastrables;
- **⇧ + clic derecho** en cualquier sitio (siempre abre el menú nativo; es la salida de emergencia);
- durante un arrastre (selección en la línea de tiempo, edición del piano roll).

### Qué elementos tendrán ayuda

- Barra lateral: Biblioteca, Ejercicios, Ajustes, tema, actualizar, plegar.
- Biblioteca: Importar, Grabar, filtros, orden, fila de canción, estado, etiquetas.
- Cabecera del workspace: volver, estado del análisis, exportar, MIDI de referencia, ajustes de análisis.
- Transporte: reproducir, detener, posición, bucle, velocidad, volumen, metrónomo, fuente de escucha.
- Línea de tiempo: regla, mapa, banda de secciones, banda de acordes, cabecera de pista (M, S, volumen, fuente),
  clip, zoom.
- Rail: cada espacio de trabajo y herramienta.
- Cada vista (lab): título, modos, botón Escuchar, hallazgos y limitaciones, y cada parámetro.
- Panel de detalle: cada pestaña y sus controles principales.
- Panel derecho: Contexto, Estudio, Mentor y sus acciones.
- Experimentos, Cuaderno y Ejercicios.
- Ajustes: modelos, Connect (código, permisos, orígenes, revocar), MCP, tema.
- Live Studio: indicador de conexión, revisión, modos y botones de reproducción en SynthMate.

### Ejemplo de tarjeta

> **Bucle A/B**
> Repite un tramo de la canción sin parar.
> *Cómo se usa:* arrastra sobre la regla o selecciona un rango en las pistas y pulsa **L**. Pulsa **L** de nuevo para
> salir.
> **Atajo:** L · [Ver en el manual]

### Cómo se implementaría (para decidir)

- Una directiva Vue (`v-help="'transport.loop'"`) que registra la clave de ayuda del elemento y un único componente
  global que escucha `contextmenu` y muestra la tarjeta. Los textos viven en `i18n/es.ts` bajo `help.*` y se
  reutilizan en el manual.
- El teclado y los lectores de pantalla también deben poder acceder: propongo que la tecla **?** (o `F1`) abra la
  ayuda del elemento enfocado. En pantallas táctiles, pulsación larga.

---

## 16. Apéndice B: diseño de la landing del manual (propuesta)

**Objetivo:** que no parezca una página de texto, sino una pequeña guía visual e interactiva dentro de la propia
app (ruta `/manual`, entrada «Manual» en la barra lateral y botón «?» en el workspace).

### Estructura de la página

1. **Hero:** título, una frase («Aprende a escuchar cómo se construye una canción») y dos tarjetas grandes para
   **elegir tu camino**: *Con un archivo de audio* / *Con SynthMate*. Un tercer enlace: *Quiero que me guíen*.
2. **«Qué puedes descubrir»:** las 8 dimensiones como una **línea de tiempo/ruta horizontal** con icono y pregunta
   de cada parada (es el mapa del Recorrido).
3. **Camino A, paso a paso:** *stepper* vertical de 5 pasos, cada uno con una captura real y una anotación sobre ella.
4. **Camino B, paso a paso:** diagrama SynthMate ↔ MusicLens ↔ IA y *stepper* de vinculación con el código de 6
   caracteres, tabla visual de permisos (con candados en los sensibles) y los 6 modos del Live Studio.
5. **Recorre la pantalla:** captura del workspace con **puntos numerados** que, al pasar el ratón, explican cada zona.
6. **El Recorrido guiado:** las 8 paradas como tarjetas expandibles (pregunta, dónde, qué escuchar, cómo leer, señal
   de que lo entendiste, cuidado).
7. **Galería «Cómo leer cada gráfica»:** una tarjeta por vista con miniatura, filtro por dimensión (forma, capas,
   armonía, ritmo, sonido, tensión) y detalle desplegable.
8. **Usar la IA:** comparativa visual Claude (MCP) / Ollama (local) / sin IA, con ejemplos de preguntas para copiar.
9. **¿Cuánto fiarte de un dato?:** escala visual de procedencia con las etiquetas de colores que ya usa la app.
10. **Atajos** como teclas ilustradas y **Problemas frecuentes** como acordeón con buscador.

### Comportamiento y diseño

- Navegación lateral fija con la sección actual resaltada (scroll-spy) y buscador del manual.
- Usa solo los tokens de `tokens.scss` (colores, espacios, radios), tema claro/oscuro y tipografía de la app.
  Ilustraciones en SVG propios y capturas reales; sin imágenes de stock ni librerías nuevas.
- Microinteracciones discretas (resaltado al pasar el ratón, expansión suave), respetando «reducir movimiento».
- Cada tarjeta de ayuda del clic derecho enlaza a su ancla del manual (`/manual#transporte-bucle`).
- Accesible: orden de foco, contraste AA, textos alternativos, navegable con teclado.
- Responsive: en pantallas estrechas la navegación se convierte en menú desplegable.
