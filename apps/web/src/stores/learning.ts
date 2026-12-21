/**
 * Guided learning without AI: a path (A–J) becomes a session of steps; each step is a scene the orchestrator
 * applies. Progress, answers and the final summary are stored by the API.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import { applyScene } from '@/studio/orchestrator'
import type { CommandOutcome, LearningPath, LearningSessionRecord } from '@/studio/types'
import { useListeningStore } from './listening'
import { useStudioStore } from './studio'

export const useLearningStore = defineStore('learning', () => {
  const paths = ref<LearningPath[]>([])
  const sessions = ref<LearningSessionRecord[]>([])
  const session = ref<LearningSessionRecord | null>(null)
  const error = ref<string | null>(null)
  /** Steps whose hidden explanations the person already asked to see (by session and index). */
  const revealed = ref<Set<string>>(new Set())

  const step = computed(() => session.value?.steps[session.value.current] ?? null)
  const progress = computed(() => {
    const steps = session.value?.steps ?? []
    return { done: steps.filter((item) => item.done).length, total: steps.length }
  })

  async function loadPaths(): Promise<void> {
    if (!paths.value.length) paths.value = await api.get<LearningPath[]>('/learning/paths')
  }

  async function loadSessions(projectId: string): Promise<void> {
    sessions.value = await api.get<LearningSessionRecord[]>(`/projects/${projectId}/learning`)
  }

  /** Keep the resumable list in step with the open session (progress, status). */
  function syncSession(record: LearningSessionRecord): void {
    session.value = record
    sessions.value = sessions.value.map((item) => (item.id === record.id ? record : item))
  }

  async function startPath(projectId: string, pathId: string): Promise<void> {
    const record = await api.post<LearningSessionRecord>(`/projects/${projectId}/learning`, { pathId })
    sessions.value = [record, ...sessions.value]
    session.value = record
    await showCurrent()
  }

  async function showCurrent(): Promise<CommandOutcome> {
    const current = step.value
    if (!current) return { ok: false, status: 'failed', reason: 'La sesión no tiene pasos.' }
    // Listen first, explain after: a step that reveals keeps its explanations out of the scene until asked.
    const scene = current.reveal && !isRevealed(current.index) ? { ...current.presentation, explanations: [] } : current.presentation
    const outcome = await applyScene(scene)
    useStudioStore().inspectorTab = 'learning'
    return outcome
  }

  /** Command from the mentor or a scene: open a session at a step. */
  async function present(sessionId: string, index: number): Promise<CommandOutcome> {
    try {
      const record = await api.get<LearningSessionRecord>(`/learning/${sessionId}`)
      syncSession(record)
      if (index >= 0 && index !== record.current) await move(index)
      return await showCurrent()
    } catch (failure) {
      return { ok: false, status: 'failed', reason: (failure as Error).message }
    }
  }

  async function patch(body: Record<string, unknown>): Promise<void> {
    if (!session.value) return
    try {
      syncSession(await api.patch<LearningSessionRecord>(`/learning/${session.value.id}`, body))
      error.value = null
    } catch (failure) {
      error.value = (failure as Error).message
    }
  }

  async function move(index: number): Promise<void> {
    await patch({ current: index })
  }

  async function next(): Promise<void> {
    if (!session.value) return
    await patch({ completeStep: session.value.current })
    if (session.value.current < session.value.steps.length - 1) {
      await move(session.value.current + 1)
      await showCurrent()
    }
  }

  async function previous(): Promise<void> {
    if (!session.value || session.value.current === 0) return
    await move(session.value.current - 1)
    await showCurrent()
  }

  async function answer(text: string): Promise<void> {
    if (session.value) await patch({ completeStep: session.value.current, answer: text })
  }

  async function finish(summary: string): Promise<void> {
    await patch({ finish: true, summary })
  }

  async function resume(record: LearningSessionRecord): Promise<void> {
    session.value = record
    await showCurrent()
  }

  function key(index: number): string {
    return `${session.value?.id ?? ''}:${index}`
  }

  function isRevealed(index: number): boolean {
    return revealed.value.has(key(index))
  }

  /** Show the explanations of the current step in the scene panel. */
  function reveal(): void {
    const current = step.value
    if (!current) return
    revealed.value = new Set([...revealed.value, key(current.index)])
    const studio = useStudioStore()
    if (studio.currentScene) studio.currentScene = { ...studio.currentScene, explanations: current.presentation.explanations ?? [] }
  }

  /** Listen again without help: the step's sequence, with no explanations on screen. */
  function relisten(): void {
    const current = step.value
    if (!current?.presentation.sequence?.length) return
    const studio = useStudioStore()
    if (studio.currentScene) studio.currentScene = { ...studio.currentScene, explanations: [] }
    const listening = useListeningStore()
    listening.prepare(current.presentation.sequence, current.title)
    void listening.start()
  }

  /** Jump to another step (skip ahead or go back) without marking the current one as done. */
  async function goTo(index: number): Promise<void> {
    if (!session.value || index < 0 || index >= session.value.steps.length) return
    await move(index)
    await showCurrent()
  }

  function close(): void {
    session.value = null
  }

  return {
    paths, sessions, session, error, step, progress,
    loadPaths, loadSessions, startPath, showCurrent, present, move, next, previous, answer, finish, resume, close,
    isRevealed, reveal, relisten, goTo,
  }
})
