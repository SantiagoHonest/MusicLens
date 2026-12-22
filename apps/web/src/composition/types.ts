/**
 * Contract of the `composition` analyzer (apps/api/musiclens_api/studio/composition.py). Analyzer payloads are not
 * part of the OpenAPI schema, so this file mirrors the Python dicts by hand: keep both in step.
 */

export type Certainty = 'native' | 'exact' | 'detected' | 'hypothesis' | 'confirmed'
export type Visibility = 'main' | 'secondary' | 'hidden'
export type MeterState = 'stable' | 'variable' | 'uncertain' | 'none'

export interface Span { start: number; end: number }

export interface Appearance extends Span { punctual: boolean }

export interface Representation {
  key: string
  label: string
  origin: 'native' | 'midi' | 'stem' | 'mix-transcription'
  scope: 'instrument' | 'mixed'
  role: 'primary' | 'alternative' | 'partial'
  separator: string | null
  notes: number
  hasAudio: boolean
  warnings: string[]
}

export interface Register { p10: number; p50: number; p90: number; min: number; max: number }

export interface FunctionEstimate { id: string; confidence?: 'alta' | 'media' | 'baja' | null; reasons?: string[]; source?: string }

export interface MusicalElement {
  id: string
  anchor: string
  name: string
  nameSource: 'native' | 'neutral' | 'user'
  certainty: Certainty
  provisional: boolean
  groupReasons: string[]
  isDrum: boolean
  family: string
  functions: FunctionEstimate[]
  representations: Representation[]
  audioKey: string | null
  audioKind: 'native' | 'stem' | 'rendered' | null
  notesKey: string | null
  register: Register | null
  instrumentCandidates: { name: string; models: string[]; agreement: number }[]
  instrumentConfirmed?: string
  identity?: 'confirmed' | 'uncertain' | 'rejected'
  appearances: Appearance[]
  visibility: Visibility
  visibilityReason: string | null
  colorIndex: number
  corrections?: number[]
  profile: { density: number[]; medianPitch: (number | null)[] }
}

export interface ElementRelation {
  elements: [string, string]
  type: 'contained-in-mixed' | 'possible-leakage' | 'unison-doubling' | 'octave-doubling' | 'shared-material'
  reasons: string[]
  /** Pairs of representation keys behind the relation. */
  representations: [string, string][]
  /** For containment: the element whose mixed source holds the other's notes. */
  container?: string
}

export interface CompositionalRegion extends Span {
  id: string
  letter: string | null
  variant: number
  name: string | null
  nameKind: 'interpretation' | null
  sections: string[]
  sectionLabels: string[]
  long: boolean
  elements: string[]
  changes: { added: string[]; removed: string[] }
}

export interface IdeaAppearance extends Span {
  index: number
  element: string
  kind: 'reference' | 'repetition' | 'transposition' | 'rhythmic-variant' | 'variant' | 'other-element'
  transposition: number
  similarity: number
  differences: { pitch?: boolean; rhythm?: boolean; register?: boolean; speedRatio?: number }
  detectedBy: string[]
  motifId: string
}

export interface MusicalIdea {
  id: string
  label: string
  intervals: number[]
  rhythm: number[]
  pitches: number[]
  reference: string
  motifIds: string[]
  elements: string[]
  appearances: IdeaAppearance[]
}

export interface MusicalEvent {
  id: string
  type: 'entry' | 'exit' | 'return' | 'accent' | 'region' | 'silence' | 'peak'
  time: number
  end?: number
  title: string
  significance: 'major' | 'minor'
  elements: string[]
  evidence: string[]
  regionId?: string
  absentFor?: number
}

export interface CompositionMap {
  duration: number
  meter: { state: MeterState; text: string; meterShare: number; tempo: number | null }
  axis: 'bars' | 'time'
  downbeats: number[]
  key: { label: string; ambiguous: boolean; candidates: { label: string; score: number }[] } | null
  windows: [number, number][]
  elements: MusicalElement[]
  relations: ElementRelation[]
  suggestions: { type: 'group'; elements: string[]; reasons: string[] }[]
  conflicts: { correctionId: number; kind: string; reason: string }[]
  absentSources: { key: string; label: string; presence: string | null }[]
  regions: CompositionalRegion[]
  sections: { id: string; label: string; start: number; end: number }[]
  ideas: MusicalIdea[]
  events: MusicalEvent[]
  energy: { windows: [number, number][]; values: (number | null)[]; note: string } | null
  limitations: string[]
}

/** Contract of the `composition-compare` analyzer. */
export type CompareStatus = 'stays' | 'transforms' | 'appears' | 'disappears' | 'returns' | 'undetermined'

export interface ElementComparison {
  element: string
  status: CompareStatus
  shareA: number
  shareB: number
  changes: { descriptor: 'density' | 'register' | 'pitch'; text: string }[]
  reason?: string
  measured?: string[]
}

export interface RegionComparisonData {
  a: Span
  b: Span
  elements: ElementComparison[]
  energy: { a: number | null; b: number | null }
  limitations: string[]
}

/** Contract of the `composition-vertical` analyzer. */
export interface VerticalElement {
  element: string
  activeShare: number
  notes: number
  register: { low: number; median: number; high: number; min: number; max: number } | null
  density: number | null
  polyphony: number | null
}

export interface VerticalPair {
  elements: [string, string]
  together: number
  turns: number
  register: { kind: 'separate' | 'adjacent' | 'shared'; overlap: number; text: string } | null
  motion: { motion: Record<string, { count: number; share: number; label: string }>; samples: number; rhythmicIndependence: number | null; crossings: number } | null
  sentence: string
}

export interface VerticalData {
  start: number
  end: number
  elements: VerticalElement[]
  pairs: VerticalPair[]
  figure: { element: string | null; text: string; kind: 'interpretation'; scores: { element: string; score: number; reasons: string[] }[] }
  limitations: string[]
}

/** Contract of the `composition-sound` analyzer. */
export interface SoundComparisonData {
  a: Span
  b: Span
  trackKey: string
  source: 'mix' | 'stem' | 'native'
  fallback: string | null
  status: 'changes' | 'no-measured-change' | 'undetermined'
  changes: { descriptor: string; text: string }[]
  verdict: string
  measurements: { a: Record<string, number | null>; b: Record<string, number | null> }
  measured: { a: Span; b: Span }
  limitations: string[]
}

/** Contract of the `composition-language` analyzer. */
export type Weighting = 'count' | 'duration' | 'accent' | 'phraseEnd'

export interface PitchClassViews {
  names: string[]
  count: number[]
  duration: number[]
  accent: number[]
  phraseEnd: number[]
  accentBasis: 'velocity' | 'length'
  notes: number
  phrases: number
}

export interface HarmonyBlock extends Span { label: string; unknown: boolean; chords: number }

export interface LanguageIdeaAppearance extends IdeaAppearance {
  notes: { pitch: number; start: number; end: number }[]
  notesFrom: string | null
  keepsShape: boolean
}

export interface LanguageData {
  start: number
  end: number
  element: string | null
  key: CompositionMap['key']
  territory: PitchClassViews | null
  byElement: { element: string; views: PitchClassViews | null }[]
  regionKeys: { region: string; label: string | null; ambiguous: boolean; candidates: { label: string; score: number }[] }[]
  harmony: HarmonyBlock[]
  ideas: (Omit<MusicalIdea, 'appearances'> & { appearances: LanguageIdeaAppearance[] })[]
  limitations: string[]
}
