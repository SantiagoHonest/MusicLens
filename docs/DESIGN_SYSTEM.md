# Sistema de diseño

Dirección: **mesa de estudio editorial**. La interfaz se parece más a un cuaderno de análisis que a un panel SaaS:
superficies planas, poco color y la música en primer plano. Elemento de identidad: la **tira de forma** (bloques
A · B · A′ proporcionales), que aparece en la biblioteca, en el mapa de la canción y en el inspector.

Fuente única: [apps/web/src/styles/tokens.scss](../apps/web/src/styles/tokens.scss). Ningún componente define colores
propios.

## Color

El tema oscuro es la experiencia principal. El tema claro redefine los mismos tokens semánticos
(`:root[data-theme='light']`).

| Token | Oscuro | Claro | Uso |
|---|---|---|---|
| `--ws` (`--bg`) | #101216 | #EEF0F4 | Fondo del espacio de trabajo |
| `--panel-1` (`--surface`) | #171A20 | #FFFFFF | Paneles, timeline, diálogos |
| `--panel-2` (`--panel`) | #1D2128 | #F6F7F9 | Barra lateral, cabeceras |
| `--raised` | #252A33 | #FFFFFF | Hover y elementos elevados |
| `--text` | #EDF0F5 | #171A20 | Texto |
| `--text-2` | #9BA5B5 | #4D5664 | Metadatos |
| `--text-3` | #8893A3 | #626C7C | Etiquetas pequeñas, marcas de eje, preguntas del laboratorio |
| `--border` | #303640 | #D9DDE4 | Divisiones |
| `--accent` | #9B87F5 | #6F57E8 | Acción principal y selección |
| `--focus` | #B3A3FF | #5A43D6 | Anillo de foco |

**Elementos musicales:** `--element-0` a `--element-7` (violeta, turquesa, azul, rosa, ámbar, verde, coral, gris
azulado). Cada elemento recibe un `colorIndex` estable desde la API. El color nunca es el único indicador: el carril
lleva el nombre, y la hipótesis se marca además con trama (`--unknown-hatch`) y la palabra «hipótesis». Otros tokens
del mapa: `--lane` y `--region-band`.

### Contraste medido (WCAG 2.1)

| Par | Oscuro | Claro |
|---|---|---|
| Texto sobre fondo | 16,4 : 1 | 15,3 : 1 |
| Secundario sobre panel | 7,0 : 1 | 7,4 : 1 |
| Terciario sobre panel (peor caso: `--raised` en oscuro) | ≥ 4,6 : 1 | ≥ 4,6 : 1 |
| Acento sobre panel | 6,0 : 1 | 5,0 : 1 |
| Foco sobre fondo | 8,6 : 1 | 5,7 : 1 |
| Colores de elemento sobre panel | 5,4–8,8 : 1 | 3,6–5,2 : 1 |

Ajuste del rediseño: `--text-3` pasó de #687383/#7A8494 (3,6 y 3,8 : 1) a los valores actuales para cumplir AA en
texto pequeño. Los colores de elemento en tema claro bajan hasta 3,6 : 1, así que solo se usan en marcas gráficas
(mínimo 3 : 1), nunca para texto.

## Tipografía

- **Interfaz:** fuente del sistema (SF Pro), 13 px; metadatos 12 px; etiquetas de banda 10–11 px en versalitas.
  Números tabulares en todas las cifras.
- **Nombres musicales:** New York, la serif del sistema (`ui-serif`), para títulos de canción, secciones (en
  cursiva), acordes y grados.
- **Escala:** título de biblioteca 28 px, título de canción 20 px, acorde actual 28 px.

## Espacio y forma

- Espaciado 4/8/12/16/24/32. Radios de 6 px (controles) y 10 px (diálogos y tarjetas).
- Una sola sombra, para diálogos y menús.
- Controles de 32 px en escritorio y 44 px con puntero táctil (`pointer: coarse`).

## Componentes

- **Botones:** `.btn` normal, `.primary` (una sola acción principal por vista), `.quiet`, `.danger`, `.icon` y
  `.small`.
- **Botones conmutables:** usan `aria-pressed` y muestran el color de acento cuando están activos.
- **Controles segmentados:** vistas, modo de escucha y perfil; usan `role="tab"` o `role="radio"`.
- **Avisos:** `.notice` neutro, `.warning` y `.error`, siempre con texto que explica qué pasó y qué hacer.
- **StatusBadge:** icono y texto para cada estado de análisis; nunca solo color.
- **Gráficos:** cada `LineChart` lleva texto alternativo y un `DataTable` desplegable con los datos.

## Vistas semánticas

- **Mapa de composición (SVG):** ejes de tiempo o compases según la métrica, bandas de región, fila de armonía
  opcional, un carril por elemento (título y subtítulo, con «posible …» y la certeza) y una energía rotulada como
  estimación. Capas opcionales: estructura, ideas, energía, densidad, registro, acontecimientos y armonía.
- **Inspector musical:** responde a la selección (pieza, región, elemento, idea o comparación). Las acciones de
  escucha (`PlaybackActions`) indican qué fuente suena: elemento, stem o mezcla.
- **Migas de nivel:** pieza → región → elemento → notas o evidencia.
- **Laboratorio:** el rail agrupa las herramientas por pregunta, con texto, y `LabContext` muestra el contexto y la
  vuelta al mapa.
- **Barra de vista:** salta de línea en lugar de desbordar. Los avisos largos se cortan con puntos suspensivos y llevan
  `title`.

## Estados

- **Vacío:** la biblioteca muestra una ilustración de la forma A B A′, con importar y grabar.
- **Sin resultados:** la búsqueda vacía ofrece «Quitar filtros».
- **Cargando:** texto «Cargando…» y el progreso por etapa, con porcentaje y segundos.
- **Error:** aviso con el mensaje del servidor y la acción de reintentar.
- **Degradado:** banda «Parcial» con las etapas afectadas, su motivo y la opción de reintentar cada una.

## Movimiento y accesibilidad

- Transiciones de 100–120 ms solo en color y fondo. Con `prefers-reduced-motion` se anulan.
- Foco visible con contorno de 2 px en todos los controles.
- Atajos que no actúan mientras se escribe.
- Pestañas con roles ARIA. Las bandas de secciones y acordes son listas de botones con nombre accesible.
- Mapa: carriles enfocables (Intro selecciona y las flechas recorren apariciones, sin mover el cursor de
  reproducción); regiones con `aria-pressed`; `<title>` en bloques y acontecimientos. Los atajos globales respetan las
  teclas que ya gestionó un control enfocado.
- Capturas de referencia en [docs/screenshots](screenshots): 1440, 1280 y 390 px, tema claro y oscuro.
