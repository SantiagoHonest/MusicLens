/** Reads PCM16 WAV files in pieces with HTTP Range, so long songs never sit decoded in memory. */

export interface WavInfo { sampleRate: number; channels: number; dataOffset: number; frames: number }

const HEADER_BYTES = 256

export function parseWavHeader(buffer: ArrayBuffer): WavInfo {
  const view = new DataView(buffer)
  const tag = (offset: number) => String.fromCharCode(...new Uint8Array(buffer, offset, 4))
  if (tag(0) !== 'RIFF' || tag(8) !== 'WAVE') throw new Error('Not a WAV file')
  let offset = 12
  let channels = 0
  let sampleRate = 0
  while (offset + 8 <= buffer.byteLength) {
    const id = tag(offset)
    const size = view.getUint32(offset + 4, true)
    if (id === 'fmt ') {
      if (view.getUint16(offset + 22, true) !== 16) throw new Error('Only PCM16 is supported')
      channels = view.getUint16(offset + 10, true)
      sampleRate = view.getUint32(offset + 12, true)
    }
    if (id === 'data') {
      return { sampleRate, channels, dataOffset: offset + 8, frames: size / (2 * channels) }
    }
    offset += 8 + size + (size % 2)
  }
  throw new Error('WAV data chunk not found')
}

export class WavSource {
  private info: Promise<WavInfo> | null = null
  private chunks = new Map<number, Promise<AudioBuffer>>()

  constructor(private readonly url: string, private readonly maxChunks = 24) {}

  getInfo(): Promise<WavInfo> {
    this.info ??= this.fetchRange(0, HEADER_BYTES - 1)
      .then(parseWavHeader)
      .catch((error) => {
        this.info = null
        throw error
      })
    return this.info
  }

  /** One second of audio as an AudioBuffer. Recently used chunks are kept. */
  getChunk(context: BaseAudioContext, index: number): Promise<AudioBuffer> {
    const cached = this.chunks.get(index)
    if (cached) {
      this.chunks.delete(index)
      this.chunks.set(index, cached)
      return cached
    }
    const loading = this.loadChunk(context, index).catch((error) => {
      this.chunks.delete(index)
      throw error
    })
    this.chunks.set(index, loading)
    if (this.chunks.size > this.maxChunks) this.chunks.delete(this.chunks.keys().next().value!)
    return loading
  }

  private async loadChunk(context: BaseAudioContext, index: number): Promise<AudioBuffer> {
    const { sampleRate, channels, dataOffset, frames } = await this.getInfo()
    const first = index * sampleRate
    const count = Math.min(sampleRate, frames - first)
    const bytesPerFrame = 2 * channels
    const start = dataOffset + first * bytesPerFrame
    const samples = new Int16Array(await this.fetchRange(start, start + count * bytesPerFrame - 1))
    const buffer = context.createBuffer(channels, count, sampleRate)
    for (let channel = 0; channel < channels; channel++) {
      const output = buffer.getChannelData(channel)
      for (let frame = 0; frame < count; frame++) output[frame] = samples[frame * channels + channel]! / 32768
    }
    return buffer
  }

  private async fetchRange(start: number, end: number): Promise<ArrayBuffer> {
    const response = await fetch(this.url, { headers: { range: `bytes=${start}-${end}` } })
    if (response.status !== 206) throw new Error(`Audio request failed (${response.status})`)
    return response.arrayBuffer()
  }
}
