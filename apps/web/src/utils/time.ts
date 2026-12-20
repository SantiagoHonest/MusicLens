import type { Beat, Range } from '@/api/types'

export function formatTime(seconds: number, decimals = 0): string {
  const safe = Math.max(0, seconds)
  const minutes = Math.floor(safe / 60)
  const rest = (safe - minutes * 60).toFixed(decimals)
  // Rounding can produce 60 seconds: carry it over.
  if (Number(rest) >= 60) return `${minutes + 1}:${(0).toFixed(decimals).padStart(decimals ? 3 + decimals : 2, '0')}`
  return `${minutes}:${rest.padStart(decimals ? 3 + decimals : 2, '0')}`
}

export function formatRange(range: Range): string {
  return `${formatTime(range.start)}–${formatTime(range.end)}`
}

export function formatDate(iso: string | null): string {
  if (!iso) return '—'
  const date = new Date(iso)
  const days = Math.floor((Date.now() - date.getTime()) / 86_400_000)
  if (days < 1) return `hoy, ${date.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' })}`
  if (days < 2) return 'ayer'
  return date.toLocaleDateString('es', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function clamp(value: number, low: number, high: number): number {
  return Math.min(high, Math.max(low, value))
}

/** Index of the last item whose time is not after `time`, or -1. Items must be sorted. */
export function lastIndexAt(times: number[], time: number): number {
  let low = 0
  let high = times.length
  while (low < high) {
    const middle = (low + high) >> 1
    if (times[middle]! <= time) low = middle + 1
    else high = middle
  }
  return low - 1
}

export interface BarPosition { bar: number; beat: number }

export function barPosition(beats: Beat[], time: number): BarPosition | null {
  const index = lastIndexAt(beats.map((beat) => beat.time), time + 0.02)
  if (index < 0) return null
  let bar = 0
  let beatInBar = 0
  for (let i = 0; i <= index; i++) {
    if (beats[i]!.downbeat) {
      bar++
      beatInBar = 1
    } else if (bar) beatInBar++
  }
  return bar ? { bar, beat: beatInBar } : null
}

export function snapToBeat(beats: Beat[], time: number, tolerance: number): number {
  const times = beats.map((beat) => beat.time)
  const index = lastIndexAt(times, time)
  const nearest = [times[index], times[index + 1]]
    .filter((value): value is number => value !== undefined)
    .sort((a, b) => Math.abs(a - time) - Math.abs(b - time))[0]
  return nearest !== undefined && Math.abs(nearest - time) <= tolerance ? nearest : time
}

export type CitationPart = { text: string; range?: Range; bold?: boolean }

/** Split a mentor answer into text and clickable [m:ss] or [m:ss-m:ss] citations. */
export function parseCitations(text: string): CitationPart[] {
  const pattern = /\[(\d{1,3}):(\d{2})(?:[.,]\d+)?(?:\s*[-–—]\s*(\d{1,3}):(\d{2})(?:[.,]\d+)?)?\]/g
  const parts: CitationPart[] = []
  let last = 0
  for (const match of text.matchAll(pattern)) {
    if (match.index > last) parts.push({ text: text.slice(last, match.index) })
    const start = Number(match[1]) * 60 + Number(match[2])
    const end = match[3] ? Number(match[3]) * 60 + Number(match[4]) : start + 4
    parts.push({ text: match[0].slice(1, -1), range: { start, end: Math.max(end, start + 1) } })
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push({ text: text.slice(last) })
  return parts
}

/**
 * Mentor answers use light Markdown. Keep **bold** as a flag on each part and drop stray single asterisks,
 * so the text is rendered as plain nodes (never as HTML).
 */
export function parseAnswer(text: string): CitationPart[] {
  return text.split(/\*\*(.+?)\*\*/s).flatMap((segment, index) => {
    const bold = index % 2 === 1
    const clean = segment.replace(/(^|\s)\*(\S[^*]*?)\*(?=\s|[.,;:]|$)/g, '$1$2')
    return parseCitations(clean).map((part) => (bold ? { ...part, bold } : part))
  })
}
