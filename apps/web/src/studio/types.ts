/**
 * Studio contracts. They mirror apps/api/musiclens_api/studio (catalog.py, presentation.py, store.py).
 * Those endpoints return plain dicts, so the types are written here and checked by the API tests.
 */
import type { Range } from '@/api/types'
import type { Family } from '@/utils/music'

export type ParamRule =
  | { type: 'bool'; default?: boolean }
  | { type: 'int' | 'number'; min?: number; max?: number; default?: number }
  | { type: 'enum'; options: string[]; default?: string }
  | { type: 'enum-list'; options: string[] }
  | { type: 'string'; max?: number }
  | { type: 'trackKeys' | 'voiceIds' | 'regions'; max?: number }

export type ParamSchema = Record<string, ParamRule>

export interface VisualizationSpec {
  id: string
  title: string
  label: string
  description: string
  dimensions: string[]
  analyzers: string[]
  modes: string[]
  params: ParamSchema
  actions: string[]
  comparison: boolean
  playback: boolean
  export: boolean
  /** 'native': only for projects made in SynthMate. */
  requires?: 'native'
}

export type Split = 'single' | 'horizontal' | 'vertical'

export interface WorkspaceSpec {
  id: string
  label: string
  kind: 'mode' | 'tool' | 'live' | 'listen'
  split: Split
  panes: string[]
  left: string
}

export interface ExperimentTypeSpec {
  id: string
  label: string
  sources: Source[]
  targets: string
  params: ParamSchema
  /** Native experiments (built and played by SynthMate on a copy). */
  changeKind?: string
  hypothesis?: string
  variables?: string[]
}

export interface AnalyzerSpec {
  id: string
  dimension: string
  question: string
  kind: 'studio' | 'pipeline'
  inputs: string[]
  dependencies: string[]
  algorithm: string
  parameters: Record<string, string>
  outputs: string[]
  limitations: string[]
  visualizations: string[]
  version: string
}

export interface FunctionSpec { id: string; label: string; family: Family; description: string }

export interface Catalog {
  version: string
  visualizations: VisualizationSpec[]
  workspaces: WorkspaceSpec[]
  panels: Record<string, string>
  splits: Split[]
  experiments: ExperimentTypeSpec[]
  playback: { sources: Record<Source, string>; rates: number[]; filters: string[]; autoplay: string }
  analyzers: AnalyzerSpec[]
  taxonomy: { families: { id: Family; label: string }[]; functions: FunctionSpec[]; note: string }
}

export type Source = 'original' | 'stems' | 'midi' | 'synthmate'
export type EvidenceKind = 'measurement' | 'detection' | 'inference' | 'interpretation' | 'correction'
export type Confidence = 'alta' | 'media' | 'baja'

export interface Finding {
  id: string
  kind: EvidenceKind
  title: string
  body: string
  start?: number
  end?: number
  elements?: string[]
  evidence?: Record<string, unknown>
  confidence?: Confidence
  source?: string
  method?: string
  version?: string
  limitations?: string[]
}

export interface AnalysisEnvelope<T = Record<string, unknown>> {
  analyzer: string
  dimension: string
  question: string
  version: string
  params: Record<string, unknown>
  runId: string
  computedAt: string
  data: T
  findings: Finding[]
  limitations: string[]
  cached: boolean
}

// --- Presentations -------------------------------------------------------------------------

export interface FilterSpec { type: 'lowpass' | 'highpass' | 'bandpass'; frequency: number; q?: number }

export interface ListenStep {
  label: string
  region?: Range | null
  source?: Source | null
  solo?: string[]
  mute?: string[]
  voices?: string[]
  filter?: FilterSpec | null
  repeat?: number
  rate?: number
}

export interface Highlight {
  start: number
  end: number
  trackKeys?: string[]
  voiceIds?: string[]
  label?: string | null
  tone?: 'focus' | 'compare' | 'warning'
}

export interface SceneAnnotation { start: number; end?: number | null; trackKey?: string | null; text: string }

export interface PaneState { visualization: string; mode?: string | null; params?: Record<string, unknown> }

export interface Explanation { text: string; kind: 'fact' | 'hypothesis' | 'interpretation'; evidenceIds?: string[] }

export interface SceneAction { label: string; action: string; args?: Record<string, unknown> }

export interface SceneView {
  intent?: 'composition' | 'voices' | 'language'
  depth?: number
  elementIds?: string[]
  regionId?: string | null
  compare?: [string, string] | null
  ideaId?: string | null
  layers?: ('structure' | 'ideas' | 'energy' | 'density' | 'register' | 'events' | 'harmony')[]
}

export interface Presentation {
  interactive?: import('./interactive').Interactive | null
  version?: '1'
  id?: string | null
  projectId: string
  title: string
  objective?: string
  evidenceIds?: string[]
  region?: Range | null
  workspace?: string | null
  split?: Split | null
  panes?: PaneState[]
  selection?: { trackKeys?: string[]; voiceIds?: string[]; motifId?: string | null; chordId?: string | null }
  highlights?: Highlight[]
  dimOthers?: boolean
  annotations?: SceneAnnotation[]
  mix?: { source?: Source | null; solo?: string[]; mute?: string[]; gains?: Record<string, number>;
          voices?: string[]; filter?: FilterSpec | null } | null
  loop?: boolean
  sequence?: ListenStep[]
  experiment?: { type: string; params?: Record<string, unknown>; title?: string | null } | null
  questions?: string[]
  explanations?: Explanation[]
  actions?: SceneAction[]
  inspector?: 'element' | 'relationships' | 'evidence' | 'explanations' | 'learning' | null
  /** Show the scene on the semantic views (map, Voces, Lenguaje) instead of a lab workspace. */
  view?: SceneView | null
}

export interface StoredPresentation {
  id: string
  projectId: string
  title: string
  author: string
  saved: boolean
  presentedAt: string | null
  createdAt: string
  presentation: Presentation
}

// --- Experiments, learning, notebook ---------------------------------------------------------

export interface ExperimentRecord {
  id: string
  projectId: string
  type: string
  title: string
  config: { params: Record<string, unknown>; state?: Record<string, unknown> }
  saved: boolean
  author: string
  createdAt: string
  updatedAt: string
}

export type Phase = 'question' | 'observation' | 'listening' | 'dismantle' | 'explanation' | 'visualization'
  | 'comparison' | 'experiment' | 'reconstruction' | 'transfer'

export interface LearningStep {
  index: number
  phase: Phase
  title: string
  prompt: string
  completion: 'viewed' | 'listened' | 'answered' | 'experimented'
  done: boolean
  answer: string | null
  pathId: string | null
  presentation: Presentation
  /** Tour stop, deeper paths, hidden explanations, recognition exercise and data adaptation. */
  stop?: { number: number; label: string } | null
  related?: string[]
  reveal?: boolean
  recognition?: Recognition | null
  skipped?: string | null
  adapted?: string[]
}

export interface Recognition {
  question: string
  options: { id: string; label: string; supported: boolean }[]
  evidence: string
}

export interface LearningSessionRecord {
  id: string
  projectId: string
  pathId: string | null
  title: string
  objective: string
  steps: LearningStep[]
  current: number
  status: 'active' | 'finished'
  summary: string | null
  author: string
  createdAt: string
  updatedAt: string
}

export interface LearningPath {
  id: string
  letter: string
  title: string
  objective: string
  concepts: string[]
  analyzers: string[]
  criteria: string
  requires?: string | null
  kind?: 'path' | 'tour' | 'short'
  minutes?: number | null
  steps: { phase: Phase; title: string; prompt: string; stop?: { number: number; label: string } | null }[]
}

export interface NotebookEntry {
  id: string
  projectId: string
  kind: EvidenceKind
  dimension: string | null
  title: string
  body: string
  concept: string | null
  application: string | null
  start: number | null
  end: number | null
  elements: string[]
  evidence: Record<string, unknown>
  confidence: Confidence | null
  visualization: string | null
  presentationId: string | null
  experimentId: string | null
  learningSessionId: string | null
  author: string
  createdAt: string
}

// --- Interface bus -----------------------------------------------------------------------------

export interface UiCommand {
  id: string
  version: number
  projectId: string
  action: string
  arguments: Record<string, unknown>
  expiresAt: number
}

export interface CommandOutcome {
  ok: boolean
  status?: 'applied' | 'failed' | 'expired' | 'cancelled' | 'prepared'
  reason?: string
  applied?: Record<string, unknown>
}
