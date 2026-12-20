/** View state of the workspace: zoom, scroll, selection and panels. Layout sizes persist between visits. */
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import type { Range } from '@/api/types'
import { clamp } from '@/utils/time'

export type View = 'audio' | 'midi' | 'composition'
export type DetailTab = 'piano' | 'harmony' | 'rhythm' | 'texture' | 'compare' | 'notes'
export type SideTab = 'inspector' | 'study' | 'mentor'

const LAYOUT_KEY = 'musiclens.layout'
const MIN_PX_PER_SECOND = 2
const MAX_PX_PER_SECOND = 800

interface Layout { mentorWidth: number; detailHeight: number; mentorOpen: boolean; sidebarCollapsed: boolean; tall: string[] }

function readLayout(): Layout {
  const fallback: Layout = { mentorWidth: 340, detailHeight: 280, mentorOpen: true, sidebarCollapsed: false, tall: [] }
  try {
    return { ...fallback, ...JSON.parse(localStorage.getItem(LAYOUT_KEY) ?? '{}') }
  } catch {
    return fallback
  }
}

export const useWorkspaceStore = defineStore('workspace', () => {
  const layout = ref<Layout>(readLayout())
  const view = ref<View>('audio')
  const detailTab = ref<DetailTab>('piano')
  const sideTab = ref<SideTab>('inspector')
  const pxPerSecond = ref(20)
  const viewStart = ref(0)
  const laneWidth = ref(800)
  const selection = ref<Range | null>(null)
  const selectedTrackKeys = ref<string[]>([])
  const highlight = ref<Range | null>(null)
  const detailTrackKey = ref<string | null>(null)
  const selectedChordId = ref<string | null>(null)
  const compareA = ref<Range | null>(null)
  const compareB = ref<Range | null>(null)
  const followPlayhead = ref(true)
  const compactDetail = ref(false)

  watch(layout, (value) => localStorage.setItem(LAYOUT_KEY, JSON.stringify(value)), { deep: true }) // small object of numbers and flags

  const viewEnd = computed(() => viewStart.value + laneWidth.value / pxPerSecond.value)

  function timeToX(time: number): number {
    return (time - viewStart.value) * pxPerSecond.value
  }

  function xToTime(x: number): number {
    return viewStart.value + x / pxPerSecond.value
  }

  function fit(duration: number): void {
    pxPerSecond.value = clamp(laneWidth.value / Math.max(duration, 1), MIN_PX_PER_SECOND, MAX_PX_PER_SECOND)
    viewStart.value = 0
  }

  /** Zoom keeping the time under `anchorX` in place. */
  function zoom(factor: number, anchorX = laneWidth.value / 2, duration = Infinity): void {
    const anchorTime = xToTime(anchorX)
    pxPerSecond.value = clamp(pxPerSecond.value * factor, MIN_PX_PER_SECOND, MAX_PX_PER_SECOND)
    scrollTo(anchorTime - anchorX / pxPerSecond.value, duration)
  }

  function scrollTo(start: number, duration: number): void {
    const visible = laneWidth.value / pxPerSecond.value
    viewStart.value = clamp(start, 0, Math.max(0, duration - visible * 0.5))
  }

  function reveal(range: Range, duration: number): void {
    const visible = viewEnd.value - viewStart.value
    if (range.end - range.start > visible) {
      pxPerSecond.value = clamp((laneWidth.value * 0.8) / (range.end - range.start), MIN_PX_PER_SECOND, MAX_PX_PER_SECOND)
    }
    if (range.start < viewStart.value || range.end > viewEnd.value) {
      scrollTo(range.start - (viewEnd.value - viewStart.value) * 0.1, duration)
    }
  }

  function select(range: Range | null, trackKeys: string[] = []): void {
    selection.value = range && range.end - range.start > 0.02 ? range : null
    selectedTrackKeys.value = trackKeys
  }

  function toggleTall(key: string): void {
    const tall = layout.value.tall
    layout.value.tall = tall.includes(key) ? tall.filter((k) => k !== key) : [...tall, key]
  }

  function resetForSong(): void {
    selection.value = highlight.value = compareA.value = compareB.value = null
    selectedTrackKeys.value = []
    detailTrackKey.value = selectedChordId.value = null
    viewStart.value = 0
  }

  return {
    layout, view, detailTab, sideTab, pxPerSecond, viewStart, viewEnd, laneWidth, selection, selectedTrackKeys,
    highlight, detailTrackKey, selectedChordId, compareA, compareB, followPlayhead, compactDetail,
    timeToX, xToTime, fit, zoom, scrollTo, reveal, select, toggleTall, resetForSong,
  }
})
