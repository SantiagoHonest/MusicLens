/** Types of the pedagogical layer: techniques, Composition Insights, Story and Relationships (mirror the API). */
import type { ListenStep } from './types'

export type Provenance =
  | 'native-configured' | 'native-performed' | 'native-rendered' | 'audio-measured' | 'audio-inferred'
  | 'symbolic-inferred' | 'manual-correction' | 'pedagogical-interpretation'

export interface Perspective { id: string; label: string; question: string; scales: string[]; visualizations: string[] }

export interface Technique {
  id: string
  version: string
  concept: string
  perspectives: string[]
  dimension: string
  question: string
  method: string
  counterexamples: string[]
  limits: string[]
  listening: string
  questions: string[]
  transfer: string
  requires: string[]
  tags: string[]
}

export interface TechniqueCatalog { version: string; perspectives: Perspective[]; techniques: Technique[] }

export interface InsightFact { text: string; provenance: Provenance; kind: string; value?: unknown; unit?: string | null }

export interface InsightFeedback { status: 'confirmed' | 'rejected' | 'unsure' | null; title: string | null; note: string | null }

export interface Insight {
  id: string
  techniqueId: string
  concept: string
  perspectives: string[]
  dimension: string
  status: 'insight' | 'question'
  title: string
  summary: string
  explanation: string
  question: string
  start: number
  end: number
  change: string
  changed: 'audio' | 'configuration' | 'interpretation'
  elements: { tracks: string[]; voices: string[]; motifs: string[]; chords: string[]; sections: string[] }
  facts: InsightFact[]
  hypotheses: string[]
  uncertainty: string
  limits: string[]
  listen: ListenStep[]
  visualization: { visualization: string; mode?: string | null; params?: Record<string, unknown> }
  experiment: { type: string; params?: Record<string, unknown> } | null
  transfer: string
  priority: number
  feedback: InsightFeedback | null
}

export interface InsightList {
  runId: string
  insights: Insight[]
  skipped: { techniqueId: string; reason: string }[]
  notFound: string[]
  limitations: string[]
}

export interface StoryEvent {
  id: string
  type: string
  time: number
  end: number | null
  scale: 'macro' | 'meso' | 'micro'
  change: string
  title: string
  dimensions: string[]
  tracks: string[]
  provenance: Provenance
  insightId: string | null
}

export interface StorySection {
  id: string
  label: string
  start: number
  end: number
  layers: string[]
  layerLabels: string[]
  chords: string[]
  returnsTo: number[]
  changes: { added: string[]; removed: string[]; modified: string[]; text: string[] }
}

export interface StoryData {
  duration: number
  events: StoryEvent[]
  sections: StorySection[]
  answers: { stays: string[]; appears: string[]; leaves: string[]; sectionReturns: number; newSections: number }
}

export interface Register { low: number; high: number; median: number }

export interface RelationshipPair {
  tracks: [string, string]
  activity: { overlap: number; alternation: number; complementarity: number } | null
  register: { a: Register | null; b: Register | null; separation: number | null; rangeShare: number | null } | null
  attacks: { coincidence: number | null; countA: number; countB: number } | null
  functions: Record<string, string[]>
  timeline: ('J' | 'A' | 'B' | '·')[]
  examples: { code: 'J' | 'A' | 'B'; start: number; end: number }[]
  sentences: string[]
}

export interface RelationshipsData {
  start: number
  end: number
  tracks: { key: string; label: string; family: string; functions: string[]; register: Register | null; hasAudio: boolean; attacks: number }[]
  windows: [number, number][]
  pairs: RelationshipPair[]
}
