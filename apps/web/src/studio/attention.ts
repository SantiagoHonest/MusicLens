/**
 * Attention Director: which cue of a listening script is active now, and in which phase (anticipate, perceive,
 * understand). It is a pure function of the playback clock's position and the session state, so seeking, pausing,
 * looping, changing speed or source simply produce a new answer: no wall-clock timers, no backlog of missed events
 * after a jump, and no repeated notifications on every pass of a loop.
 */

export type CuePhase = 'anticipate' | 'perceive' | 'understand'
export type CompanionStyle = 'inmersiva' | 'acompanada' | 'entrenamiento'

export interface Window { start: number; end: number }

export interface ListeningCue {
  id: string
  insightId: string | null
  techniqueId: string | null
  kind: string
  dimension: string
  title: string
  question: string
  anticipateText: string
  perceiveText: string
  short: string
  long: string
  phenomenon: Window
  anticipate: Window | null
  perceive: Window
  understand: Window
  context: Window
  loop: Window
  tracks: string[]
  evidenceIds: string[]
  provenance: string
  confidence: 'alta' | 'media' | 'baja'
  priority: number
  readingSeconds: number
  listeningSeconds: number
  reveal: 'immediate' | 'after-listening' | 'on-demand'
  repeat: 'once' | 'each-pass'
  enabled: boolean
  visualization: { visualization: string; mode?: string | null; params?: Record<string, unknown> } | null
  listen: { label: string; region?: Window | null; source?: 'original' | 'stems' | 'midi' | null; solo?: string[] }[]
  experiment: { type: string; params?: Record<string, unknown> } | null
  transfer: string
}

export interface AttentionState {
  mode: 'flow' | 'focus'
  style: CompanionStyle
  rate: number
  anticipation: boolean
  /** Cues already understood: in later passes they only show a quiet marker. */
  seen: ReadonlySet<string>
  /** Cues the person hid for this session. */
  hidden: ReadonlySet<string>
  /** Cues whose explanation the person asked to reveal (training style). */
  revealed: ReadonlySet<string>
  pinned: string | null
}

export interface Direction {
  cue: ListeningCue | null
  phase: CuePhase | null
  /** Seen before: show a marker, not a new card. */
  quiet: boolean
  /** The explanation may be shown now (false in training until revealed). */
  explain: boolean
  suspended: boolean
}

/** Above this speed anticipation is dropped and short understanding windows are skipped. */
export const FAST_RATE = 1.25
const MIN_ANTICIPATION_SECONDS = 1.2

const NONE: Direction = { cue: null, phase: null, quiet: false, explain: false, suspended: false }

function inside(window: Window | null, position: number): boolean {
  return window !== null && position >= window.start && position < window.end
}

/** Real seconds a window lasts at the current speed. */
function realSeconds(window: Window, rate: number): number {
  return (window.end - window.start) / Math.max(rate, 0.1)
}

/** The phase of a cue at a position, or null. Understanding wins over perceiving when windows overlap. */
export function phaseAt(cue: ListeningCue, position: number, state: AttentionState): CuePhase | null {
  const fast = state.rate > FAST_RATE
  if (inside(cue.understand, position) && cue.reveal !== 'on-demand') {
    const readable = realSeconds(cue.understand, state.rate) >= cue.readingSeconds
    if (!fast || readable) return 'understand'
  }
  if (inside(cue.perceive, position)) return 'perceive'
  if (
    cue.anticipate && state.anticipation && !fast && inside(cue.anticipate, position) &&
    realSeconds(cue.anticipate, state.rate) >= MIN_ANTICIPATION_SECONDS
  ) return 'anticipate'
  return null
}

function explainable(cue: ListeningCue, state: AttentionState): boolean {
  if (state.style === 'entrenamiento' || cue.reveal === 'after-listening') return state.revealed.has(cue.id)
  return true
}

function wins(cue: ListeningCue, phase: CuePhase, best: { cue: ListeningCue; phase: CuePhase }): boolean {
  const weight = PHASE_WEIGHT[phase] - PHASE_WEIGHT[best.phase]
  return weight > 0 || (weight === 0 && cue.priority > best.cue.priority)
}

function startOf(cue: ListeningCue, phase: CuePhase): number {
  return phase === 'anticipate' ? cue.anticipate!.start : phase === 'perceive' ? cue.perceive.start : cue.understand.start
}

/** On a tie, what is sounding now wins over an explanation: listening is kept free of reading. */
const PHASE_WEIGHT: Record<CuePhase, number> = { perceive: 2, anticipate: 1, understand: 0 }

/** At most one main cue: the most recently started phase, then perceive over explanations, then priority. */
export function direct(cues: ListeningCue[], position: number, state: AttentionState): Direction {
  if (state.mode === 'focus') return { ...NONE, suspended: true }
  const pinned = state.pinned ? cues.find((cue) => cue.id === state.pinned) : undefined
  if (pinned) {
    const phase = phaseAt(pinned, position, state) ?? 'understand'
    return { cue: pinned, phase, quiet: false, explain: explainable(pinned, state), suspended: false }
  }
  let best: { cue: ListeningCue; phase: CuePhase; start: number } | null = null
  for (const cue of cues) {
    if (!cue.enabled || state.hidden.has(cue.id)) continue
    const phase = phaseAt(cue, position, state)
    if (!phase) continue
    const start = startOf(cue, phase)
    if (!best || start > best.start || (start === best.start && wins(cue, phase, best))) best = { cue, phase, start }
  }
  if (!best) return NONE
  const quiet = best.cue.repeat === 'once' && state.seen.has(best.cue.id)
  return { cue: best.cue, phase: best.phase, quiet, explain: explainable(best.cue, state), suspended: false }
}

/** Navigation without moving the playhead: the cue before or after a position. */
export function neighbour(cues: ListeningCue[], position: number, direction: 1 | -1): ListeningCue | null {
  const enabled = cues.filter((cue) => cue.enabled).sort((a, b) => a.perceive.start - b.perceive.start)
  if (direction > 0) return enabled.find((cue) => cue.perceive.start > position + 0.25) ?? null
  return [...enabled].reverse().find((cue) => cue.perceive.start < position - 0.25) ?? null
}

/** Where to place the playhead to hear a cue with its preparation. */
export function cueEntry(cue: ListeningCue): number {
  return cue.anticipate?.start ?? Math.max(0, cue.perceive.start - 2)
}
