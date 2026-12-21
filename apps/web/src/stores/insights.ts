/**
 * Composition Insights of the open project, with the user's feedback, and the technique registry.
 * Shared by the Discoveries lab, the guided tour, the notebook and the Listening Companion.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Insight, InsightFeedback, InsightList, Technique, TechniqueCatalog } from '@/studio/pedagogy'
import type { NotebookEntry } from '@/studio/types'
import { useNotebookStore } from './notebook'

export const useInsightsStore = defineStore('insights', () => {
  const notebook = useNotebookStore()

  const projectId = ref<string | null>(null)
  const result = ref<InsightList | null>(null)
  const catalog = ref<TechniqueCatalog | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const showRejected = ref(false)
  let loadedKey = ''
  let request = 0

  const insights = computed<Insight[]>(() => result.value?.insights ?? [])
  const rejectedCount = computed(() => insights.value.filter((item) => item.feedback?.status === 'rejected').length)
  const visible = computed(() =>
    showRejected.value ? insights.value : insights.value.filter((item) => item.feedback?.status !== 'rejected'),
  )
  const techniquesById = computed(() => new Map((catalog.value?.techniques ?? []).map((item) => [item.id, item])))

  async function loadCatalog(): Promise<void> {
    if (!catalog.value) catalog.value = await api.get<TechniqueCatalog>('/studio/techniques')
  }

  /**
   * Load once per project and analysis/correction state (`version`), since corrections change what is detected.
   * Rejected insights are always fetched so the user can bring them back; the list hides them by default.
   */
  async function load(id: string, version = '', force = false): Promise<void> {
    const key = `${id}|${version}`
    if (!force && key === loadedKey && result.value) return
    loadedKey = key
    const ticket = ++request
    projectId.value = id
    loading.value = true
    error.value = null
    try {
      const [list] = await Promise.all([
        api.get<InsightList>(`/projects/${id}/insights`, { includeRejected: 'true' }),
        loadCatalog(),
      ])
      if (ticket === request) result.value = list
    } catch (failure) {
      if (ticket === request) error.value = (failure as Error).message
    } finally {
      if (ticket === request) loading.value = false
    }
  }

  function technique(id: string): Technique | undefined {
    return techniquesById.value.get(id)
  }

  function byId(id: string): Insight | undefined {
    return insights.value.find((item) => item.id === id)
  }

  async function setFeedback(id: string, change: Partial<InsightFeedback>): Promise<void> {
    if (!projectId.value || !result.value) return
    const saved = await api.patch<InsightFeedback>(`/projects/${projectId.value}/insights/${id}`, change)
    result.value = {
      ...result.value,
      insights: result.value.insights.map((item) =>
        item.id === id ? { ...item, feedback: saved, title: saved.title || item.title } : item,
      ),
    }
  }

  /** Save to the notebook through the API, so the entry keeps the insight's region, evidence and listening. */
  async function save(id: string, reflection: string | null = null): Promise<NotebookEntry | null> {
    if (!projectId.value) return null
    const entry = await api.post<NotebookEntry>(`/projects/${projectId.value}/insights/${id}/save`, { reflection })
    notebook.entries = [entry, ...notebook.entries]
    return entry
  }

  function reset(): void {
    request++
    loadedKey = ''
    projectId.value = null
    result.value = null
    error.value = null
  }

  return {
    projectId, result, catalog, loading, error, showRejected, insights, visible, rejectedCount,
    loadCatalog, load, technique, byId, setFeedback, save, reset,
  }
})
