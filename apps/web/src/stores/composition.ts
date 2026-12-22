/**
 * The semantic reading of the open song: elements, ideas, regions and events (analyzer `composition`).
 * Reloaded whenever the correction history moves, so element corrections show up at once.
 */
import { layerSpec } from '@/api/client'
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { fetchAnalysis } from '@/studio/useAnalysis'
import type { CompositionMap, MusicalElement } from '@/composition/types'
import { useSongStore } from './song'

export const useCompositionStore = defineStore('composition', () => {
  const song = useSongStore()
  const map = ref<CompositionMap | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const showSecondary = ref(false)
  let request = 0

  const elements = computed(() => map.value?.elements ?? [])
  const mainElements = computed(() => elements.value.filter((e) => e.visibility === 'main'))
  const visibleElements = computed(() =>
    elements.value.filter((e) => e.visibility === 'main' || (showSecondary.value && e.visibility === 'secondary')),
  )
  const hiddenCount = computed(() => elements.value.length - visibleElements.value.length)
  const regions = computed(() => map.value?.regions ?? [])
  const ideas = computed(() => map.value?.ideas ?? [])
  const events = computed(() => map.value?.events ?? [])

  function element(id: string | null | undefined): MusicalElement | null {
    return elements.value.find((e) => e.id === id) ?? null
  }

  function region(id: string | null | undefined) {
    return regions.value.find((r) => r.id === id) ?? null
  }

  function regionAt(time: number) {
    return regions.value.find((r) => r.start <= time && time < r.end) ?? regions.value.at(-1) ?? null
  }

  /** The element that owns a technical track (stem or transcription), for links from the lab. */
  function elementOfTrack(trackKey: string): MusicalElement | null {
    return elements.value.find((e) => e.representations.some((r) => r.key === trackKey)) ?? null
  }

  async function load(): Promise<void> {
    // The reading derives from a finished run: while the first analysis runs there is nothing to read yet.
    const current = ++request
    if (!song.id || !song.loadedRun) {
      loading.value = false
      error.value = null
      map.value = null
      return
    }
    loading.value = true
    error.value = null
    try {
      const envelope = await fetchAnalysis<CompositionMap>(song.id, 'composition', {}, song.history.active, song.loadedRun)
      if (current === request) map.value = envelope.data
    } catch (failure) {
      if (current === request) error.value = (failure as Error).message
    } finally {
      if (current === request) loading.value = false
    }
  }

  // --- Corrections: each one is an overlay entry, undoable from the history ----------------------

  function ref_(element: MusicalElement) {
    return { anchor: element.anchor, keys: element.representations.map((r) => r.key) }
  }

  const rename = (element: MusicalElement, name: string) => song.correct('element.rename', { ref: ref_(element), name })
  const setVisibility = (element: MusicalElement, visibility: 'main' | 'secondary' | 'hidden') =>
    song.correct('element.visibility', { ref: ref_(element), visibility })
  const confirmIdentity = (element: MusicalElement, identity: 'confirmed' | 'uncertain' | 'rejected') =>
    song.correct('element.confirm', { ref: ref_(element), identity })
  const setFunctions = (element: MusicalElement, functions: string[]) =>
    song.correct('element.function', { ref: ref_(element), functions })
  const split = (key: string) => song.correct('element.split', { key })
  const group = (elementsToJoin: MusicalElement[]) =>
    song.correct('element.group', { keys: elementsToJoin.flatMap((e) => e.representations.map((r) => r.key)) })

  function reset(): void {
    request++
    map.value = null
    error.value = null
    showSecondary.value = false
  }

  watch(() => [song.id, layerSpec.value, song.loadedRun, song.history.active], load)

  return {
    map, loading, error, showSecondary, elements, mainElements, visibleElements, hiddenCount, regions, ideas, events,
    element, region, regionAt, elementOfTrack, load, reset, rename, setVisibility, confirmIdentity, setFunctions, split,
    group,
  }
})
