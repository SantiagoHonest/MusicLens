/** Pure geometry for the composition map: scales, ticks and summaries. Kept apart so it can be unit-tested. */
import type { Span } from './types'

export interface Scale {
  x: (time: number) => number
  time: (x: number) => number
  start: number
  end: number
}

export function makeScale(view: Span, left: number, width: number): Scale {
  const length = Math.max(view.end - view.start, 1e-6)
  return {
    start: view.start,
    end: view.end,
    x: (time) => left + ((time - view.start) / length) * width,
    time: (x) => view.start + ((x - left) / width) * length,
  }
}

export interface Tick { time: number; label: string | null; major: boolean }

/** Bars when the metre is stable (every Nth bar labelled), otherwise minutes and seconds. */
export function ticks(view: Span, pixelWidth: number, downbeats: number[]): Tick[] {
  const length = view.end - view.start
  if (downbeats.length > 1) {
    const inside = downbeats.map((time, index) => ({ time, bar: index + 1 })).filter((d) => d.time >= view.start && d.time <= view.end)
    const every = [1, 2, 4, 8, 16, 32, 64].find((n) => (inside.length / n) * 56 <= pixelWidth) ?? 64
    return inside.filter((d) => (d.bar - 1) % every === 0).map((d) => ({ time: d.time, label: String(d.bar), major: (d.bar - 1) % (every * 4) === 0 }))
  }
  const step = [1, 2, 5, 10, 15, 30, 60, 120, 300].find((s) => (length / s) * 64 <= pixelWidth) ?? 600
  const result: Tick[] = []
  for (let time = Math.ceil(view.start / step) * step; time <= view.end + 1e-6; time += step) {
    result.push({ time, label: formatClock(time), major: time % (step * 2) === 0 })
  }
  return result
}

export function formatClock(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds))
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

export function clipSpan(span: Span, view: Span): Span | null {
  const start = Math.max(span.start, view.start)
  const end = Math.min(span.end, view.end)
  return end > start ? { start, end } : null
}

/** Density as opacity steps inside an appearance: windows inside the span, normalised by the element's maximum. */
export function densitySteps(span: Span, windows: [number, number][], density: number[], max: number): { start: number; end: number; level: number }[] {
  if (!max) return []
  return windows
    .map(([start, end], index) => ({ start: Math.max(start, span.start), end: Math.min(end, span.end), level: (density[index] ?? 0) / max }))
    .filter((step) => step.end > step.start)
}

/**
 * Median pitch line of an element, as segments of points in [0, 1] of the lane height (high pitch at the top).
 * A window without notes breaks the line: no continuity is drawn where nothing was detected.
 */
export function registerSegments(windows: [number, number][], medians: (number | null)[], low: number, high: number): { time: number; y: number }[][] {
  const span = Math.max(high - low, 1)
  const segments: { time: number; y: number }[][] = [[]]
  windows.forEach(([start, end], index) => {
    const value = medians[index]
    if (value == null) {
      if (segments.at(-1)!.length) segments.push([])
      return
    }
    segments.at(-1)!.push({ time: (start + end) / 2, y: 1 - (value - low) / span })
  })
  return segments.filter((segment) => segment.length > 1)
}

/** Zoom around an anchor time, kept inside the piece and never narrower than `minimum` seconds. */
export function zoomView(view: Span, factor: number, anchor: number, duration: number, minimum = 4): Span {
  const length = Math.min(duration, Math.max(minimum, (view.end - view.start) / factor))
  const ratio = (anchor - view.start) / Math.max(view.end - view.start, 1e-6)
  let start = anchor - ratio * length
  start = Math.min(Math.max(0, start), Math.max(0, duration - length))
  return { start, end: start + length }
}
