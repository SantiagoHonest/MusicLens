/**
 * Synchronised playback on a single AudioContext clock.
 *
 * Playback is a list of segments. A segment says "song time `from` sounds at context time `startsAt`";
 * a loop or a seek simply adds a new one. Every layer schedules its one-second chunks and notes against the
 * same segment, so layers cannot drift from each other.
 */
import type { Beat, Range, Role } from '@/api/types'
import { scheduleClick, scheduleDrum, scheduleNote, type SynthNote } from './synth'
import { WavSource } from './wav'

const CHUNK_SECONDS = 1
const LOOKAHEAD = 2.5
const TICK_MS = 120
const FADE = 0.006
const START_DELAY = 0.08

/** Slow speeds are pre-rendered by the server with the pitch preserved. */
export const RATES = [0.5, 0.6, 0.75, 0.9, 1] as const

export type LayerContent =
  | { type: 'audio'; url: (rate: number) => string }
  | { type: 'notes'; notes: SynthNote[]; role: Role | null; isDrum: boolean }

interface Layer {
  content: LayerContent
  source: WavSource | null
  gain: GainNode
  audible: boolean
}

interface Segment {
  from: number
  to: number
  startsAt: number
  output: Map<string, GainNode>
  /** Song time up to which each layer is already scheduled. */
  scheduled: Map<string, number>
  nodes: Set<AudioScheduledSourceNode>
}

export class AudioEngine {
  private readonly master: GainNode
  private readonly metronome: GainNode
  /** Listening filter (a scene may ask to hear only the lows, the highs or a band). Allpass = no filter. */
  private readonly filter: BiquadFilterNode
  private layers = new Map<string, Layer>()
  private segments: Segment[] = []
  private timer: ReturnType<typeof setInterval> | null = null
  private restingPosition = 0
  private generation = 0
  private loop: Range | null = null
  private beats: Beat[] = []
  private rate = 1
  duration = 0
  onEnded: () => void = () => undefined
  onError: (message: string) => void = () => undefined

  constructor(private readonly context: BaseAudioContext) {
    this.master = new GainNode(context)
    this.metronome = new GainNode(context, { gain: 0 })
    // Protects against clipping when several layers add up. It is transparent below -3 dB.
    const limiter = new DynamicsCompressorNode(context, { threshold: -3, knee: 0, ratio: 20, attack: 0.002, release: 0.12 })
    this.filter = new BiquadFilterNode(context, { type: 'allpass', frequency: 1000 })
    this.master.connect(this.filter).connect(limiter).connect(context.destination)
    this.metronome.connect(limiter)
  }

  setFilter(filter: { type: 'lowpass' | 'highpass' | 'bandpass'; frequency: number; q?: number } | null): void {
    this.filter.type = filter ? filter.type : 'allpass'
    this.filter.frequency.setTargetAtTime(filter?.frequency ?? 1000, this.context.currentTime, 0.02)
    this.filter.Q.setTargetAtTime(filter?.q ?? 0.707, this.context.currentTime, 0.02)
  }

  // --- Layers -------------------------------------------------------------------------

  setLayers(contents: Map<string, LayerContent>): void {
    for (const [key, layer] of this.layers) {
      if (!contents.has(key)) {
        layer.gain.disconnect()
        this.layers.delete(key)
      }
    }
    for (const [key, content] of contents) {
      const existing = this.layers.get(key)
      if (existing) existing.content = content
      else {
        const gain = new GainNode(this.context, { gain: 0 })
        gain.connect(this.master)
        this.layers.set(key, { content, gain, audible: false, source: null })
      }
      this.openSource(this.layers.get(key)!)
    }
  }

  private openSource(layer: Layer): void {
    layer.source = layer.content.type === 'audio' ? new WavSource(layer.content.url(this.rate)) : null
  }

  setLevel(key: string, level: number): void {
    const layer = this.layers.get(key)
    if (!layer) return
    layer.audible = level > 0
    layer.gain.gain.setTargetAtTime(level, this.context.currentTime, FADE)
    if (this.isPlaying) void this.schedule()
  }

  setMasterLevel(level: number): void {
    this.master.gain.setTargetAtTime(level, this.context.currentTime, 0.01)
  }

  setMetronome(enabled: boolean, beats: Beat[]): void {
    this.beats = beats
    this.metronome.gain.setTargetAtTime(enabled ? 1 : 0, this.context.currentTime, FADE)
  }

  // --- Transport ----------------------------------------------------------------------

  get isPlaying(): boolean {
    return this.timer !== null
  }

  /** Song position in seconds, always derived from the audio clock. */
  get position(): number {
    if (!this.isPlaying) return this.restingPosition
    const now = this.context.currentTime
    const current = this.segments.findLast((segment) => segment.startsAt <= now) ?? this.segments[0]
    if (!current) return this.restingPosition
    return Math.min(current.to, current.from + Math.max(0, now - current.startsAt) * this.rate)
  }

  async play(from = this.position): Promise<void> {
    this.clear()
    const generation = ++this.generation
    const start = from >= this.duration - 0.05 ? 0 : from
    this.restingPosition = start
    if (this.context instanceof AudioContext) await this.context.resume()
    await this.preload(start)
    // Another play, pause or seek happened while loading.
    if (generation !== this.generation) return
    this.addSegment(start, this.context.currentTime + START_DELAY)
    this.timer = setInterval(() => void this.schedule(), TICK_MS)
    await this.schedule()
  }

  pause(): void {
    const position = this.position
    this.generation++
    this.clear()
    this.restingPosition = position
  }

  async seek(position: number): Promise<void> {
    const target = Math.min(Math.max(0, position), this.duration)
    if (this.isPlaying) await this.play(target)
    else this.restingPosition = target
  }

  async setLoop(loop: Range | null): Promise<void> {
    this.loop = loop
    if (this.isPlaying) await this.play(this.position)
  }

  async setRate(rate: number): Promise<void> {
    const { position, isPlaying } = this
    this.generation++
    this.clear()
    this.rate = rate
    this.restingPosition = position
    for (const layer of this.layers.values()) this.openSource(layer)
    if (isPlaying) await this.play(position)
  }

  async dispose(): Promise<void> {
    this.generation++
    this.clear()
    if (this.context instanceof AudioContext) await this.context.close()
  }

  private clear(): void {
    if (this.timer) clearInterval(this.timer)
    this.timer = null
    const now = this.context.currentTime
    for (const segment of this.segments) {
      for (const output of segment.output.values()) {
        output.gain.cancelScheduledValues(now)
        output.gain.setTargetAtTime(0, now, FADE / 2)
      }
      for (const node of segment.nodes) node.stop(now + FADE * 4)
    }
    this.segments = []
  }

  private async preload(position: number): Promise<void> {
    const index = Math.floor(position / this.rate / CHUNK_SECONDS)
    const audible = [...this.layers.values()].filter((layer) => layer.audible && layer.source)
    await Promise.all(audible.map((layer) => this.loadChunk(layer, index)))
  }

  private async loadChunk(layer: Layer, index: number): Promise<AudioBuffer | null> {
    try {
      return await layer.source!.getChunk(this.context, index)
    } catch {
      this.onError('No se pudo leer el audio de una pista.')
      return null
    }
  }

  // --- Scheduling ---------------------------------------------------------------------

  private addSegment(from: number, startsAt: number): void {
    // A loop only applies when playback starts before its end.
    const to = this.loop && from < this.loop.end ? this.loop.end : this.duration
    this.segments.push({ from, to, startsAt, output: new Map(), scheduled: new Map(), nodes: new Set() })
  }

  private endOf(segment: Segment): number {
    return segment.startsAt + (segment.to - segment.from) / this.rate
  }

  private async schedule(horizon = this.context.currentTime + LOOKAHEAD): Promise<void> {
    const last = this.segments.at(-1)
    if (!last) return
    if (horizon > this.endOf(last) && this.loop && last.to === this.loop.end) {
      this.addSegment(this.loop.start, this.endOf(last))
    } else if (!this.loop && this.context.currentTime > this.endOf(last) + 0.05) {
      this.pause()
      this.restingPosition = 0
      this.onEnded()
      return
    }
    const now = this.context.currentTime
    this.segments = this.segments.filter((segment) => this.endOf(segment) > now - 1)
    await Promise.all(this.segments.map((segment) => this.fillSegment(segment, horizon)))
  }

  private async fillSegment(segment: Segment, horizon: number): Promise<void> {
    const until = Math.min(segment.to, segment.from + (horizon - segment.startsAt) * this.rate)
    const audibleFrom = segment.from + Math.max(0, this.context.currentTime - segment.startsAt) * this.rate
    const work: Promise<void>[] = []
    for (const [key, layer] of this.layers) {
      if (!layer.audible) {
        segment.scheduled.delete(key)
        continue
      }
      const start = segment.scheduled.get(key) ?? audibleFrom
      if (start >= until) continue
      const output = this.segmentOutput(segment, key, layer)
      if (layer.source) work.push(this.scheduleChunks(segment, key, layer, output, start, until))
      else {
        segment.scheduled.set(key, until)
        this.scheduleNotes(segment, layer, output, start, until)
      }
    }
    this.scheduleMetronome(segment, until)
    await Promise.all(work)
  }

  /** One gain per layer and segment, with short fades so cuts do not click. */
  private segmentOutput(segment: Segment, key: string, layer: Layer): GainNode {
    let output = segment.output.get(key)
    if (!output) {
      output = new GainNode(this.context, { gain: 0 })
      output.connect(layer.gain)
      const end = this.endOf(segment)
      const start = Math.max(segment.startsAt, this.context.currentTime)
      // Playback from the very beginning keeps the first attack intact.
      output.gain.setValueAtTime(segment.from === 0 ? 1 : 0, start)
      output.gain.linearRampToValueAtTime(1, start + FADE)
      if (segment.to < this.duration) {
        output.gain.setValueAtTime(1, Math.max(start + FADE, end - FADE))
        output.gain.linearRampToValueAtTime(0, end)
      }
      segment.output.set(key, output)
    }
    return output
  }

  private async scheduleChunks(
    segment: Segment, key: string, layer: Layer, output: GainNode, start: number, until: number,
  ): Promise<void> {
    const { generation } = this
    // The file at a slower speed is longer: song time maps to file time through the rate.
    const toFile = (songTime: number) => songTime / this.rate
    const firstChunk = Math.floor(toFile(start) / CHUNK_SECONDS + 1e-6)
    const lastChunk = Math.ceil(toFile(until) / CHUNK_SECONDS - 1e-6)
    segment.scheduled.set(key, Math.min(segment.to, lastChunk * CHUNK_SECONDS * this.rate))
    for (let index = firstChunk; index < lastChunk; index++) {
      const { frames, sampleRate } = await layer.source!.getInfo()
      if (index * sampleRate >= frames) break
      const buffer = await this.loadChunk(layer, index)
      if (!buffer || generation !== this.generation || !this.segments.includes(segment)) return
      this.startChunk(segment, output, buffer, index, toFile(Math.max(start, segment.from)), toFile(segment.to))
    }
  }

  private startChunk(segment: Segment, output: GainNode, buffer: AudioBuffer, index: number, fromFile: number, toFile: number): void {
    const chunkStart = index * CHUNK_SECONDS
    let offset = Math.max(0, fromFile - chunkStart)
    let when = segment.startsAt + chunkStart + offset - segment.from / this.rate
    const late = this.context.currentTime - when
    // A chunk that arrives late joins at the right place instead of shifting everything after it.
    if (late > 0) {
      offset += late
      when += late
    }
    const length = Math.min(buffer.duration, toFile - chunkStart) - offset
    if (length <= 0) return
    const node = new AudioBufferSourceNode(this.context, { buffer })
    node.connect(output)
    node.start(when, offset, length)
    this.track(segment, node)
  }

  private scheduleNotes(segment: Segment, layer: Layer, output: GainNode, start: number, until: number): void {
    if (layer.content.type !== 'notes') return
    const { notes, role, isDrum } = layer.content
    for (const note of notes) {
      // Notes already sounding at the start of a segment are resumed.
      const isResumed = note.start < start && note.end > start + 0.05 && start <= segment.from + 1e-3 && !isDrum
      if ((note.start < start && !isResumed) || note.start >= until) continue
      const begin = Math.max(note.start, start)
      const when = Math.max(segment.startsAt + (begin - segment.from) / this.rate, this.context.currentTime)
      const node = isDrum
        ? scheduleDrum(this.context, output, note.pitch, when, note.velocity ?? 90)
        : scheduleNote(this.context, output, note, role, when, (Math.min(note.end, segment.to) - begin) / this.rate)
      this.track(segment, node)
    }
  }

  private scheduleMetronome(segment: Segment, until: number): void {
    const start = segment.scheduled.get('metronome') ?? segment.from
    for (const beat of this.beats) {
      if (beat.time < start || beat.time >= until) continue
      const when = segment.startsAt + (beat.time - segment.from) / this.rate
      if (when >= this.context.currentTime) this.track(segment, scheduleClick(this.context, this.metronome, beat.downbeat, when))
    }
    segment.scheduled.set('metronome', Math.max(start, until))
  }

  private track(segment: Segment, node: AudioScheduledSourceNode): void {
    segment.nodes.add(node)
    node.onended = () => {
      segment.nodes.delete(node)
      node.disconnect()
    }
  }

  /** Schedule a whole range at once. Used with OfflineAudioContext to measure synchronisation. */
  async scheduleOffline(from: number): Promise<void> {
    this.addSegment(from, 0)
    const last = this.segments.at(-1)!
    await this.fillSegment(last, this.endOf(last))
  }
}
