/** Shapes returned by the native analyzers (musiclens_engine/native_analysis.py). Every native value is a Fact. */
export interface Fact<T> { value: T; provenance: string }

export interface Register { low: number; high: number; label: string }

export interface NativeLayer {
  layerId: string
  name: string
  type: string | null
  configuredFunction: Fact<string | null>
  configuredDescription: string | null
  estimatedFunctions: Fact<{ role: string; score?: number }[]>
  configuredRegister: Fact<Register | null>
  effectiveRegister: Fact<Register | null>
  playedRegister: Fact<Register | null>
  presence: Fact<number>
  notesPerBar: Fact<number>
  mix: Fact<{ volume?: number; pan?: number; mute?: boolean; solo?: boolean }>
  loops: number
  state: string | null
}

export interface NativeScene {
  sceneId: string
  name: string
  order: number | null
  activeLayers: Fact<string[]>
  entering: string[]
  leaving: string[]
  durationBars: Fact<number | null>
  repeats: number | null
  bpm: number | null
  timesPlayed: Fact<number>
  unsaved: boolean
}

export interface NativeLoop {
  loopId: string
  name: string
  layerId: string
  kind: string
  madeBy: string | null
  lengthBeats: Fact<number>
  notes: Fact<number>
  added: number
  removed: number
  overdubs: Fact<number>
  transformations: Fact<string[]>
  variations: number
  appearances: Fact<number>
  secondsHeard: number
  scenes: string[]
  liveEvents: number
}

export interface PatchParameter {
  id: string
  label: string
  value: number
  unitValue: number | null
  unit: string | null
  default: number | null
  changedFromDefault: boolean
  provenance: string
}
