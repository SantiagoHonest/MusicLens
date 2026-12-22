import { describe, expect, it } from 'vitest'
import { fitScale, fitSquare, textScale } from '@/utils/fit'

describe('fit helpers', () => {
  it('never shrinks a drawing and caps how much it grows', () => {
    expect(fitScale(200, 150)).toBe(1)
    expect(fitScale(200, 300)).toBe(1.5)
    expect(fitScale(200, 900)).toBe(2)
    expect(fitScale(200, 900, 3)).toBe(3)
    expect(fitScale(0, 900)).toBe(1)
  })

  it('keeps authored text size in small panes and caps it in huge ones', () => {
    expect(textScale({ width: 0, height: 0 })).toBe(1)
    expect(textScale({ width: 400, height: 300 })).toBe(1)
    expect(textScale({ width: 960, height: 552 })).toBeCloseTo(1.2)
    expect(textScale({ width: 3000, height: 2000 })).toBe(1.4)
  })

  it('fits a square between a minimum and a maximum', () => {
    expect(fitSquare(240, 200, 200)).toBe(240)
    expect(fitSquare(240, 900, 400)).toBe(400)
    expect(fitSquare(240, 2000, 2000)).toBe(520)
  })
})
