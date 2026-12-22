import type { Role } from '@/api/types'
import { scheduleNote, type SynthNote } from '@/audio/synth'

export interface Tone {
  beat: number; duration: number; pitches: number[]; velocity?: number; voice?: number
  instrument?: Role; articulation?: string
}
export interface Example {
  notes: Tone[]; tempo?: number; repeats?: number; automation?: { beat: number; gain: number }[]
}
export interface Block {
  type: string; bind?: string; title?: string; text?: string; step?: number; span?: number
  points?: [number,number][]; choices?: string[]; values?: number[]; audition?: boolean; trackKey?: string
  graphics?: { kind: string; x: number; y: number; x2: number; y2: number; label?: string }[]
}
export interface Interactive {
  layout?: string; variables?: Record<string, number>; example?: Example; blocks: Block[]
}
export interface Played extends SynthNote { voice: number; role: Role | null }
export const limits: Record<string, number[]> = {
  bass: [0,127], transpose: [-36,36], tempo: [30,300], delay: [0,2,.05], filter: [50,18000],
  gain: [0,1,.05], inversion: [0,8], voice: [-1,15], stretch: [.25,4,.25], step: [0,31], loop: [0,1],
}
export function renderExample(example: Example, v: Record<string, number>): Played[] {
  const scale = 60 / Math.max(30, v.tempo ?? example.tempo ?? 100) * (v.stretch ?? 1)
  const length = Math.max(...example.notes.map(n => n.beat + n.duration))
  const notes: Played[] = []
  for (let i = 0; i < (example.repeats ?? 1); i++) {
    for (const n of example.notes) {
      const voice = n.voice ?? 0
      if ((v.voice ?? -1) >= 0 && voice !== v.voice) continue
      const pitches = [...n.pitches].sort((a,b) => a-b)
      for (let j = 0; j < (v.inversion ?? 0) && pitches.length > 1; j++) {
        pitches.push(pitches.shift()! + 12)
        pitches.sort((a,b) => a-b)
      }
      if (!voice && v.bass !== undefined) pitches[0] = v.bass
      const start = (i * length + n.beat) * scale
      const duration = n.duration * scale * (n.articulation === 'staccato' ? .5 : n.articulation === 'legato' ? 1.05 : 1)
      for (const p of pitches) {
        const pitch = Math.round(p + (v.transpose ?? 0))
        if (pitch >= 0 && pitch < 128) notes.push({ start, end: start + duration, pitch, velocity: n.velocity ?? 80, voice, role: n.instrument ?? 'teclas' })
      }
    }
  }
  return notes
}

export function audition(ctx: AudioContext, notes: Played[], v: Record<string,number>, example?: Example) {
  const output = new GainNode(ctx, { gain: (v.gain ?? 1) * .55 })
  const filter = new BiquadFilterNode(ctx, { frequency: v.filter ?? 16000 })
  const compressor = new DynamicsCompressorNode(ctx)
  output.connect(filter).connect(compressor).connect(ctx.destination)
  if (v.delay) {
    const delay = new DelayNode(ctx, { maxDelayTime: 2, delayTime: v.delay })
    filter.connect(delay).connect(new GainNode(ctx, { gain: .45 })).connect(compressor)
  }
  const start = ctx.currentTime + .04
  for (const point of example?.automation ?? []) {
    output.gain.setValueAtTime(point.gain * .55 * (v.gain ?? 1), start + point.beat * 60 / (v.tempo ?? example?.tempo ?? 100) * (v.stretch ?? 1))
  }
  const sources = notes.map(n => scheduleNote(ctx, output, n, n.role, start + n.start, n.end - n.start))
  return () => {
    sources.forEach(s => s.stop())
    compressor.disconnect()
  }
}

export const bassLab: Interactive = {
  variables: { bass: 36, delay: 0 },
  example: { tempo: 104, notes: [
    { beat: 0, duration: 4, pitches: [36], instrument: 'base' },
    ...[64,67,71,67].map((p,i) => ({ beat: i, duration: .9, pitches: [p], voice: 1 })),
  ] },
  blocks: [
    { type: 'PianoRoll', title: 'Una melodía, dos apoyos', span: 2 },
    { type: 'PianoKeyboard', title: 'Cambia el bajo · {bass}', bind: 'bass', audition: true },
    { type: 'ChordDiagram', title: 'Notas del conjunto' },
    { type: 'ParameterSlider', bind: 'delay', title: 'Eco en segundos' },
    { type: 'ChoiceSelector', bind: 'voice', choices: ['Bajo', 'Melodía'], title: 'Aísla una voz', audition: true },
    { type: 'ExerciseCard', text: 'Suena un bajo en {bass} al reunir las voces. Prueba Do y después La. ¿Con qué bajo te apetece cerrar la frase? Conserva la melodía y cambia el apoyo en la segunda vuelta de tu loop.', span: 2 },
  ],
}
