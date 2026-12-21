import type { Role, Track } from '@/api/types'

const PITCH_NAMES = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']

export const ROLES: Role[] = ['base', 'colchon', 'pulso', 'melodia', 'destellos', 'tension', 'teclas', 'ritmo']

/** Scientific pitch name: MIDI 60 is C4. */
export function pitchName(pitch: number): string {
  return `${PITCH_NAMES[pitch % 12]}${Math.floor(pitch / 12) - 1}`
}

export function isBlackKey(pitch: number): boolean {
  return [1, 3, 6, 8, 10].includes(pitch % 12)
}

export function mainRole(track: Track): Role | null {
  return track.roles[0]?.role ?? null
}

export function roleColor(role: Role | null): string {
  return `var(--role-${role ?? 'none'})`
}

export type Family = Track['family']

export const FAMILIES: Family[] = [
  'bass', 'harmony', 'pulse', 'melody', 'counterpoint', 'percussion', 'texture', 'voice', 'unclassified',
]

export function familyColor(family: Family | null | undefined): string {
  return `var(--family-${family ?? 'unclassified'})`
}

/** The user's colour for this track, otherwise the colour of its family. */
export function trackColor(track: Pick<Track, 'family' | 'color'>): string {
  return track.color ?? familyColor(track.family)
}

/** Chord labels use flats and sharps as ASCII; show the musical signs. */
export function prettyChord(label: string): string {
  return label === 'N' ? '—' : label.replace(/([A-G])b/g, '$1♭').replace(/([A-G])#/g, '$1♯')
}
