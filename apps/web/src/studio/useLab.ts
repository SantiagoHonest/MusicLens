/**
 * What every lab needs: the region it studies, track names and colours, the highlights of the current scene,
 * and user-initiated actions (select, listen, open another lab). Labs stay small by sharing this.
 */
import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import type { Range, Track } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import { familyColor, trackColor } from '@/utils/music'

/** Width of an element, kept current with a ResizeObserver (also when the element appears later). */
export function useWidth(element: Ref<HTMLElement | undefined>): Ref<number> {
  const width = ref(0)
  const observer = new ResizeObserver(([entry]) => (width.value = Math.floor(entry?.contentRect.width ?? 0)))
  watch(element, (current, previous) => {
    if (previous) observer.unobserve(previous)
    if (current) observer.observe(current)
  }, { immediate: true, flush: 'post' })
  onBeforeUnmount(() => observer.disconnect())
  return width
}

export function useLab() {
  const song = useSongStore()
  const player = usePlayerStore()
  const workspace = useWorkspaceStore()
  const studio = useStudioStore()

  /** The scene's focus first, then the user's selection, then the whole song. */
  const region = computed<Range>(() => studio.focus ?? workspace.selection ?? { start: 0, end: Math.max(song.duration, 1) })
  const regionParams = computed(() => ({ start: round(region.value.start), end: round(region.value.end) }))
  const tracksByKey = computed(() => new Map(song.tracks.map((track) => [track.key, track])))
  const highlightedKeys = computed(() => new Set(studio.highlights.flatMap((item) => item.trackKeys ?? [])))
  const selectedKeys = computed(() => new Set(workspace.selectedTrackKeys))

  function round(value: number): number {
    return Math.round(value * 100) / 100
  }

  function label(key: string): string {
    return tracksByKey.value.get(key)?.label ?? key
  }

  function color(key: string, family?: string | null): string {
    const track = tracksByKey.value.get(key)
    return track ? trackColor(track) : familyColor((family ?? null) as Track['family'] | null)
  }

  /** A layer is faded when the scene asks to dim everything that is not highlighted. */
  function faded(key: string): boolean {
    return studio.dimOthers && highlightedKeys.value.size > 0 && !highlightedKeys.value.has(key)
  }

  function emphasised(key: string): boolean {
    return highlightedKeys.value.has(key) || selectedKeys.value.has(key)
  }

  function selectTracks(keys: string[], range: Range | null = workspace.selection): void {
    workspace.select(range, keys)
    studio.inspectorTab = 'element'
  }

  function selectRange(range: Range): void {
    workspace.select(range, workspace.selectedTrackKeys)
  }

  /** User-initiated listening: loop the range and solo the layers, then play. */
  async function listen(range: Range, trackKeys: string[] = []): Promise<void> {
    if (trackKeys.length) {
      if (player.listening === 'original') player.listening = 'stems'
      player.soloKeys(trackKeys)
    } else player.soloKeys([])
    await player.setLoop(range)
    if (!player.loopEnabled) await player.toggleLoop()
    await player.play(range.start)
  }

  function openLab(id: string, params: Record<string, unknown> = {}): void {
    studio.openVisualization(id, { pane: studio.panes.length > 1 ? 1 : 0, params })
  }

  return {
    song, player, workspace, studio, region, regionParams, label, color, faded, emphasised,
    selectTracks, selectRange, listen, openLab,
  }
}

/** Linear scale from a time range to pixels. */
export function timeScale(range: Range, width: number) {
  const span = Math.max(range.end - range.start, 1e-6)
  return (time: number) => ((time - range.start) / span) * width
}
