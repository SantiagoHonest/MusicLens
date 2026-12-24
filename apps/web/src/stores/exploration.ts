/**
 * Exploration context: where the user is (intent, depth, selection, zoom, layers) and the one temporary
 * snapshot that «Volver al contexto anterior» restores.
 *
 * - Navigation state is light and serialisable: it travels in the URL query, so Back works and a link reopens it.
 *   Selection changes replace the history entry; intent and depth changes push a new one. The playhead never does.
 * - A temporary exploration (focused listening, a scene, investigating a cue) saves the mix, position, playback,
 *   navigation and studio layout once. Nested explorations keep the first snapshot, so returning always goes back
 *   to where the user was before exploring. Corrections are never part of it, so restoring never undoes them.
 */
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import type { FilterSpec } from '@/studio/types'
import type { Span } from '@/composition/types'
import { usePlayerStore, type Listening } from './player'
import { useStudioStore, type StudioSnapshot } from './studio'

export type Intent = 'composition' | 'voices' | 'language' | 'learn' | 'lab'
export type Depth = 1 | 2 | 3 | 4 | 5
export type MapLayer = 'structure' | 'ideas' | 'energy' | 'density' | 'register' | 'events' | 'harmony'

export const INTENTS: Intent[] = ['composition', 'voices', 'language', 'learn', 'lab']
/** Semantic views: docked transport, simple header and no study panel by default. */
const OVERVIEW_INTENTS: Intent[] = ['composition', 'voices', 'language']
const DEFAULT_LAYERS: MapLayer[] = ['structure', 'energy']
const LAYERS_KEY = 'musiclens.mapLayers.simple'

export interface NavigationState {
  intent: Intent
  depth: Depth
  elementId: string | null
  regionId: string | null
  ideaId: string | null
  appearance: number | null
  compare: [string, string] | null
}

interface MixState {
  listening: Listening
  soloed: string[]
  muted: string[]
  levels: Record<string, number>
  rate: number
  loop: Span | null
  loopEnabled: boolean
  filter: FilterSpec | null
}

export interface TemporarySnapshot {
  label: string
  kind: 'listen' | 'scene' | 'investigate'
  mix: MixState
  position: number
  wasPlaying: boolean
  navigation: NavigationState
  layers: MapLayer[]
  view: Span | null
  studio: StudioSnapshot
}

function readLayers(): Set<MapLayer> {
  try {
    const stored = JSON.parse(localStorage.getItem(LAYERS_KEY) ?? 'null') as MapLayer[] | null
    return new Set(stored ?? DEFAULT_LAYERS)
  } catch {
    return new Set(DEFAULT_LAYERS)
  }
}

export const useExplorationStore = defineStore('exploration', () => {
  const player = usePlayerStore()
  const studio = useStudioStore()

  const intent = ref<Intent>('composition')
  const isOverview = computed(() => OVERVIEW_INTENTS.includes(intent.value))
  const depth = ref<Depth>(1)
  const elementId = ref<string | null>(null)
  const regionId = ref<string | null>(null)
  const ideaId = ref<string | null>(null)
  const appearance = ref<number | null>(null)
  const compare = ref<[string, string] | null>(null)
  const layers = ref<Set<MapLayer>>(readLayers())
  /** Visible time range of the map (zoom); null shows the whole piece. */
  const view = ref<Span | null>(null)
  const temporary = ref<TemporarySnapshot | null>(null)
  /** Elements a scene or the mentor brings forward on the map; the rest is dimmed. */
  const emphasis = ref<string[] | null>(null)
  /** Focused listening that plays a span once stops at its end. */
  const onceUntil = ref<number | null>(null)

  const navigation = computed<NavigationState>(() => ({
    intent: intent.value, depth: depth.value, elementId: elementId.value, regionId: regionId.value,
    ideaId: ideaId.value, appearance: appearance.value, compare: compare.value,
  }))

  function applyNavigation(state: Partial<NavigationState>): void {
    if (state.intent !== undefined) intent.value = state.intent
    if (state.depth !== undefined) depth.value = state.depth
    if (state.elementId !== undefined) elementId.value = state.elementId
    if (state.regionId !== undefined) regionId.value = state.regionId
    if (state.ideaId !== undefined) ideaId.value = state.ideaId
    if (state.appearance !== undefined) appearance.value = state.appearance
    if (state.compare !== undefined) compare.value = state.compare
  }

  // --- Selection helpers (they never touch playback) ----------------------------------------------

  function selectElement(id: string | null, appearanceIndex: number | null = null): void {
    applyNavigation({ elementId: id, appearance: appearanceIndex, ideaId: null, compare: null,
                      depth: id ? Math.max(depth.value, 1) as Depth : 1 })
  }

  function selectRegion(id: string | null): void {
    applyNavigation({ regionId: id, compare: null })
  }

  function selectIdea(id: string | null): void {
    applyNavigation({ ideaId: id, elementId: null, compare: null })
  }

  function startCompare(a: string, b: string): void {
    applyNavigation({ compare: [a, b], elementId: null, ideaId: null })
  }

  function clearSelection(): void {
    emphasis.value = null
    applyNavigation({ elementId: null, regionId: null, ideaId: null, appearance: null, compare: null, depth: 1 })
  }

  /** Change of intent from the navigation. Learning shows the companion; the lab keeps its last workspace. */
  function openIntent(next: Intent): void {
    intent.value = next
    if (next === 'learn') studio.openWorkspace('listen')
    else if (next === 'lab' && studio.workspaceId === 'listen') studio.openWorkspace('arrangement')
  }

  function goDepth(next: Depth): void {
    depth.value = next
  }

  function toggleLayer(layer: MapLayer): void {
    const next = new Set(layers.value)
    if (next.has(layer)) next.delete(layer)
    else next.add(layer)
    layers.value = next
    localStorage.setItem(LAYERS_KEY, JSON.stringify([...next]))
  }

  function resetLayers(): void {
    layers.value = new Set(DEFAULT_LAYERS)
    localStorage.removeItem(LAYERS_KEY)
  }

  function setLayers(next: MapLayer[]): void {
    layers.value = new Set(next)
  }

  // --- Temporary exploration ----------------------------------------------------------------------

  function captureMix(): MixState {
    return {
      listening: player.listening, soloed: [...player.soloed], muted: [...player.muted], levels: { ...player.levels },
      rate: player.rate, loop: player.loop ? { ...player.loop } : null, loopEnabled: player.loopEnabled,
      filter: player.filter ? { ...player.filter } : null,
    }
  }

  /** Save the context before a temporary change. A second call keeps the first snapshot. */
  function begin(label: string, kind: TemporarySnapshot['kind']): void {
    if (temporary.value) {
      temporary.value = { ...temporary.value, label }
      return
    }
    temporary.value = {
      label, kind, mix: captureMix(), position: player.position, wasPlaying: player.playing,
      navigation: JSON.parse(JSON.stringify(navigation.value)), layers: [...layers.value],
      view: view.value ? { ...view.value } : null, studio: studio.snapshot(),
    }
  }

  /** Put back what the exploration changed. `resume` continues playing if the user was listening before. */
  async function restore(options: { resume?: boolean; navigation?: boolean } = {}): Promise<boolean> {
    const saved = temporary.value
    if (!saved) return false
    temporary.value = null
    onceUntil.value = null
    emphasis.value = null
    player.pause()
    player.listening = saved.mix.listening
    player.soloKeys(saved.mix.soloed)
    player.muted = new Set(saved.mix.muted)
    player.levels = saved.mix.levels
    player.setFilter(saved.mix.filter)
    if (player.rate !== saved.mix.rate) await player.setRate(saved.mix.rate)
    await player.setLoop(saved.mix.loop)
    if (player.loopEnabled !== saved.mix.loopEnabled) await player.toggleLoop()
    // Studio first: its workspace change moves the intent, then the saved navigation puts the right one back.
    studio.applySnapshot(saved.studio)
    if (options.navigation !== false) {
      applyNavigation(saved.navigation)
      layers.value = new Set(saved.layers)
      view.value = saved.view
    }
    await player.seek(saved.position)
    if (options.resume !== false && saved.wasPlaying) await player.play(saved.position)
    return true
  }

  /** Keep what the exploration changed and forget the snapshot. */
  function keep(): void {
    temporary.value = null
  }

  function reset(): void {
    applyNavigation({ intent: 'composition', depth: 1, elementId: null, regionId: null, ideaId: null, appearance: null,
                      compare: null })
    view.value = null
    temporary.value = null
    onceUntil.value = null
  }

  // A workspace opened from anywhere (scene, mentor, manual, evidence links) must be visible: the intent follows.
  // While a project opens (projectId is null) its saved workspace is restored: that must not leave «Composición».
  watch(() => studio.workspaceId, (id) => {
    if (!studio.projectId) return
    if (id === 'listen') intent.value = 'learn'
    else if (intent.value !== 'lab') intent.value = 'lab'
  }, { flush: 'sync' })

  // A "listen once" stops at the end of its span; the snapshot stays so the user can go back.
  watch(() => player.position, (position) => {
    if (onceUntil.value !== null && player.playing && position >= onceUntil.value) {
      onceUntil.value = null
      player.pause()
    }
  })

  return {
    intent, isOverview, depth, elementId, regionId, ideaId, appearance, compare, layers, view, temporary, emphasis, onceUntil, navigation,
    applyNavigation, openIntent, selectElement, selectRegion, selectIdea, startCompare, clearSelection, goDepth, toggleLayer, resetLayers,
    setLayers, begin, restore, keep, reset,
  }
})
