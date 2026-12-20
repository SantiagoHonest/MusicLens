/**
 * Renders the real AudioEngine offline and reports where each layer's attacks land.
 * Used by sync.spec.ts: an audio layer and a synthesized note layer must line up.
 */
import { AudioEngine, type LayerContent } from '@/audio/engine'

const SAMPLE_RATE = 44100

/** Times where the signal first crosses a threshold after at least 0.3 s of quiet. */
function attacks(channel: Float32Array, threshold = 0.05): number[] {
  const found: number[] = []
  let last = -Infinity
  for (let index = 0; index < channel.length; index++) {
    if (Math.abs(channel[index]!) >= threshold && index - last > 0.3 * SAMPLE_RATE) {
      found.push(index / SAMPLE_RATE)
      last = index
    } else if (Math.abs(channel[index]!) >= threshold) last = index
  }
  return found
}

async function render(layers: Map<string, LayerContent>, from: number, seconds: number, rate = 1): Promise<number[]> {
  const context = new OfflineAudioContext(1, Math.ceil(seconds * SAMPLE_RATE), SAMPLE_RATE)
  const engine = new AudioEngine(context)
  engine.duration = 8
  engine.setLayers(layers)
  if (rate !== 1) await engine.setRate(rate)
  for (const key of layers.keys()) engine.setLevel(key, 1)
  await engine.scheduleOffline(from)
  const output = await context.startRendering()
  return attacks(output.getChannelData(0))
}

async function run(): Promise<Record<string, number[]>> {
  const clicks = Array.from({ length: 7 }, (_, index) => index + 1)
  const audio: LayerContent = { type: 'audio', url: () => '/sync-audio.wav' }
  const notes: LayerContent = {
    type: 'notes', role: null, isDrum: true, notes: clicks.map((time) => ({ start: time, end: time + 0.1, pitch: 37, velocity: 120 })),
  }
  return {
    audio: await render(new Map([['audio', audio]]), 0, 8),
    notes: await render(new Map([['notes', notes]]), 0, 8),
    audioFrom2_5: await render(new Map([['audio', audio]]), 2.5, 5),
    notesFrom2_5: await render(new Map([['notes', notes]]), 2.5, 5),
  }
}

Object.assign(window, { runSync: run })
