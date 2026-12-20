import { describe, expect, it } from 'vitest'
import { isBlackKey, pitchName, prettyChord } from '@/utils/music'

describe('music helpers', () => {
  it('names pitches with C4 = 60', () => {
    expect(pitchName(60)).toBe('C4')
    expect(pitchName(70)).toBe('Bb4')
    expect(isBlackKey(61)).toBe(true)
  })

  it('shows musical accidentals and no-chord', () => {
    expect(prettyChord('Bbmaj7/F#')).toBe('B♭maj7/F♯')
    expect(prettyChord('N')).toBe('—')
  })
})
