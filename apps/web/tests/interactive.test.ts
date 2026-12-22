import { describe, expect, it } from 'vitest'
import { bassLab, renderExample } from '../src/studio/interactive'

describe('Studio local demonstrations', () => {
  it('changes only the bass, repeats and isolates the second voice', () => {
    const source = bassLab.example!
    const a = renderExample(source,{})
    const b = renderExample(source,{bass:45})
    expect(b[0]?.pitch).toBe(45)
    expect(a[0]?.pitch).toBe(36)
    expect(a.slice(1)).toEqual(b.slice(1))
    expect(renderExample({...source,repeats:2},{voice:1})).toHaveLength(8)
  })
  it('respects rests, inversion, articulation, tempo and range', () => {
    const chord = { notes:[{beat:2,duration:1,pitches:[60,64,67],articulation:'staccato'}] }
    const a = renderExample(chord,{tempo:120,inversion:1})
    expect(a.map(n=>n.pitch)).toEqual([64,67,72])
    expect(a[0]).toMatchObject({start:1,end:1.25})
    expect(renderExample(chord,{transpose:80})).toEqual([])
  })
})
