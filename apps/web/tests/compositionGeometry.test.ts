import { describe, expect, it } from 'vitest'
import { clipSpan, makeScale, registerSegments, ticks, zoomView } from '@/composition/geometry'
import { navigationQuery, parseNavigation } from '@/composables/useExplorationUrl'

describe('composition geometry', () => {
  it('maps time to pixels and back', () => {
    const scale = makeScale({ start: 10, end: 20 }, 100, 500)
    expect(scale.x(15)).toBe(350)
    expect(scale.time(350)).toBe(15)
  })

  it('breaks the register line where no notes were detected', () => {
    const windows: [number, number][] = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6]]
    const segments = registerSegments(windows, [60, 62, null, 64, 65, null], 48, 72)
    expect(segments).toHaveLength(2)
    expect(segments[0]!.map((p) => p.time)).toEqual([0.5, 1.5])
  })

  it('uses minutes without a stable metre and bars with one', () => {
    expect(ticks({ start: 0, end: 120 }, 800, []).every((t) => t.label?.includes(':'))).toBe(true)
    const downbeats = Array.from({ length: 30 }, (_, i) => i * 2)
    expect(ticks({ start: 0, end: 60 }, 800, downbeats)[0]!.label).toBe('1')
  })

  it('zooms inside the piece and clips spans to the view', () => {
    const view = zoomView({ start: 0, end: 100 }, 4, 40, 100)
    expect(view.end - view.start).toBe(25)
    expect((40 - view.start) / 25).toBeCloseTo(0.4) // the anchor keeps its place on screen
    expect(zoomView({ start: 50, end: 100 }, 4, 100, 100).end).toBe(100)
    expect(zoomView({ start: 0, end: 10 }, 10, 5, 100).end - zoomView({ start: 0, end: 10 }, 10, 5, 100).start).toBe(4)
    expect(clipSpan({ start: 0, end: 10 }, { start: 20, end: 30 })).toBeNull()
  })
})

describe('exploration url', () => {
  it('round-trips the navigation state and ignores unknown values', () => {
    const state = parseNavigation({ v: 'voices', lvl: '4', el: 'el-2', ap: '0', cmp: 'region-1,region-2' })
    expect(state).toMatchObject({ intent: 'voices', depth: 4, elementId: 'el-2', appearance: 0, compare: ['region-1', 'region-2'] })
    expect(parseNavigation({ v: 'hack', lvl: '9' })).toMatchObject({ intent: 'composition', depth: 1 })
    expect(navigationQuery({ intent: 'composition', depth: 1, elementId: null, regionId: 'region-3', ideaId: null, appearance: null, compare: null }))
      .toEqual({ rg: 'region-3' })
  })
})
