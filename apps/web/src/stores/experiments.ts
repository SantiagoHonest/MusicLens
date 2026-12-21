/**
 * Experiment engine (non-destructive). An experiment is a type + params stored by the API; the variant is built
 * in the browser (`planExperiment`) and only replaces what is heard. Undo/redo works on the params; reset
 * returns to the original sound; nothing here edits the song or its corrections.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import { planExperiment, type ExperimentPlan } from '@/studio/experiments/plan'
import type { ExperimentRecord } from '@/studio/types'
import { usePlayerStore } from './player'
import { useSongStore } from './song'
import { useStudioStore } from './studio'
import { useWorkspaceStore } from './workspace'

type Params = Record<string, unknown>
type Side = 'original' | 'variant'

/** What the mix looked like before the experiment, to put it back on reset. */
interface MixBefore { listening: 'original' | 'stems' | 'midi'; soloed: string[]; muted: string[] }

const HISTORY_LIMIT = 50

export const useExperimentsStore = defineStore('experiments', () => {
  const song = useSongStore()
  const player = usePlayerStore()
  const workspace = useWorkspaceStore()
  const studio = useStudioStore()

  const list = ref<ExperimentRecord[]>([])
  const current = ref<ExperimentRecord | null>(null)
  const params = ref<Params>({})
  const past = ref<Params[]>([])
  const future = ref<Params[]>([])
  const side = ref<Side>('original')
  const error = ref<string | null>(null)
  let before: MixBefore | null = null

  const type = computed(() => studio.catalog?.experiments.find((item) => item.id === current.value?.type) ?? null)
  const region = computed(() => workspace.selection ?? studio.focus ?? { start: 0, end: song.duration })
  const plan = computed<ExperimentPlan | null>(() => {
    if (!current.value) return null
    const prominence = [...song.tracks].filter((t) => t.key !== 'original').sort((a, b) => activeSeconds(b) - activeSeconds(a)).map((t) => t.key)
    return planExperiment(current.value.type, params.value, {
      tracks: song.tracks, notes: song.notes, beats: song.beats, region: region.value, prominence,
    })
  })
  const canUndo = computed(() => past.value.length > 0)
  const canRedo = computed(() => future.value.length > 0)

  /** Seconds a track sounds (its activity regions): a measured proxy for presence. */
  function activeSeconds(track: (typeof song.tracks)[number]): number {
    return track.activity.regions.reduce((sum, r) => sum + (r.end - r.start), 0)
  }

  async function load(projectId: string): Promise<void> {
    list.value = await api.get<ExperimentRecord[]>(`/projects/${projectId}/experiments`)
  }

  /** Open an experiment (from the API, a scene or the mentor). Nothing sounds until the user listens. */
  function open(record: ExperimentRecord): void {
    if (current.value && current.value.id !== record.id) reset()
    current.value = record
    params.value = { ...(record.config.params ?? {}) }
    past.value = []
    future.value = []
    side.value = 'original'
    const index = list.value.findIndex((item) => item.id === record.id)
    list.value = index >= 0 ? list.value.map((item) => (item.id === record.id ? record : item)) : [record, ...list.value]
  }

  async function create(projectId: string, experimentType: string, initial: Params, title?: string): Promise<void> {
    const record = await api.post<ExperimentRecord>(`/projects/${projectId}/experiments`, { type: experimentType, params: initial, title })
    open(record)
  }

  function setParams(next: Params): void {
    past.value = [...past.value, params.value].slice(-HISTORY_LIMIT)
    future.value = []
    params.value = next
    if (side.value === 'variant') applyVariant()
  }

  function undo(): void {
    const previous = past.value.at(-1)
    if (!previous) return
    future.value = [params.value, ...future.value]
    past.value = past.value.slice(0, -1)
    params.value = previous
    if (side.value === 'variant') applyVariant()
  }

  function redo(): void {
    const next = future.value[0]
    if (!next) return
    past.value = [...past.value, params.value]
    future.value = future.value.slice(1)
    params.value = next
    if (side.value === 'variant') applyVariant()
  }

  function rememberMix(): void {
    before ??= { listening: player.listening, soloed: [...player.soloed], muted: [...player.muted] }
  }

  /** Make the variant what is heard (prepared; playback stays in the user's hands). */
  function applyVariant(): void {
    const current = plan.value
    if (!current) return
    rememberMix()
    if (current.source === 'midi' && player.canUseMidi) player.listening = 'midi'
    else if (current.source === 'stems' && player.canUseStems) player.listening = 'stems'
    player.setNoteOverrides(current.overrides)
    player.soloKeys(current.solo)
    player.muted = new Set(current.mute)
    player.setFilter(current.filter)
    side.value = 'variant'
  }

  function applyOriginal(): void {
    player.setNoteOverrides(new Map())
    player.setFilter(null)
    if (before) {
      player.listening = before.listening
      player.soloKeys(before.soloed)
      player.muted = new Set(before.muted)
    }
    side.value = 'original'
  }

  function toggleSide(): void {
    if (side.value === 'original') applyVariant()
    else applyOriginal()
  }

  /** Back to the original sound and mix; the experiment stays open. */
  function reset(): void {
    applyOriginal()
    before = null
  }

  function close(): void {
    reset()
    current.value = null
  }

  async function save(observation?: string): Promise<void> {
    if (!current.value) return
    try {
      const state = observation ? { observation } : undefined
      current.value = await api.patch<ExperimentRecord>(`/experiments/${current.value.id}`, { params: params.value, saved: true, state })
      error.value = null
    } catch (failure) {
      error.value = (failure as Error).message
    }
  }

  return {
    list, current, params, side, error, type, region, plan, canUndo, canRedo,
    load, open, create, setParams, undo, redo, applyVariant, applyOriginal, toggleSide, reset, close, save,
  }
})
