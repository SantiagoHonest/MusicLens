import workletUrl from './pcmCapture.worklet.js?worker&url'
import { encodeWav, toInt16, type StereoBlock } from './wavEncoder'

/** Below this peak (about -66 dBFS) a take is treated as silent. */
export const SILENCE_PEAK = 0.0005

/**
 * Records an audio graph node as uncompressed stereo PCM, so a captured tab is not
 * compressed a second time. Samples are kept as Int16 to hold memory down on long takes.
 */
export class PcmRecorder {
  private blocks: StereoBlock[] = []
  private recording = false
  private peakValue = 0

  private constructor(private readonly node: AudioWorkletNode, private readonly sampleRate: number) {}

  static async create(context: AudioContext, source: AudioNode): Promise<PcmRecorder> {
    await context.audioWorklet.addModule(workletUrl)
    // Explicit stereo: a mono source is upmixed so every block has two channels.
    const node = new AudioWorkletNode(context, 'pcm-capture', { channelCount: 2, channelCountMode: 'explicit' })
    // Muted output keeps the graph running without playing the tab a second time.
    const muted = new GainNode(context, { gain: 0 })
    source.connect(node)
    node.connect(muted).connect(context.destination)
    const recorder = new PcmRecorder(node, context.sampleRate)
    node.port.onmessage = (event: MessageEvent<[Float32Array, Float32Array]>) => recorder.collect(event.data)
    return recorder
  }

  get peak(): number {
    return this.peakValue
  }

  start(): void {
    this.blocks = []
    this.peakValue = 0
    this.recording = true
  }

  stop(): Blob {
    this.recording = false
    return encodeWav(this.blocks, this.sampleRate)
  }

  dispose(): void {
    this.recording = false
    this.node.port.onmessage = null
    this.node.disconnect()
    this.blocks = []
  }

  private collect([left, right]: [Float32Array, Float32Array]): void {
    if (!this.recording) return
    for (const sample of left) this.peakValue = Math.max(this.peakValue, Math.abs(sample))
    for (const sample of right) this.peakValue = Math.max(this.peakValue, Math.abs(sample))
    this.blocks.push([Int16Array.from(left, toInt16), Int16Array.from(right, toInt16)])
  }
}
