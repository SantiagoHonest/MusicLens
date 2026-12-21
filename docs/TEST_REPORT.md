# Informe de pruebas

Fecha: 21/12/2026 (experiencia pedagógica; las cifras de modelos y rendimiento son del 20/12/2026).

- **Equipo:** MacBook con Apple M5, 16 GB y macOS 27.2.
- **Software:** Python 3.11.18, torch 2.16.0 (MPS), Node 24.13, Playwright 1.66 con Google Chrome instalado.
- **Origen de los datos:** todas las cifras se midieron en esta máquina. Los datos de los modelos están en
  [model-evaluation.json](model-evaluation.json).

## Suites

| Suite | Comando | Resultado |
|---|---|---|
| Lint Python | `ruff check .` | Sin avisos |
| Lint, tipos y build web | `eslint .`, `vue-tsc --noEmit`, `vite build` | Sin errores |
| Python (motor, API, worker, MCP) | `pytest` | **260 pasan**, en 50 s |
| Unitarias web | `vitest run` | **64 pasan** (12 archivos) |
| E2E y sincronía | `playwright test` | **12 pasan** y 1 se omite (solo captura), en 1 min |
| Capturas del manual | `make manual-shots` | 16 capturas reales, 4 pruebas pasan |
| Cliente real de SynthMate | `make connect-crosscheck` | Todas las comprobaciones pasan |
| Modelos reales | `scripts/evaluate_models.py` | 7 fixtures, ver abajo |

Casos de error cubiertos por pytest y E2E:

- **Archivos:** archivo corrupto, extensión no admitida, nombre de archivo malicioso, rutas con escape, disco
  insuficiente, duración y tamaño excesivos.
- **Trabajos:** cancelación en cola y en curso (kill real del grupo de procesos), caída del worker durante un trabajo
  (pasa a `interrupted`), reintento, un solo worker, reanálisis fallido (conserva el último resultado bueno).
- **Modelos y análisis:** pesos ausentes (degradación), descarga sin consentimiento rechazada, audio sin pulso
  (sin compases), proyecto vacío.
- **Seguridad:** token ausente, Host y Origin ajenos.
- **Correcciones:** que sobrevivan a un nuevo análisis, deshacer y rehacer, correcciones inválidas.
- **Mentor:** Ollama ausente, modelo sin herramientas, tope de rondas, ronda con herramientas que no devuelve nada
  (se repite sin herramientas).
- **MCP:** app cerrada, acceso desactivado, HTTP sin token.
- **Experiencia pedagógica:**
  - técnicas que un fixture no contiene no se emiten, y las que no se pueden comprobar quedan en `skipped`;
  - hipótesis sin detección → `not-found`, nunca «falsa»;
  - escrituras MCP sin `confirm`;
  - guion desactualizado tras una corrección;
  - comentarios inválidos o duplicados (422);
  - «No hay ejemplos fiables» en lugar de inventar comentarios;
  - un comentario inexistente no llega a la ventana;
  - sin permiso del usuario nada suena (repetir, continuar escucha, abrir guion);
  - menú del navegador en campos, enlaces, texto seleccionado y con ⇧;
  - dos vistas calculando a la vez el mismo análisis (antes fallaba por la clave única de la caché).

## Sincronía de audio

`e2e/sync.spec.ts` ejecuta el `AudioEngine` real en un `OfflineAudioContext` con un WAV de impulsos (un clic por
segundo) y una capa de notas sintetizada en los mismos instantes.

| Medida | Resultado | Objetivo |
|---|---|---|
| Audio frente a notas, desde 0 s | 0,02 ms de diferencia máxima | < 30 ms |
| Tras un seek a 2,5 s (mitad de un trozo) | 0,04 ms entre capas; el siguiente clic cae a 0,500 s + offset | < 30 ms |
| Desfase común de arranque | 6,0 ms (fundido de entrada), igual en todas las capas | — |

Esto mide la programación del motor. No mide la latencia de salida del hardware, que el navegador compensa.

## Modelos sobre fixtures sintéticos (perfil estándar)

Los fixtures se generan con `make fixtures`: sintetizador propio y ground truth en `truth.json` y `reference.mid`.

**Criterios:**

- Notas: tolerancia de onset de 50 ms y altura exacta; los offsets se miden aparte.
- Pulsos: ±70 ms. Límites de sección: ±1 s.

**Aviso:** los umbrales de Basic Pitch y los parámetros de estructura y tonalidad se ajustaron con estos mismos
fixtures. Las cifras son optimistas para música real y no deben leerse como precisión general.

### Pulso, armonía y forma

| Fixture | Duración | F1 pulsos | F1 downbeats | Acordes (tríada) | Límites de sección F1 | Tonalidad (esperada) |
|---|---|---|---|---|---|---|
| piano_chords | 33,5 s | 0,667 (detecta la mitad del tempo) | 1,00 | 99,8 % | — | C mayor (C mayor) ✓ |
| ensemble | 30,3 s | 0,970 | 0,960 | 95,8 % | — | **C mayor (A menor) ✗, relativa** |
| aba | 53,9 s | 0,995 | 0,980 | 86,4 % | **1,00** (A B A′) | D menor (D menor) ✓ |
| variable_tempo | 32,0 s | 0,843 | 0,800 | 99,8 % | — | C mayor ✓ |
| no_pulse | 42,0 s | sin pulso claro ✓ (muestra segundos) | — | — | — | G mayor (no definida) |
| long_form | 3:31 | 0,958 | 0,979 | 86,4 % | 0,842 (P 1,0 · R 0,73) | D menor ✓ |

### Notas (F1; onset ±50 ms)

| Fixture | Pista | Basic Pitch (stem) | YourMT3+ |
|---|---|---|---|
| piano_chords | piano | 0,919 | 0,941 |
| variable_tempo | piano | 0,987 | 0,953 |
| aba | bajo | **0,966** | 0,400 |
| aba | batería | — | 0,930 |
| aba | «otros» (pad + arpegio + melodía) | 0,550 | — |
| aba | mezcla completa | — | 0,677 |
| ensemble | bajo | 0,848 | 0,658 |
| ensemble | batería | — | 0,757 |
| ensemble | mezcla completa | — | 0,827 |
| long_form | bajo | 0,984 | 0,309 |
| long_form | batería | — | 0,923 |
| long_form | mezcla completa | — | 0,672 |
| no_pulse | pad | 0,231 | sin notas |

Lectura:

- En el bajo, Basic Pitch sobre el stem gana con claridad. YourMT3+ gana en piano solo y es la única fuente para la
  batería.
- El stem «otros» mezcla varias capas, y ahí Basic Pitch genera muchos falsos positivos (precisión 0,43).
- La exactitud de offsets del bajo con Basic Pitch es baja (0,01): acierta el ataque, pero no la duración.
- Por todo esto, la fuente es elegible por pista y no se fusionan fuentes.

### Separación (SDR frente al stem de referencia)

| Fixture | Batería | Bajo | Otros |
|---|---|---|---|
| ensemble | 19,5 dB | **4,0 dB** | 8,0 dB |
| aba | 23,0 dB | 19,7 dB | 25,9 dB |
| long_form | 22,9 dB | 20,1 dB | 26,1 dB |

## Rendimiento (análisis completo en la app, perfil estándar)

Tiempos de pared medidos por el worker. Pico de RSS medido en el subproceso del modelo.

| Pieza | Audio | Total | Pulsos | Demucs | Basic Pitch (CPU) | YourMT3+ | Pico RSS |
|---|---|---|---|---|---|---|---|
| Conjunto en Re | 30 s | **23,9 s** | 2,2 s | 3,6 s | 2,8 s | 10,7 s | 1,6 GB |
| Estudio A B A′ | 54 s | 28,2 s | 2,8 s | 4,8 s | 3,3 s | 12,3 s | 1,7 GB |
| Forma larga | 3:31 | **69,5 s** | 2,8 s | 13,8 s | 7,7 s | 38,3 s | 2,0 GB |
| Proyecto MIDI | 33 s | 3,1 s | — | — | — | — | 0,4 GB |

En la evaluación por script, Demucs llegó a 2,2 GB sobre la pieza de 3:31. Ningún proceso de análisis superó
2,3 GB, muy por debajo del objetivo orientativo de 8 GB.

No es tiempo real: unas 3 veces más rápido que la duración del audio.

## Mentor local (Ollama 0.40.22)

Pregunta: «¿Qué cambia entre la sección A y la B?», con la selección 0:00–0:35 de *Estudio A B A′*.

| Modelo | Tiempo | Resultado |
|---|---|---|
| qwen3.5:9b | 25 s | Correcto. Formato Medición / Inferencia / Propuesta y citas [m:ss] clicables. |
| gemma4:12b | 53 s | Correcto, pero solo tras el ajuste descrito abajo. |

Fallo encontrado y corregido:

- **Síntoma:** con herramientas activadas, gemma4 en Ollama 0.40 consumía todo el presupuesto sin emitir texto. El
  primer intento acabó en un timeout de 300 s.
- **Corrección:** límite de 900 tokens por ronda y, si una ronda con herramientas termina vacía, se repite sin
  herramientas. Hay un test que lo cubre.
- **Mejora relacionada:** antes de añadir la progresión por sección al contexto, qwen afirmó que B mantenía la
  progresión de A, lo cual era falso. Con la progresión ya resumida respondió bien.

## Revisión visual

- Capturas reales en [screenshots](screenshots): biblioteca y workspace a 1440, 1280 y 390 px, armonía, composición
  con ritmo y estudio, mentor, tema oscuro, ejercicios y ajustes.
- Corregido tras revisarlas:
  - el zoom inicial no ocupaba todo el ancho;
  - acordes recortados («Dn»);
  - el mentor mostraba el Markdown en crudo;
  - la barra de vista se partía en varias líneas;
  - el inspector salía vacío sin stems;
  - la columna de cabeceras era demasiado ancha en móvil.

- Manual integrado: 16 capturas reales en `apps/web/public/manual/shots` (menú contextual, modo ayuda, recorrido,
  escucha comentada en Flow y en Focus, descubrimientos, relato, relaciones, sonido…). Corregido tras revisarlas:
  - en Focus, el área central quedaba vacía: ahora muestra la vista que explica el comentario junto a «Continuar
    escucha»;
  - la tarjeta del comentario investigado desaparecía en Focus.

## No probado o pendiente

- Conexión manual desde Claude Code: el servidor MCP está probado con el cliente del SDK.
- Grabación con micrófono real, y el permiso denegado en un navegador real: el código maneja `NotAllowedError`, pero
  no hay prueba automática.
- Música comercial: no se descargó ni se usó ninguna. Pruébala con tus propios archivos.
- Perfil profundo (Demucs 6 stems) en la app: el adaptador está probado aislado, pero no se midió en esta tanda.
- Flujo pedagógico con la app SynthMate abierta (vincular desde su interfaz, guion sobre un proyecto nativo real,
  Focus y variante): el contrato está probado con su cliente real, pero el fixture nativo dura 4 s y no tiene
  material para técnicas. Pendiente de verificar a mano con un proyecto real.
- Narración: depende de las voces del navegador; la atenuación y su restauración tienen prueba, la voz real no.
- F1 en macOS puede estar ocupado por el brillo; **?** y el botón de ayuda cubren el mismo uso.
