# Sistema de diseño

Dirección: **mesa de estudio editorial**. La interfaz se parece más a un cuaderno de análisis que a un panel SaaS:
superficies planas, poco color y la música en primer plano. Elemento de identidad: la **tira de forma** (bloques
A · B · A′ proporcionales), que aparece en la biblioteca, en el mapa de la canción y en el inspector.

Fuente única: [apps/web/src/styles/tokens.scss](../apps/web/src/styles/tokens.scss). Ningún componente define colores
propios.

## Color

| Token | Claro | Oscuro | Uso |
|---|---|---|---|
| `--bg` | #F6F5F1 | #171B1A | Fondo |
| `--surface` | #FFFFFF | #202624 | Timeline, diálogos, filas activas |
| `--panel` | #EFEEE9 | #1B201E | Barra lateral, transporte, cabeceras de banda |
| `--text` | #202522 | #F1F3EE | Texto |
| `--text-2` | #5B635D | #B4BDB7 | Metadatos |
| `--border` | #DADDD6 | #39433E | Divisiones |
| `--accent` | #28665B | #81C7B4 | Acción principal, selección de pestaña, citas |
| `--focus` | #176FCA | #6DB1F5 | Anillo de foco y selección de rango |

Funciones musicales: base #8064A2, colchón #518F91, pulso #B17B36, melodía #426EAE, destellos #B36C91,
tensión #B55C4C, teclas #64835A, ritmo #707A86. En tema oscuro se usan versiones más claras.

- Se usan en el borde de la cabecera de pista, en los clips y en los chips.
- Nunca son el único indicador: el chip siempre lleva el nombre de la función.

### Contraste medido (WCAG 2.1)

| Par | Claro | Oscuro |
|---|---|---|
| Texto sobre fondo | 14,3 : 1 | 15,6 : 1 |
| Secundario sobre panel | 5,3 : 1 | 8,6 : 1 |
| Acento sobre fondo | 6,1 : 1 | 8,9 : 1 |
| Blanco sobre acento (botón principal) | 6,7 : 1 | — |
| Foco sobre fondo | 4,6 : 1 | 7,7 : 1 |

Ajuste respecto a la especificación: el secundario pasó de #626963 a #5B635D. El original daba 4,86 : 1 sobre el
panel, demasiado justo para texto de 11–12 px; el nuevo da 5,3 : 1.

Los colores de función pulso (3,1 : 1) y ritmo (3,8 : 1) no alcanzan 4,5 : 1. Por eso nunca se usan para texto:
solo para marcas gráficas, donde el mínimo es 3 : 1.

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
- Capturas de referencia en [docs/screenshots](screenshots): 1440, 1280 y 390 px, tema claro y oscuro.
