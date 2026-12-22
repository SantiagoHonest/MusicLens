/**
 * Load a derived analysis (POST /projects/{id}/analyses/{analyzer}) for a lab. The result is cached in memory per
 * project, analyzer, parameters and correction state, so switching panes does not recompute; the server caches too.
 */
import { computed, ref, watch, type Ref } from 'vue'
import { api, ApiError, layerSpec } from '@/api/client'
import { useSongStore } from '@/stores/song'
import type { AnalysisEnvelope } from './types'

/**
 * Messages of analyses the song cannot support yet (for example "needs two layers"). They are expected states, not
 * failures, so labs show them as a plain note without a retry button.
 */
const unmetRequirements = new Set<string>()

export function isUnmetRequirement(message: string | null | undefined): boolean {
  return !!message && unmetRequirements.has(message)
}

const memory = new Map<string, Promise<AnalysisEnvelope>>()
const MEMORY_LIMIT = 60

function remember(key: string, request: Promise<AnalysisEnvelope>, persist = true): Promise<AnalysisEnvelope> {
  if (persist && memory.size >= MEMORY_LIMIT) memory.delete(memory.keys().next().value as string)
  if (persist) memory.set(key, request)
  request.catch((failure) => {
    if (persist) memory.delete(key) // a failed request must be retried, not served again
    if (failure instanceof ApiError && failure.status === 422) unmetRequirements.add(failure.message)
  })
  return request
}

export function fetchAnalysis<T>(projectId: string, analyzer: string, params: Record<string, unknown>, version = 0, run: string | null = null): Promise<AnalysisEnvelope<T>> {
  const clean = Object.fromEntries(Object.entries(params).filter(([, value]) => value !== undefined && value !== null))
  const key = `${run}|${layerSpec.value}|${projectId}|${analyzer}|${JSON.stringify(clean)}|${version}`
  const fetch = () => api.post<AnalysisEnvelope>(`/projects/${projectId}/analyses/${analyzer}`, { params: clean })
  const cached = run ? memory.get(key) ?? remember(key, fetch()) : remember(key, fetch(), false)
  return cached as Promise<AnalysisEnvelope<T>>
}

/** `enabled` lets a caller wait until its parameters are complete instead of sending a request that must fail. */
export function useAnalysis<T>(analyzer: string, params: Ref<Record<string, unknown>> = ref({}), enabled: Ref<boolean> = ref(true)) {
  const song = useSongStore()
  const envelope = ref<AnalysisEnvelope<T> | null>(null) as Ref<AnalysisEnvelope<T> | null>
  const loading = ref(false)
  const error = ref<string | null>(null)
  let request = 0

  const data = computed(() => envelope.value?.data ?? null)
  const findings = computed(() => envelope.value?.findings ?? [])
  const limitations = computed(() => envelope.value?.limitations ?? [])

  async function load(): Promise<void> {
    if (!song.id || !enabled.value) return
    const current = ++request
    loading.value = true
    error.value = null
    try {
      const result = await fetchAnalysis<T>(song.id, analyzer, params.value, song.history.active, song.loadedRun)
      if (current === request) envelope.value = result
    } catch (failure) {
      if (current === request) error.value = (failure as Error).message
    } finally {
      if (current === request) loading.value = false
    }
  }

  // Params are a small flat object rebuilt by the caller's computed: comparing its JSON avoids a deep watcher.
  watch(() => [song.id, song.loadedRun, layerSpec.value, song.history.active, JSON.stringify(params.value), enabled.value], load, { immediate: true })

  return { envelope, data, findings, limitations, loading, error, reload: load }
}
