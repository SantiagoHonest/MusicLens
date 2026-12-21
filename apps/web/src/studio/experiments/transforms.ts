/**
 * Experiment transforms: pure functions that build a variant from the song's notes without touching them.
 * Each one changes a single variable, so the comparison with the original says something about that variable.
 */
import type { Beat, Note } from '@/api/types'

export function transpose(notes: Note[], semitones: number): Note[] {
  return notes.map((note) => ({ ...note, pitch: clampPitch(note.pitch + semitones) }))
}

function clampPitch(pitch: number): number {
  return Math.max(0, Math.min(127, Math.round(pitch)))
}

/** Remove a share of the notes, choosing the shortest, the quietest, or every other one. */
export function removeNotes(notes: Note[], share: number, criterion: 'shortest' | 'quietest' | 'every_other'): Note[] {
  const count = Math.round(notes.length * Math.max(0, Math.min(share, 0.95)))
  if (criterion === 'every_other') {
    const sorted = [...notes].sort((a, b) => a.start - b.start)
    const step = notes.length / Math.max(count, 1)
    const drop = new Set(Array.from({ length: count }, (_, i) => sorted[Math.floor(i * step + step / 2)]?.id))
    return sorted.filter((note) => !drop.has(note.id))
  }
  const score = (note: Note) => (criterion === 'shortest' ? note.end - note.start : note.velocity ?? 64)
  const drop = new Set([...notes].sort((a, b) => score(a) - score(b)).slice(0, count).map((note) => note.id))
  return notes.filter((note) => !drop.has(note.id))
}

/** Nearest beat time to `time` (binary search on sorted beats). */
export function nearestBeat(beats: Beat[], time: number): Beat | null {
  if (!beats.length) return null
  let low = 0
  let high = beats.length - 1
  while (high - low > 1) {
    const mid = (low + high) >> 1
    if (beats[mid]!.time <= time) low = mid
    else high = mid
  }
  return Math.abs(beats[low]!.time - time) <= Math.abs(beats[high]!.time - time) ? beats[low]! : beats[high]!
}

/** Keep only the notes that start near a downbeat, a beat, or a strong position (downbeats + half bar). */
export function simplifyPattern(notes: Note[], beats: Beat[], keep: 'downbeats' | 'beats' | 'strong'): Note[] {
  const period = beatPeriod(beats)
  const tolerance = period * 0.18
  const strong = strongBeats(beats)
  return notes.filter((note) => {
    const beat = nearestBeat(beats, note.start)
    if (!beat || Math.abs(beat.time - note.start) > tolerance) return false
    if (keep === 'beats') return true
    if (keep === 'downbeats') return beat.downbeat
    return strong.has(beat.time)
  })
}

function strongBeats(beats: Beat[]): Set<number> {
  const out = new Set<number>()
  let index = 0
  for (const beat of beats) {
    if (beat.downbeat) index = 0
    if (index === 0 || index === 2) out.add(beat.time)
    index++
  }
  return out
}

export function beatPeriod(beats: Beat[]): number {
  if (beats.length < 2) return 0.5
  const gaps = beats.slice(1).map((beat, i) => beat.time - beats[i]!.time).sort((a, b) => a - b)
  return gaps[Math.floor(gaps.length / 2)]!
}

/**
 * Re-grid the notes to `subdivision` steps per beat: every note start snaps to the new grid and keeps its pitch.
 * Notes that collide on the same step and pitch are merged.
 */
export function changeSubdivision(notes: Note[], beats: Beat[], subdivision: number): Note[] {
  const period = beatPeriod(beats)
  const step = period / subdivision
  const origin = beats[0]?.time ?? 0
  const seen = new Set<string>()
  const out: Note[] = []
  for (const note of [...notes].sort((a, b) => a.start - b.start)) {
    const start = origin + Math.round((note.start - origin) / step) * step
    const key = `${start.toFixed(3)}|${note.pitch}`
    if (seen.has(key)) continue
    seen.add(key)
    const length = Math.max(step * 0.9, Math.round((note.end - note.start) / step) * step)
    out.push({ ...note, start, end: start + length })
  }
  return out
}

/** Swing (delay of every second eighth, as a share of the eighth) and a global shift in beats. */
export function modifyRhythm(notes: Note[], beats: Beat[], swing: number, shiftBeats: number): Note[] {
  const period = beatPeriod(beats)
  const origin = beats[0]?.time ?? 0
  const eighth = period / 2
  return notes.map((note) => {
    const position = (note.start - origin) / eighth
    const offbeat = Math.round(position) % 2 === 1 && Math.abs(position - Math.round(position)) < 0.2
    const delay = (offbeat ? swing * eighth : 0) + shiftBeats * period
    return { ...note, start: note.start + delay, end: note.end + delay }
  })
}

/** Groups of notes that sound together (a chord), by onset. */
export function chordGroups(notes: Note[], tolerance = 0.04): Note[][] {
  const groups: Note[][] = []
  for (const note of [...notes].sort((a, b) => a.start - b.start || a.pitch - b.pitch)) {
    const last = groups.at(-1)
    if (last && Math.abs(last[0]!.start - note.start) <= tolerance) last.push(note)
    else groups.push([note])
  }
  return groups.map((group) => group.sort((a, b) => a.pitch - b.pitch))
}

/** Re-voice each chord: close (within an octave), open (alternate notes up an octave), drop2, shell (root, 3rd, 7th). */
export function revoice(notes: Note[], voicing: 'close' | 'open' | 'drop2' | 'shell'): Note[] {
  return chordGroups(notes).flatMap((group) => {
    if (group.length < 3) return group
    const bass = group[0]!.pitch
    if (voicing === 'close') return group.map((note) => ({ ...note, pitch: bass + ((note.pitch - bass) % 12) }))
    if (voicing === 'open') return group.map((note, i) => ({ ...note, pitch: clampPitch(note.pitch + (i % 2 === 1 ? 12 : 0)) }))
    if (voicing === 'drop2') {
      const second = group.length - 2
      return group.map((note, i) => ({ ...note, pitch: clampPitch(note.pitch - (i === second ? 12 : 0)) }))
    }
    return group.filter((_, i) => i === 0 || i === 1 || i === group.length - 1)
  })
}
