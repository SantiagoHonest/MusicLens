/**
 * Musical context of a right click: what the element under the pointer represents (a help topic, a track, a region,
 * an insight). Elements declare it with data attributes, the nearest value wins:
 *   data-help="chart.x-ray"  data-ctx-track="bass"  data-ctx-start="12.5" data-ctx-end="20"
 *   data-ctx-insight="ins-…"  data-ctx-label="Sección B"
 */

export interface MusicalContext {
  help?: string
  trackKey?: string
  start?: number
  end?: number
  insightId?: string
  label?: string
}

const NATIVE_TARGETS = 'input, textarea, select, [contenteditable=""], [contenteditable="true"], a[href], [data-native-menu]'

/** Whether a right click on this target belongs to the browser: fields, links, selected text, or Shift held. */
export function keepNativeMenu(event: MouseEvent): boolean {
  if (event.shiftKey) return true
  const target = event.target instanceof Element ? event.target : null
  if (!target || target.closest(NATIVE_TARGETS)) return true
  return selectionCovers(target)
}

function selectionCovers(target: Element): boolean {
  const selection = window.getSelection()
  if (!selection || selection.isCollapsed || !selection.toString().trim()) return false
  // The target is the element around the selected words, so check overlap rather than containment.
  for (let index = 0; index < selection.rangeCount; index++) if (selection.getRangeAt(index).intersectsNode(target)) return true
  return false
}

/** Collect the context declared on the target and its ancestors. */
export function readContext(target: Element | null): MusicalContext {
  const context: MusicalContext = {}
  for (let element = target; element; element = element.parentElement) {
    if (!(element instanceof HTMLElement || element instanceof SVGElement)) continue
    const data = element.dataset
    context.help ??= data.help
    context.trackKey ??= data.ctxTrack
    context.insightId ??= data.ctxInsight
    context.label ??= data.ctxLabel
    if (context.start === undefined && data.ctxStart !== undefined) {
      context.start = Number(data.ctxStart)
      context.end = Number(data.ctxEnd ?? data.ctxStart)
    }
  }
  return context
}

export function isEmpty(context: MusicalContext): boolean {
  return Object.values(context).every((value) => value === undefined)
}

export function regionOf(context: MusicalContext): { start: number; end: number } | null {
  if (context.start === undefined || context.end === undefined || !(context.end > context.start)) return null
  return { start: context.start, end: context.end }
}
