import { describe, expect, it } from 'vitest'
import type { Beat, Note, Track } from '@/api/types'
import { planExperiment } from '@/studio/experiments/plan'
import { changeSubdivision, chordGroups, modifyRhythm, removeNotes, revoice, simplifyPattern, transpose } from '@/studio/experiments/transforms'

const note = (id: string, start: number, pitch: number, length = 0.25, velocity = 80): Note =>
  ({ id, start, end: start + length, pitch, velocity, confidence: null, source: 'test', corrected: false }) as Note

// 120 BPM, 4/4: a beat every 0.5 s, downbeat every 2 s.
const beats: Beat[] = Array.from({ length: 16 }, (_, i) => ({ time: i * 0.5, downbeat: i % 4 === 0 }) as Beat)

describe('experiment transforms', () => {
  it('transposes without touching the original notes', () => {
    const original = [note('a', 0, 60)]
    const variant = transpose(original, 12)
    expect(variant[0]!.pitch).toBe(72)
    expect(original[0]!.pitch).toBe(60)
  })

  it('removes the requested share by criterion', () => {
    const notes = [note('a', 0, 60, 0.1), note('b', 1, 62, 1), note('c', 2, 64, 0.5), note('d', 3, 65, 2)]
    expect(removeNotes(notes, 0.5, 'shortest').map((n) => n.id)).toEqual(['b', 'd'])
    expect(removeNotes(notes, 0.5, 'every_other')).toHaveLength(2)
  })

  it('keeps only downbeats or beats when simplifying', () => {
    const notes = [note('a', 0, 60), note('b', 0.5, 60), note('c', 0.75, 60), note('d', 2, 60)]
    expect(simplifyPattern(notes, beats, 'downbeats').map((n) => n.id)).toEqual(['a', 'd'])
    expect(simplifyPattern(notes, beats, 'beats').map((n) => n.id)).toEqual(['a', 'b', 'd'])
  })

  it('re-grids to triplets and merges collisions', () => {
    const notes = [note('a', 0.17, 60), note('b', 0.18, 60), note('c', 0.33, 62)]
    const regridded = changeSubdivision(notes, beats, 3)
    expect(regridded.map((n) => Number(n.start.toFixed(3)))).toEqual([0.167, 0.333])
  })

  it('swings only the off-beat eighths', () => {
    const swung = modifyRhythm([note('on', 0, 60), note('off', 0.25, 60)], beats, 0.5, 0)
    expect(swung[0]!.start).toBe(0)
    expect(swung[1]!.start).toBeCloseTo(0.375)
  })

  it('groups chords and re-voices them', () => {
    const chord = [note('c', 0, 60), note('e', 0, 64), note('g', 0, 67), note('b', 0, 71)]
    expect(chordGroups(chord)).toHaveLength(1)
    expect(revoice(chord, 'open').map((n) => n.pitch)).toEqual([60, 76, 67, 83])
    expect(revoice(chord, 'drop2').map((n) => n.pitch)).toEqual([60, 64, 55, 71])
    expect(revoice(chord, 'shell')).toHaveLength(3)
  })
})

describe('experiment plans', () => {
  const tracks = [
    { key: 'original', label: 'Mezcla', isDrum: false },
    { key: 'bass', label: 'Bajo', isDrum: false },
    { key: 'keys', label: 'Teclas', isDrum: false },
  ] as Track[]
  const notes = new Map([['bass', [note('b1', 0, 36), note('b2', 10, 38)]], ['keys', [note('k1', 0, 60)]]])
  const context = { tracks, notes, beats, region: { start: 0, end: 5 }, prominence: ['keys', 'bass'] }

  it('changes only the chosen track and only inside the region', () => {
    const plan = planExperiment('shift_register', { trackKeys: ['bass'], semitones: 12 }, context)
    const bass = plan.overrides.get('bass')!
    expect(bass.find((n) => n.id === 'b1')!.pitch).toBe(48)
    expect(bass.find((n) => n.id === 'b2')!.pitch).toBe(38)
    expect(plan.changed).toEqual(['bass'])
    expect(plan.kept).toEqual(['keys'])
    expect(notes.get('bass')![0]!.pitch).toBe(36)
  })

  it('keeps the most present layers when reducing density', () => {
    const plan = planExperiment('reduce_density', { keepLayers: 1 }, context)
    expect(plan.solo).toEqual(['keys'])
    expect(plan.changed).toEqual(['bass'])
  })

  it('builds a filter and progressive steps', () => {
    expect(planExperiment('brightness_filter', { type: 'highpass', frequency: 500 }, context).filter).toEqual({ type: 'highpass', frequency: 500, q: 0.8 })
    const steps = planExperiment('add_layers', { order: ['bass', 'keys'], stepSeconds: 4 }, context).steps
    expect(steps.map((s) => s.solo)).toEqual([['bass'], ['bass', 'keys']])
  })

  it('warns instead of inventing notes for a track without MIDI', () => {
    const plan = planExperiment('remove_notes', { trackKeys: ['original'] }, context)
    expect(plan.overrides.size).toBe(0)
    expect(plan.warnings[0]).toContain('Mezcla')
  })
})
