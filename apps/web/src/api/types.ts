/** Short names for the contracts generated from OpenAPI. Run `make types` after changing the API. */
import type { components } from './schema'

type Schemas = components['schemas']

export type Project = Schemas['ProjectOut']
export type Job = Schemas['JobOut']
export type Identity = Schemas['IdentityOut']
export type ResearchSession = Schemas['SessionOut']
export type Hypothesis = Schemas['HypothesisOut']
export type Investigation = Schemas['InvestigationOut']

/** One line of the session list: enough to choose one, not the whole session. */
export interface SessionSummary {
  id: string
  projectId: string | null
  title: string
  status: ResearchSession['status']
  learningGoal: string
  expected: Record<string, unknown>
  updatedAt: string
}
export type IdentityPatch = Schemas['IdentityPatch']
export type Track = Schemas['TrackOut']
export type Note = Schemas['NoteOut']
export type Beat = Schemas['BeatOut']
export type BeatMap = Schemas['BeatMapOut']
export type Chord = Schemas['ChordOut']
export type Harmony = Schemas['HarmonyOut']
export type Section = Schemas['SectionOut']
export type SongEvent = Schemas['EventOut']
export type Motif = Schemas['MotifOut']
export type Features = Schemas['FeaturesOut']
export type Rhythm = Schemas['RhythmOut']
export type RegionFacts = Schemas['RegionFactsOut']
export type Comparison = Schemas['CompareOut']
export type CompareItem = Schemas['CompareItemOut']
export type Annotation = Schemas['AnnotationOut']
export type Exercise = Schemas['ExerciseOut']
export type Capabilities = Schemas['CapabilitiesOut']
export type AppState = Schemas['AppStateOut']
export type CorrectionState = Schemas['CorrectionState']
export type Role = Schemas['RoleOut']['role']
export type Profile = 'light' | 'standard' | 'deep'
export type Technique = Schemas['ExerciseRequest']['technique']

export interface Range { start: number; end: number }

export interface Peaks {
  sampleRate: number
  levels: { samplesPerPeak: number; data: number[] }[]
}

export interface MentorModel { name: string; sizeBytes: number; tools: boolean; parameters: string | null }
export interface MentorStatus { running: boolean; models: MentorModel[]; url: string }
export interface MentorSession { id: string; projectId: string; title: string; createdAt: string }
export interface ToolUse { name: string; arguments: Record<string, unknown>; ok: boolean }
export interface MentorMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  details: { model?: string; tools?: ToolUse[]; interrupted?: boolean }
}
export interface Preferences {
  mentorModel: string | null
  mcpEnabled: boolean
  defaultProfile: Profile
  mentorEnabled?: boolean
  connectMentorPlayback?: boolean
}

export interface NoteMetrics {
  precision: number
  recall: number
  f1: number
  reference: number
  estimated: number
  offsetAccuracy: number | null
  meanOnsetDeviationMs: number | null
}
export interface ReferenceTrack { key: string; name: string; notes: number; isDrum: boolean }
export interface ReferenceEvaluation { referenceTracks: ReferenceTrack[]; results: Record<string, NoteMetrics> }

export interface ManifestModel {
  model: string
  name: string
  version: string
  stage: string
  device?: string
  seconds?: number
  peakRssMb?: number
  cached: boolean
  warnings: string[]
  limitations: string[]
}
export interface Manifest {
  run: { id: string; profile: string; status: string } | null
  stages?: Project['stages']
  models?: ManifestModel[]
  audio?: { original?: { codec: string; sampleRate: number; channelLayout: string } } | null
  separation?: { reconstructionResidualDb: Record<string, number> } | null
}

/** A command sent by the mentor or an MCP client to this window. */
export type UiCommand =
  | { id: string; action: 'highlight' | 'loop'; arguments: Range }
  | { id: string; action: 'solo'; arguments: { trackKeys: string[] } }
  | { id: string; action: 'seek'; arguments: { time: number } }
