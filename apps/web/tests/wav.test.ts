import { describe, expect, it } from 'vitest'
import { parseWavHeader } from '@/audio/wav'
import { encodeWav, toInt16, type StereoBlock } from '@/audio/wavEncoder'

function header(chunks: [string, number][], format = 16): ArrayBuffer {
  const buffer = new ArrayBuffer(512)
  const view = new DataView(buffer)
  const write = (offset: number, text: string) => [...text].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)))
  write(0, 'RIFF')
  write(8, 'WAVE')
  let offset = 12
  for (const [id, size] of chunks) {
    write(offset, id)
    view.setUint32(offset + 4, size, true)
    if (id === 'fmt ') {
      view.setUint16(offset + 10, 2, true)
      view.setUint32(offset + 12, 44100, true)
      view.setUint16(offset + 22, format, true)
    }
    offset += 8 + (id === 'data' ? 0 : size)
  }
  return buffer
}

describe('parseWavHeader', () => {
  it('reads format and skips unknown chunks', () => {
    const info = parseWavHeader(header([['fmt ', 16], ['LIST', 26], ['data', 44100 * 4]]))
    expect(info).toEqual({ sampleRate: 44100, channels: 2, dataOffset: 12 + 24 + 34 + 8, frames: 44100 })
  })

  it('rejects anything that is not PCM16 WAV', () => {
    expect(() => parseWavHeader(new ArrayBuffer(64))).toThrow('Not a WAV file')
    expect(() => parseWavHeader(header([['fmt ', 16], ['data', 8]], 24))).toThrow('PCM16')
  })
})

describe('encodeWav', () => {
  it('writes a stereo PCM16 file that parseWavHeader can read back', async () => {
    const block: StereoBlock = [Int16Array.from([0, 1000, -1000]), Int16Array.from([5, 6, 7])]
    const blob = encodeWav([block, block], 48000)
    const info = parseWavHeader(await blob.arrayBuffer())
    expect(info).toMatchObject({ sampleRate: 48000, channels: 2, dataOffset: 44, frames: 6 })
    expect(blob.size).toBe(44 + 6 * 4)
  })

  it('clips floats to the 16-bit range', () => {
    expect([toInt16(2), toInt16(-2), toInt16(0)]).toEqual([32767, -32768, 0])
  })
})
