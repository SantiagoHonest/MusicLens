/** Learning Notebook: findings the user (or the mentor, with confirmation) decided to keep, per project. */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import type { NotebookEntry } from '@/studio/types'

export type NotebookDraft = Partial<Omit<NotebookEntry, 'id' | 'projectId' | 'author' | 'createdAt'>> & { title: string }

export const useNotebookStore = defineStore('notebook', () => {
  const entries = ref<NotebookEntry[]>([])
  const error = ref<string | null>(null)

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

  return { entries, error, load, add, remove }
})
