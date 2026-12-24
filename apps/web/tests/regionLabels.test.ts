import { describe, expect, it } from 'vitest'
import { regionLetter } from '@/composition/labels'

describe('regionLetter', () => {
  it('keeps the structure label of a varied return so every view agrees', () => {
    expect(regionLetter({ letter: 'A', variant: 1, sectionLabels: ["A'"] })).toBe("A'")
  })

  it('numbers exact repetitions by occurrence', () => {
    expect(regionLetter({ letter: 'A', variant: 0, sectionLabels: ['A'] })).toBe('A')
    expect(regionLetter({ letter: 'A', variant: 1, sectionLabels: ['A'] })).toBe('A·2')
  })

  it('is empty without a letter', () => {
    expect(regionLetter({ letter: null, variant: 0, sectionLabels: [] })).toBe('')
  })
})
