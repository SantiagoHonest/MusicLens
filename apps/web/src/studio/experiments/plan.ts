/**
 * Turn an experiment (type + params) into a concrete listening plan: which notes replace which, what is muted,
 * which filter applies and the A/B sequence. Pure: it receives the song data, it never changes it.
 */
import type { Beat, Note, Range, Track } from '@/api/types'
import type { FilterSpec, ListenStep, Source } from '@/studio/types'
import { i18n } from '@/i18n'
import { changeSubdivision, modifyRhythm, removeNotes, revoice, simplifyPattern, transpose } from './transforms'

export interface ExperimentContext {
  tracks: Track[]
  notes: Map<string, Note[]>
  beats: Beat[]
  region: Range
  /** Track keys ordered by prominence, for "keep the N most present layers". */
  prominence: string[]
}

export interface ExperimentPlan {
  source: Source
  overrides: Map<string, Note[]>
  mute: string[]
  solo: string[]
  filter: FilterSpec | null
  /** Stepwise plans (add layers, reorder entries, rebuild): each step a listening step. */
  steps: ListenStep[]
  changed: string[]
  kept: string[]
  warnings: string[]
}

type Params = Record<string, unknown>

const t = (key: string, values: Record<string, unknown> = {}) => i18n.global.t(`studio.experiments.plan.${key}`, values)

function keys(params: Params, name = 'trackKeys'): string[] {
  const value = params[name]
  return Array.isArray(value) ? value.map(String) : typeof value === 'string' ? [value] : []
}

function emptyPlan(source: Source): ExperimentPlan {
  return { source, overrides: new Map(), mute: [], solo: [], filter: null, steps: [], changed: [], kept: [], warnings: [] }
}

/** Notes of a track inside the region; transforms only touch what is being studied. */
function regionNotes(context: ExperimentContext, key: string): { inside: Note[]; outside: Note[] } {
  const all = context.notes.get(key) ?? []
  const inside = all.filter((note) => note.end > context.region.start && note.start < context.region.end)
  const ids = new Set(inside.map((note) => note.id))
  return { inside, outside: all.filter((note) => !ids.has(note.id)) }
}

function overrideEach(context: ExperimentContext, plan: ExperimentPlan, targets: string[], transform: (notes: Note[]) => Note[]): void {
  for (const key of targets) {
    if (!context.notes.get(key)?.length) {
      plan.warnings.push(t('needsMidi', { track: context.tracks.find((item) => item.key === key)?.label ?? key }))
      continue
    }
    const { inside, outside } = regionNotes(context, key)
    plan.overrides.set(key, [...outside, ...transform(inside)])
  }
}

/** One step per added layer: first one alone, then two, then three… */
function progressive(context: ExperimentContext, order: string[], stepSeconds: number, source: Source): ListenStep[] {
  const start = context.region.start
  return order.map((_, i) => ({
    label: `${i + 1}. + ${context.tracks.find((t) => t.key === order[i])?.label ?? order[i]}`,
    region: { start, end: Math.min(context.region.end, start + stepSeconds) },
    source,
    solo: order.slice(0, i + 1),
  }))
}

const MIDI_TRANSFORMS: Record<string, (notes: Note[], params: Params, beats: Beat[]) => Note[]> = {
  shift_register: (notes, p) => transpose(notes, Number(p.semitones ?? 12)),
  keep_pulse_change_harmony: (notes, p) => transpose(notes, Number(p.semitones ?? 5)),
  simplify_pattern: (notes, p, beats) => simplifyPattern(notes, beats, (p.keep as 'downbeats' | 'beats' | 'strong') ?? 'beats'),
  remove_notes: (notes, p) => removeNotes(notes, Number(p.share ?? 0.3), (p.criterion as 'shortest' | 'quietest' | 'every_other') ?? 'shortest'),
  change_subdivision: (notes, p, beats) => changeSubdivision(notes, beats, Number(p.subdivision ?? 4)),
  keep_harmony_change_pulse: (notes, p, beats) => changeSubdivision(notes, beats, Number(p.subdivision ?? 3)),
  modify_rhythm: (notes, p, beats) => modifyRhythm(notes, beats, Number(p.swing ?? 0.2), Number(p.shiftBeats ?? 0)),
}

export function planExperiment(type: string, params: Params, context: ExperimentContext): ExperimentPlan {
  const playable = context.tracks.filter((t) => t.key !== 'original').map((t) => t.key)
  const midiTransform = MIDI_TRANSFORMS[type]
  if (midiTransform) {
    const plan = emptyPlan('midi')
    const targets = keys(params)
    overrideEach(context, plan, targets, (notes) => midiTransform(notes, params, context.beats))
    plan.changed = targets
    plan.kept = playable.filter((key) => !targets.includes(key))
    return plan
  }
  if (type === 'compare_voicings') {
    const plan = emptyPlan('midi')
    const targets = playable.filter((key) => !context.tracks.find((t) => t.key === key)?.isDrum)
    overrideEach(context, plan, targets, (notes) => revoice(notes, (params.voicing as 'close' | 'open' | 'drop2' | 'shell') ?? 'open'))
    plan.changed = [...plan.overrides.keys()]
    plan.kept = playable.filter((key) => !plan.changed.includes(key))
    return plan
  }
  if (type === 'remove_layer' || type === 'transition_without') {
    const plan = emptyPlan('stems')
    plan.mute = keys(params)
    plan.changed = plan.mute
    plan.kept = playable.filter((key) => !plan.mute.includes(key))
    if (type === 'transition_without' && typeof params.time === 'number') {
      const around = { start: Math.max(0, params.time - 6), end: params.time + 6 }
      plan.steps = [
        { label: t('withAll'), region: around, source: 'stems' },
        { label: t('without'), region: around, source: 'stems', mute: plan.mute },
      ]
    }
    return plan
  }
  if (type === 'isolate_voices') {
    const plan = emptyPlan('midi')
    plan.solo = [...new Set(keys(params, 'voices').map((id) => id.split('#')[0]!))]
    plan.changed = plan.solo
    plan.warnings.push(t('voicesThroughTrack'))
    return plan
  }
  if (type === 'reduce_density') {
    const plan = emptyPlan('stems')
    const keep = Number(params.keepLayers ?? 3)
    const ordered = context.prominence.length ? context.prominence : playable
    plan.solo = ordered.slice(0, keep)
    plan.kept = plan.solo
    plan.changed = playable.filter((key) => !plan.solo.includes(key))
    return plan
  }
  if (type === 'brightness_filter') {
    const plan = emptyPlan('original')
    plan.filter = {
      type: (params.type as FilterSpec['type']) ?? 'lowpass', frequency: Number(params.frequency ?? 2000), q: Number(params.q ?? 0.8),
    }
    plan.changed = ['mix']
    return plan
  }
  if (type === 'add_layers' || type === 'reorder_entries' || type === 'rebuild_section') {
    const plan = emptyPlan('stems')
    const order = keys(params, 'order').length ? keys(params, 'order') : context.prominence.slice().reverse()
    plan.steps = progressive(context, order, Number(params.stepSeconds ?? 8), 'stems')
    plan.changed = order
    return plan
  }
  if (type === 'compare_textures') {
    const plan = emptyPlan('original')
    const regions = (params.regions as Range[] | undefined) ?? []
    plan.steps = regions.slice(0, 2).map((region, i) => ({ label: i ? 'B' : 'A', region, source: 'original' as Source }))
    if (plan.steps.length < 2) plan.warnings.push(t('twoRegions'))
    return plan
  }
  const plan = emptyPlan('original')
  plan.warnings.push(t('unknownType', { type }))
  return plan
}
