/** Descriptive identity of a project (title of the work, composer, album…), with provenance and mentor proposals. */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import type { Identity, IdentityPatch } from '@/api/types'
import { useLibraryStore } from './library'
import { useSongStore } from './song'

export const useIdentityStore = defineStore('identity', () => {
  const library = useLibraryStore()
  const song = useSongStore()
  const current = ref<Identity | null>(null)

  async function load(projectId: string): Promise<Identity> {
    current.value = await api.get<Identity>(`/projects/${projectId}/identity`)
    return current.value
  }

  async function save(projectId: string, changes: IdentityPatch): Promise<void> {
    current.value = await api.patch<Identity>(`/projects/${projectId}/identity`, changes)
    await refreshViews(projectId)
  }

  async function resolveProposal(projectId: string, proposalId: string, accept: boolean): Promise<void> {
    const decision = accept ? 'accept' : 'reject'
    current.value = await api.post<Identity>(`/projects/${projectId}/identity/proposals/${proposalId}/${decision}`)
    await refreshViews(projectId)
  }

  /** The library row and the open workspace show the display title, so both are refreshed. */
  async function refreshViews(projectId: string): Promise<void> {
    const fresh = await library.refreshProject(projectId)
    if (song.id === projectId) song.project = fresh
  }

  return { current, load, save, resolveProposal }
})
