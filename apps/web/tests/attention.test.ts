import { describe, expect, it } from 'vitest'
import { cueEntry, direct, neighbour, type AttentionState, type ListeningCue } from '@/studio/attention'

function cue(id: string, start: number, extra: Partial<ListeningCue> = {}): ListeningCue {
  return {
    id, insightId: null, techniqueId: null, kind: 'entry', dimension: 'layers', title: id, question: '?',
    anticipateText: 'Atento', perceiveText: 'Entra', short: 'Entra el bajo.', long: '',
    phenomenon: { start, end: start + 8 }, anticipate: { start: start - 3, end: start },
    perceive: { start, end: start + 4 }, understand: { start: start + 4, end: start + 10 },
    context: { start: start - 6, end: start + 14 }, loop: { start: start - 2, end: start + 10 },
    tracks: [], evidenceIds: [], provenance: 'symbolic-inferred', confidence: 'alta', priority: 0.5,
    readingSeconds: 2, listeningSeconds: 4, reveal: 'immediate', repeat: 'once', enabled: true,
    visualization: null, listen: [], experiment: null, transfer: '', ...extra,
  }
}

const base: AttentionState = {
  mode: 'flow', style: 'inmersiva', rate: 1, anticipation: true,
  seen: new Set(), hidden: new Set(), revealed: new Set(), pinned: null,
}

describe('attention director', () => {
  const cues = [cue('a', 10), cue('b', 40)]

  it('follows the phases of a cue from the playback position', () => {
    expect(direct(cues, 5, base).cue).toBeNull()
    expect(direct(cues, 8, base)).toMatchObject({ phase: 'anticipate', cue: { id: 'a' } })
    expect(direct(cues, 11, base).phase).toBe('perceive')
    expect(direct(cues, 15, base)).toMatchObject({ phase: 'understand', explain: true })
    expect(direct(cues, 25, base).cue).toBeNull()
  })

  it('does not replay missed cues after a jump: only the window under the playhead counts', () => {
    expect(direct(cues, 41, base).cue?.id).toBe('b')
  })

  it('is suspended in focus mode and keeps a pinned cue visible in flow', () => {
    expect(direct(cues, 11, { ...base, mode: 'focus' })).toMatchObject({ cue: null, suspended: true })
    expect(direct(cues, 30, { ...base, pinned: 'a' }).cue?.id).toBe('a')
  })

  it('is quiet on later passes of a loop and silent for hidden cues', () => {
    expect(direct(cues, 11, { ...base, seen: new Set(['a']) }).quiet).toBe(true)
    expect(direct(cues, 11, { ...base, hidden: new Set(['a']) }).cue).toBeNull()
  })

  it('hides explanations in training until the person reveals them', () => {
    const training = { ...base, style: 'entrenamiento' as const }
    expect(direct(cues, 15, training)).toMatchObject({ phase: 'understand', explain: false })
    expect(direct(cues, 15, { ...training, revealed: new Set(['a']) }).explain).toBe(true)
  })

  it('drops anticipation at high speed and skips explanations too short to read', () => {
    const fast = { ...base, rate: 2 }
    expect(direct(cues, 8, fast).cue).toBeNull()
    const tight = [cue('t', 10, { understand: { start: 14, end: 16 }, readingSeconds: 3 })]
    expect(direct(tight, 15, fast).phase).toBeNull()
    expect(direct(tight, 15, base).phase).toBe('understand')
  })

  it('shows one main cue: the most recently started phase wins', () => {
    const overlapping = [cue('first', 10), cue('second', 14)]
    expect(direct(overlapping, 15, base).cue?.id).toBe('second')
  })

  it('navigates between cues without touching the playhead', () => {
    expect(neighbour(cues, 0, 1)?.id).toBe('a')
    expect(neighbour(cues, 10, 1)?.id).toBe('b')
    expect(neighbour(cues, 40, -1)?.id).toBe('a')
    expect(cueEntry(cues[0]!)).toBe(7)
  })
})
