import { computed, ref, watch, type Ref } from 'vue'
import type { Range } from '@/api/types'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'

/** The range the detail panels describe: the selection, otherwise the visible part of the song. */
export function useFocusRange() {
  const song = useSongStore()
  const workspace = useWorkspaceStore()
  return computed<Range>(() => {
    if (workspace.selection) return workspace.selection
    const end = Math.min(song.duration, workspace.viewEnd)
    return { start: Math.max(0, Math.min(workspace.viewStart, end - 1)), end: Math.max(end, 1) }
  })
}

/**
 * Load data for a range, waiting until the user stops moving it.
 * Older answers are ignored so a slow request never overwrites a newer one.
 */
export function useRangeLoader<T>(range: Ref<Range>, load: (range: Range) => Promise<T>, delay = 300) {
  const data = ref<T | null>(null) as Ref<T | null>
  const loading = ref(false)
  const error = ref<string | null>(null)
  let timer: ReturnType<typeof setTimeout> | undefined
  let latest = 0

  async function run(): Promise<void> {
    const ticket = ++latest
    loading.value = true
    try {
      const result = await load(range.value)
      if (ticket === latest) {
        data.value = result
        error.value = null
      }
    } catch (failure) {
      if (ticket === latest) error.value = (failure as Error).message
    } finally {
      if (ticket === latest) loading.value = false
    }
  }

  watch(range, () => {
    clearTimeout(timer)
    timer = setTimeout(run, delay)
  }, { immediate: true })

  return { data, loading, error, reload: run }
}
