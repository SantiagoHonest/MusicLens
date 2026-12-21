import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { AppState } from '@/api/types'

const POLL_MS = 1500
const GIVE_UP_MS = 4 * 60 * 1000 // A first build can take a couple of minutes.

export const useAppUpdateStore = defineStore('appUpdate', () => {
  const state = ref<AppState | null>(null)
  const updating = ref(false)
  const failed = ref(false)

  // The button only exists when the launcher runs the app: it is the only one able to restart it.
  const canUpdate = computed(() => state.value?.managed === true)
  const updateAvailable = computed(() => state.value?.updateAvailable === true)
  const version = computed(() => {
    if (!state.value?.branch) return ''
    return `${state.value.branch} · ${state.value.commit}${state.value.dirty ? ' +' : ''}`
  })

  async function load(): Promise<void> {
    try {
      state.value = await api.get<AppState>('/app')
    } catch {
      state.value = null // Not fatal: the button simply stays hidden.
    }
  }

  /** Ask the launcher to refresh, then reload the page once the server restarted (its boot id changes). */
  async function update(): Promise<void> {
    if (!state.value || updating.value) return
    const previousBoot = state.value.bootId
    failed.value = false
    try {
      await api.post('/app/update')
    } catch {
      failed.value = true
      return
    }
    updating.value = true
    const deadline = Date.now() + GIVE_UP_MS
    while (Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, POLL_MS))
      try {
        const current = await api.get<AppState>('/app')
        if (current.bootId !== previousBoot) return window.location.reload()
      } catch {
        // The server is down while it restarts: keep waiting.
      }
    }
    updating.value = false
    failed.value = true
  }

  return { state, updating, failed, canUpdate, updateAvailable, version, load, update }
})
