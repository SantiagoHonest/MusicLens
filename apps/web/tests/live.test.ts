import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { appendBounded, barBeat, layerIdOf, positionNow, recentNotes, type LiveLink, type LiveNote, type LiveTransport } from '@/studio/live'

vi.mock('@/api/client', () => ({
  API: '/api/v1',
  api: { get: vi.fn(), post: vi.fn(async () => ({})), put: vi.fn(), patch: vi.fn(), remove: vi.fn() },
}))

const { useConnectStore } = await import('@/stores/connect')

const transport = (state: string, positionSeconds: number): LiveTransport => ({
  bpm: 120, timeSignature: { numerator: 4, denominator: 4 }, ppq: 960, state, positionTicks: 0, positionSeconds,
})

const note = (id: string, audioTimeMs: number): LiveNote => ({ id, kind: 'note', pitch: 60, audioTimeMs })

describe('live helpers', () => {
  it('moves the playhead only while playing', () => {
    expect(positionNow(transport('playing', 2), 1000, 3500)).toBeCloseTo(4.5)
    expect(positionNow(transport('stopped', 2), 1000, 3500)).toBe(2)
  })

  it('counts bars and beats from 1', () => {
    expect(barBeat(0, 120, { numerator: 4, denominator: 4 })).toEqual({ bar: 1, beat: 1 })
    expect(barBeat(2.5, 120, { numerator: 4, denominator: 4 })).toEqual({ bar: 2, beat: 2 })
    expect(barBeat(1.5, 120, { numerator: 3, denominator: 4 })).toEqual({ bar: 2, beat: 1 })
  })

  it('keeps recent notes and bounds the feed', () => {
    const notes = [note('a', 0), note('b', 5000), note('c', 9000)]
    expect(recentNotes(notes, 4000).map((item) => item.id)).toEqual(['b', 'c'])
    expect(appendBounded([1, 2, 3], [4, 5], 3)).toEqual([3, 4, 5])
    expect(layerIdOf('sm:bass-1')).toBe('bass-1')
    expect(layerIdOf('original')).toBe('original')
  })
})

describe('connect store feed', () => {
  beforeEach(() => setActivePinia(createPinia()))

  const link = { sessionId: 's1', nativeId: 'n', projectId: 'p1', name: 'Demo', permissions: [], revision: 3 } as unknown as LiveLink

  it('tracks links, notes and command outcomes from the live feed', () => {
    const connect = useConnectStore()
    connect.handle({ type: 'links', links: [link] })
    expect(connect.linkFor('p1')?.sessionId).toBe('s1')
    connect.handle({ type: 'events', sessionId: 's1', notes: [note('a', 10)] })
    expect(connect.notes.s1).toHaveLength(1)
    connect.handle({ type: 'command', commandId: 'c1', command: 'transport.play', status: 'pending' })
    connect.handle({ type: 'command', commandId: 'c1', command: 'transport.play', status: 'executed', executed: true })
    expect(connect.commands).toHaveLength(1)
    expect(connect.commands[0]?.status).toBe('executed')
  })

  it('never reports a command as executed on its own', () => {
    const connect = useConnectStore()
    connect.handle({ type: 'command', commandId: 'c2', command: 'experiment.commit', status: 'rejected', reason: 'sin permiso' })
    expect(connect.commands[0]?.executed).toBeUndefined()
  })
})
