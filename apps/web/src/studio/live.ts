/**
 * Live link helpers (pure): where SynthMate's playhead is now, bar and beat, and which notes are recent.
 * Times are seconds of the native timeline; ticks are 960 per quarter note on the wire.
 */

export interface TimeSignature { numerator: number; denominator: number }

export interface LiveTransport {
  bpm: number
  timeSignature: TimeSignature
  ppq: number
  state: string
  positionTicks: number
  positionSeconds: number
  bar?: number
  beat?: number
  tempoChanges?: { tick: number; bpm: number }[]
  extrapolated?: boolean
}

export interface LiveNote {
  id: string
  kind: 'note'
  pitch: number
  velocity?: number
  layerId?: string
  origin?: string
  audioTimeMs: number
  durationTicks?: number
}

export interface LiveLink {
  sessionId: string
  nativeId: string
  projectId: string | null
  name: string
  permissions: string[]
  revision: number | null
  connectedAt: string
  secondsSinceMessage: number
  transport: LiveTransport | null
  commands: string[]
  unsupported: { id: string; reason: string }[]
  recentNotes: number
}

export interface CommandOutcomeLive {
  commandId: string
  command: string
  status: 'requested' | 'pending' | 'executed' | 'rejected' | 'failed' | 'cancelled' | 'expired' | 'disconnected'
  executed?: boolean
  reason?: string
}

/** Position now: the last report moved forward by the time elapsed while playing (never while stopped). */
export function positionNow(transport: LiveTransport, receivedAtMs: number, nowMs: number): number {
  if (transport.state !== 'playing') return transport.positionSeconds
  return transport.positionSeconds + Math.max(0, nowMs - receivedAtMs) / 1000
}

/** 1-based bar and beat at a position, for a constant tempo (tempo changes move bars: use the native bars then). */
export function barBeat(seconds: number, bpm: number, signature: TimeSignature): { bar: number; beat: number } {
  const beatSeconds = (60 / Math.max(bpm, 1)) * (4 / Math.max(signature.denominator, 1))
  const beats = Math.floor(seconds / beatSeconds + 1e-6)
  const perBar = Math.max(signature.numerator, 1)
  return { bar: Math.floor(beats / perBar) + 1, beat: (beats % perBar) + 1 }
}

/** Notes heard in the last `spanMs`, newest audio time as the reference. */
export function recentNotes(notes: LiveNote[], spanMs: number): LiveNote[] {
  if (!notes.length) return []
  const newest = Math.max(...notes.map((note) => note.audioTimeMs))
  return notes.filter((note) => note.audioTimeMs >= newest - spanMs)
}

/** Keep at most `limit` items, dropping the oldest: a live feed must never grow without bound. */
export function appendBounded<T>(list: T[], items: T[], limit: number): T[] {
  const next = [...list, ...items]
  return next.length > limit ? next.slice(next.length - limit) : next
}

/** MusicLens track keys of native layers are `sm:<layerId>`. */
export function layerIdOf(trackKey: string): string {
  return trackKey.startsWith('sm:') ? trackKey.slice(3) : trackKey
}
