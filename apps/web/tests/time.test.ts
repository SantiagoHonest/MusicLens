import { describe, expect, it } from 'vitest'
import { barPosition, formatTime, lastIndexAt, parseAnswer, parseCitations, snapToBeat } from '@/utils/time'

const beats = [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5].map((time, index) => ({ id: `b${index}`, time, index, downbeat: index % 4 === 0, confidence: null }))

describe('formatTime', () => {
  it('pads seconds and carries rounding into minutes', () => {
    expect(formatTime(5)).toBe('0:05')
    expect(formatTime(65.25, 1)).toBe('1:05.3')
    expect(formatTime(59.96, 1)).toBe('1:00.0')
    expect(formatTime(-3)).toBe('0:00')
  })
})

describe('lastIndexAt', () => {
  it('finds the last time not after the target', () => {
    expect(lastIndexAt([1, 2, 3], 0.5)).toBe(-1)
    expect(lastIndexAt([1, 2, 3], 2)).toBe(1)
    expect(lastIndexAt([1, 2, 3], 9)).toBe(2)
  })
})

describe('beats', () => {
  it('reports bar and beat from downbeats', () => {
    expect(barPosition(beats, 0.1)).toEqual({ bar: 1, beat: 1 })
    expect(barPosition(beats, 2.6)).toEqual({ bar: 2, beat: 2 })
  })

  it('snaps only within the tolerance', () => {
    expect(snapToBeat(beats, 1.04, 0.05)).toBe(1)
    expect(snapToBeat(beats, 1.2, 0.05)).toBe(1.2)
  })
})

describe('parseCitations', () => {
  it('turns [m:ss] and [m:ss–m:ss] into ranges and keeps the text', () => {
    const parts = parseCitations('El bajo entra en [0:17] y sale en [1:02–1:10].')
    expect(parts.map((part) => part.text)).toEqual(['El bajo entra en ', '0:17', ' y sale en ', '1:02–1:10', '.'])
    expect(parts[1]!.range).toEqual({ start: 17, end: 21 })
    expect(parts[3]!.range).toEqual({ start: 62, end: 70 })
  })

  it('leaves text without citations untouched', () => {
    expect(parseCitations('Sin tiempos [nota]')).toEqual([{ text: 'Sin tiempos [nota]' }])
  })
})

describe('parseAnswer', () => {
  it('keeps bold as a flag, drops single asterisks and still finds citations', () => {
    const parts = parseAnswer('**Medición:** la *batería* entra en [0:17].')
    expect(parts[0]).toEqual({ text: 'Medición:', bold: true })
    expect(parts.map((part) => part.text).join('')).toBe('Medición: la batería entra en 0:17.')
    expect(parts.find((part) => part.range)?.range).toEqual({ start: 17, end: 21 })
  })
})
