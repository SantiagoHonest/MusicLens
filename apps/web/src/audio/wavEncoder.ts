/** Builds a 16-bit PCM stereo WAV file from blocks of interleaved-free Int16 channel data. */

export type StereoBlock = [Int16Array, Int16Array]

const HEADER_BYTES = 44
const CHANNELS = 2

export function encodeWav(blocks: StereoBlock[], sampleRate: number): Blob {
  const frames = blocks.reduce((sum, block) => sum + block[0].length, 0)
  const dataBytes = frames * CHANNELS * 2
  const view = new DataView(new ArrayBuffer(HEADER_BYTES + dataBytes))
  const writeText = (offset: number, text: string) => [...text].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)))

  writeText(0, 'RIFF')
  view.setUint32(4, 36 + dataBytes, true)
  writeText(8, 'WAVE')
  writeText(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, CHANNELS, true)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * CHANNELS * 2, true)
  view.setUint16(32, CHANNELS * 2, true)
  view.setUint16(34, 16, true)
  writeText(36, 'data')
  view.setUint32(40, dataBytes, true)

  let offset = HEADER_BYTES
  for (const [left, right] of blocks) {
    for (let frame = 0; frame < left.length; frame++) {
      view.setInt16(offset, left[frame] ?? 0, true)
      view.setInt16(offset + 2, right[frame] ?? 0, true)
      offset += 4
    }
  }
  return new Blob([view.buffer], { type: 'audio/wav' })
}

/** Converts a float sample in [-1, 1] to a clipped 16-bit integer. */
export function toInt16(sample: number): number {
  const clipped = Math.max(-1, Math.min(1, sample))
  return clipped < 0 ? Math.round(clipped * 0x8000) : Math.round(clipped * 0x7fff)
}
