/** Basic synthesizer for transcribed notes. It is a reconstruction aid, not the original sound. */
import type { Role } from '@/api/types'

export interface SynthNote { start: number; end: number; pitch: number; velocity?: number | null }

interface Voice { wave: OscillatorType; attack: number; release: number; cutoff: number; gain: number }

const VOICES: Record<Role | 'none', Voice> = {
  base: { wave: 'triangle', attack: 0.008, release: 0.08, cutoff: 900, gain: 0.34 },
  colchon: { wave: 'sawtooth', attack: 0.18, release: 0.35, cutoff: 1100, gain: 0.07 },
  pulso: { wave: 'triangle', attack: 0.004, release: 0.1, cutoff: 4000, gain: 0.16 },
  melodia: { wave: 'triangle', attack: 0.012, release: 0.12, cutoff: 3500, gain: 0.2 },
  destellos: { wave: 'sine', attack: 0.004, release: 0.4, cutoff: 8000, gain: 0.16 },
  tension: { wave: 'sawtooth', attack: 0.05, release: 0.2, cutoff: 1600, gain: 0.07 },
  teclas: { wave: 'triangle', attack: 0.005, release: 0.16, cutoff: 2600, gain: 0.15 },
  ritmo: { wave: 'triangle', attack: 0.002, release: 0.05, cutoff: 6000, gain: 0.3 },
  none: { wave: 'triangle', attack: 0.008, release: 0.12, cutoff: 2600, gain: 0.15 },
}

export function scheduleNote(
  context: BaseAudioContext, output: AudioNode, note: SynthNote, role: Role | null, when: number, duration: number,
): AudioScheduledSourceNode {
  const voice = VOICES[role ?? 'none']
  const oscillator = new OscillatorNode(context, { type: voice.wave, frequency: 440 * 2 ** ((note.pitch - 69) / 12) })
  const filter = new BiquadFilterNode(context, { type: 'lowpass', frequency: voice.cutoff })
  const envelope = new GainNode(context, { gain: 0 })
  const peak = (voice.gain * (note.velocity ?? 80)) / 100
  const end = when + Math.max(duration, voice.attack + 0.02)
  envelope.gain.setValueAtTime(0, when)
  envelope.gain.linearRampToValueAtTime(peak, when + voice.attack)
  envelope.gain.setTargetAtTime(peak * 0.6, when + voice.attack, 0.25)
  envelope.gain.setTargetAtTime(0, end, voice.release / 3)
  oscillator.connect(filter).connect(envelope).connect(output)
  oscillator.start(when)
  oscillator.stop(end + voice.release * 2)
  return oscillator
}

const noiseByContext = new WeakMap<BaseAudioContext, AudioBuffer>()

function noise(context: BaseAudioContext): AudioBuffer {
  let buffer = noiseByContext.get(context)
  if (!buffer) {
    buffer = context.createBuffer(1, context.sampleRate / 4, context.sampleRate)
    const data = buffer.getChannelData(0)
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
    noiseByContext.set(context, buffer)
  }
  return buffer
}

/** General MIDI drums reduced to three sounds: kick, snare and cymbal. */
export function scheduleDrum(
  context: BaseAudioContext, output: AudioNode, pitch: number, when: number, velocity = 90,
): AudioScheduledSourceNode {
  const level = new GainNode(context, { gain: 0 })
  const strength = velocity / 127
  level.connect(output)
  if (pitch === 35 || pitch === 36) {
    const kick = new OscillatorNode(context, { frequency: 120 })
    kick.frequency.exponentialRampToValueAtTime(45, when + 0.12)
    level.gain.setValueAtTime(0.7 * strength, when)
    level.gain.exponentialRampToValueAtTime(0.001, when + 0.25)
    kick.connect(level)
    kick.start(when)
    kick.stop(when + 0.3)
    return kick
  }
  const isSnare = pitch >= 37 && pitch <= 40
  const burst = new AudioBufferSourceNode(context, { buffer: noise(context) })
  const filter = new BiquadFilterNode(context, { type: isSnare ? 'bandpass' : 'highpass', frequency: isSnare ? 1800 : 7500 })
  level.gain.setValueAtTime((isSnare ? 0.35 : 0.16) * strength, when)
  level.gain.exponentialRampToValueAtTime(0.001, when + (isSnare ? 0.16 : 0.07))
  burst.connect(filter).connect(level)
  burst.start(when)
  burst.stop(when + 0.2)
  return burst
}

export function scheduleClick(context: BaseAudioContext, output: AudioNode, accent: boolean, when: number): AudioScheduledSourceNode {
  const click = new OscillatorNode(context, { type: 'square', frequency: accent ? 1760 : 1175 })
  const level = new GainNode(context, { gain: 0 })
  level.gain.setValueAtTime(accent ? 0.12 : 0.07, when)
  level.gain.exponentialRampToValueAtTime(0.0005, when + 0.04)
  click.connect(level).connect(output)
  click.start(when)
  click.stop(when + 0.05)
  return click
}
