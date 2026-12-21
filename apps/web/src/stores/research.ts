/** Research sessions of the open project, their hypotheses and investigations, and the sessions waiting for a recording. */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Hypothesis, Investigation, ResearchSession, SessionSummary } from '@/api/types'

export const useResearchStore = defineStore('research', () => {
  const waiting = ref<SessionSummary[]>([])
  const sessions = ref<SessionSummary[]>([])
  const currentId = ref<string | null>(null)
  const current = ref<ResearchSession | null>(null)
  const hypotheses = ref<Hypothesis[]>([])
  const investigations = ref<Investigation[]>([])
  let projectId: string | null = null

  const hasSessions = computed(() => sessions.value.length > 0)

  async function loadWaiting(): Promise<void> {
    waiting.value = await api.get<SessionSummary[]>('/research/sessions', { status: 'awaiting-recording' })
  }

  /** Reload everything for a project. The mentor writes through MCP, so the panel calls this on a timer. */
  async function load(id: string): Promise<void> {
    projectId = id
    sessions.value = await api.get<SessionSummary[]>('/research/sessions', { projectId: id })
    if (!sessions.value.some((s) => s.id === currentId.value)) {
      currentId.value = sessions.value.find((s) => s.status === 'active')?.id ?? sessions.value[0]?.id ?? null
    }
    await loadCurrent()
  }

  async function loadCurrent(): Promise<void> {
    if (!currentId.value || !projectId) {
      current.value = null
      hypotheses.value = investigations.value = []
      return
    }
    ;[current.value, hypotheses.value, investigations.value] = await Promise.all([
      api.get<ResearchSession>(`/research/sessions/${currentId.value}`),
      api.get<Hypothesis[]>('/research/hypotheses', { sessionId: currentId.value }),
      api.get<Investigation[]>('/research/investigations', { projectId, sessionId: currentId.value }),
    ])
  }

  async function select(id: string): Promise<void> {
    currentId.value = id
    await loadCurrent()
  }

  async function create(title: string, learningGoal: string): Promise<void> {
    if (!projectId) return
    const created = await api.post<ResearchSession>('/research/sessions', { title, learningGoal, projectId })
    currentId.value = created.id
    await load(projectId)
  }

  async function finish(): Promise<void> {
    if (!currentId.value) return
    await api.patch(`/research/sessions/${currentId.value}`, { status: 'finished' })
    await load(projectId!)
  }

  async function remove(id: string): Promise<void> {
    await api.remove(`/research/sessions/${id}`)
    if (projectId) await load(projectId)
    await loadWaiting()
  }

  async function observe(hypothesisId: string | null, text: string): Promise<void> {
    const path = hypothesisId ? `/research/hypotheses/${hypothesisId}` : `/research/sessions/${currentId.value}`
    await api.post(`${path}/observations`, { text })
    await loadCurrent()
  }

  async function removeCheckpoint(id: string): Promise<void> {
    await api.remove(`/research/sessions/${currentId.value}/checkpoints/${id}`)
    await loadCurrent()
  }

  async function review(hypothesisId: string, reason: string): Promise<void> {
    await api.post(`/research/hypotheses/${hypothesisId}/review`, { reason })
    await loadCurrent()
  }

  async function removeHypothesis(id: string): Promise<void> {
    await api.remove(`/research/hypotheses/${id}`)
    await loadCurrent()
  }

  return {
    waiting, sessions, currentId, current, hypotheses, investigations, hasSessions,
    loadWaiting, load, select, create, finish, remove, observe, review, removeHypothesis, removeCheckpoint,
  }
})
