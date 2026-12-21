/** Learning Notebook: findings the user (or the mentor, with confirmation) decided to keep, per project. */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import { findingScene, isHistorical } from '@/studio/findingScene'
import { applyScene } from '@/studio/orchestrator'
import type { NotebookEntry } from '@/studio/types'
import { useSongStore } from './song'

export type NotebookDraft = Partial<Omit<NotebookEntry, 'id' | 'projectId' | 'author' | 'createdAt'>> & { title: string }

export const useNotebookStore = defineStore('notebook', () => {
  const entries = ref<NotebookEntry[]>([])
  const error = ref<string | null>(null)
  /** An entry of another song to open once that song's workspace has loaded. */
  const pendingId = ref<string | null>(null)
  /** The entry last reopened, and whether it belongs to an older analysis or correction state. */
  const opened = ref<{ id: string; historical: boolean } | null>(null)

  async function load(projectId?: string): Promise<void> {
    try {
      entries.value = await api.get<NotebookEntry[]>('/findings', { projectId })
      error.value = null
    } catch (failure) {
      error.value = (failure as Error).message
    }
  }

  async function add(projectId: string, draft: NotebookDraft): Promise<NotebookEntry> {
    const entry = await api.post<NotebookEntry>(`/projects/${projectId}/findings`, draft)
    entries.value = [entry, ...entries.value]
    return entry
  }

  async function remove(id: string): Promise<void> {
    await api.remove(`/findings/${id}`)
    entries.value = entries.value.filter((entry) => entry.id !== id)
  }

  /** Reopen an entry of the open song: exact region, layers, view, explanations and listening. */
  async function open(entry: NotebookEntry): Promise<void> {
    const song = useSongStore()
    opened.value = { id: entry.id, historical: isHistorical(entry, song.loadedRun, song.history.active) }
    await applyScene(findingScene(entry))
  }

  /** Called by the workspace after loading a song: open the entry that was chosen from another song. */
  async function openPending(projectId: string): Promise<void> {
    if (!pendingId.value) return
    if (!entries.value.length) await load()
    const entry = entries.value.find((item) => item.id === pendingId.value && item.projectId === projectId)
    pendingId.value = null
    if (entry) await open(entry)
  }

  return { entries, error, pendingId, opened, load, add, remove, open, openPending }
})
