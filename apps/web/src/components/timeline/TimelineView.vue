<script setup lang="ts">
/**
 * The multitrack timeline. Left column: headers; right column: lanes drawn on canvas.
 * Horizontal position comes from the workspace store (viewStart, pxPerSecond) so every band stays aligned.
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Chord, Section, SongEvent, Track } from '@/api/types'
import { keepNativeMenu } from '@/help/context'
import { useHelpStore } from '@/stores/help'
import { useLibraryStore } from '@/stores/library'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { mainRole, ROLES } from '@/utils/music'
import { formatTime, snapToBeat } from '@/utils/time'
import ChordsBand from './ChordsBand.vue'
import FunctionEditor from './FunctionEditor.vue'
import OverviewMap from './OverviewMap.vue'
import SectionsBand from './SectionsBand.vue'
import TimelineRuler from './TimelineRuler.vue'
import TrackHeader from './TrackHeader.vue'
import TrackLane from './TrackLane.vue'

const emit = defineEmits<{ pickSection: [section: Section]; pickChord: [chord: Chord] }>()
const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const help = useHelpStore()
const library = useLibraryStore()
const { t } = useI18n()

// Narrow screens keep more room for the lanes.
const HEADER_WIDTH = window.innerWidth < 700 ? 132 : 220
// A row must fit the header: name + mute/solo, function chips, then source and volume.
const ROW = 72
const TALL_ROW = 112
const laneMeasure = ref<HTMLElement>()
const editingTrackKey = ref<string | null>(null)
const rowsElement = ref<HTMLElement>()
let observer: ResizeObserver | null = null

type Row = { type: 'group'; key: string; label: string } | { type: 'track'; key: string; track: Track; height: number }

function rowHeight(track: Track): number {
  return workspace.layout.tall.includes(track.key) ? TALL_ROW : ROW
}

const visibleTracks = computed(() => {
  if (workspace.view === 'midi') return song.tracks.filter((track) => song.notes.get(track.key)?.length)
  if (workspace.view === 'composition') return song.layers
  return song.tracks
})

const rows = computed<Row[]>(() => {
  if (workspace.view !== 'composition') {
    return visibleTracks.value.map((track) => ({ type: 'track', key: track.key, track, height: rowHeight(track) }))
  }
  // Composition: group layers by their main estimated role, unknown last.
  const groups = [...ROLES, null].map((role) => ({ role, tracks: visibleTracks.value.filter((track) => mainRole(track) === role) }))
  return groups.filter((group) => group.tracks.length).flatMap((group) => [
    { type: 'group' as const, key: `group-${group.role}`, label: t(`roles.${group.role ?? 'none'}`) },
    ...group.tracks.map((track) => ({ type: 'track' as const, key: track.key, track, height: rowHeight(track) })),
  ])
})

const analysing = computed(() => ['queued', 'running'].includes(library.jobFor(song.id)?.status ?? ''))
const emptyMessage = computed(() => {
  if (workspace.view === 'midi') return t('detail.noNotes')
  return analysing.value ? t('workspace.layersPending') : t('workspace.stemsMissing')
})

const editingTrack = computed(() => song.tracks.find((track) => track.key === editingTrackKey.value) ?? null)
const dimmedKeys = computed(() => new Set(song.tracks.filter((track) => player.levelOf(track) === 0).map((track) => track.key)))
const playheadX = computed(() => workspace.timeToX(player.position))
const visibleEvents = computed(() =>
  song.events.filter((event) => event.type !== 'section' && event.time >= workspace.viewStart && event.time <= workspace.viewEnd),
)

/** Double click on a clip opens its notes in the detail panel. */
function openDetail(trackKey: string): void {
  workspace.detailTrackKey = trackKey
  workspace.detailTab = 'piano'
}

function eventTitle(event: SongEvent): string {
  return `${formatTime(event.time, 1)} · ${event.description}`
}

// --- Pointer: drag on the lanes selects a range on the tracks it crosses; a click moves the cursor. ---

function timeAt(clientX: number, snap: boolean): number {
  const box = laneMeasure.value!.getBoundingClientRect()
  const time = workspace.xToTime(clientX - box.left)
  const snapped = snap ? snapToBeat(song.beats, time, 8 / workspace.pxPerSecond) : time
  return Math.min(song.duration, Math.max(0, snapped))
}

function trackKeyAt(clientY: number): string | null {
  const element = document.elementsFromPoint(laneMeasure.value!.getBoundingClientRect().left + 2, clientY)
    .find((node) => (node as HTMLElement).dataset?.trackKey) as HTMLElement | undefined
  return element?.dataset.trackKey ?? null
}

/** Right click on a lane: its track and the region under the pointer (the selection holding it, or its section). */
function openLaneMenu(event: MouseEvent, track: Track): void {
  if (keepNativeMenu(event)) return
  event.preventDefault()
  const time = timeAt(event.clientX, false)
  const selection = workspace.selection
  const region = selection && time >= selection.start && time <= selection.end
    ? selection
    : song.sections.find((section) => time >= section.start && time < section.end) ?? null
  help.openMenu(
    { help: 'control.track', trackKey: track.key, label: track.label, ...(region ? { start: region.start, end: region.end } : {}) },
    { x: event.clientX, y: event.clientY },
  )
}

function startSelection(event: PointerEvent): void {
  if (event.button !== 0) return
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  const snap = !event.altKey
  const anchor = timeAt(event.clientX, snap)
  const firstKey = trackKeyAt(event.clientY)
  let moved = false
  const move = (moveEvent: PointerEvent) => {
    const time = timeAt(moveEvent.clientX, snap)
    if (!moved && Math.abs(time - anchor) * workspace.pxPerSecond < 4) return
    moved = true
    const lastKey = trackKeyAt(moveEvent.clientY)
    workspace.select({ start: Math.min(anchor, time), end: Math.max(anchor, time) }, tracksBetween(firstKey, lastKey))
  }
  const stop = () => {
    target.removeEventListener('pointermove', move)
    target.removeEventListener('pointerup', stop)
    if (!moved) {
      if (firstKey) workspace.detailTrackKey = firstKey
      void player.seek(anchor)
    }
  }
  target.addEventListener('pointermove', move)
  target.addEventListener('pointerup', stop)
}

function tracksBetween(first: string | null, last: string | null): string[] {
  if (!first || !last) return []
  const keys = visibleTracks.value.map((track) => track.key)
  const low = Math.min(keys.indexOf(first), keys.indexOf(last))
  const high = Math.max(keys.indexOf(first), keys.indexOf(last))
  const span = keys.slice(low, high + 1)
  // Selecting across every row means "the whole mix".
  return span.length === keys.length ? [] : span
}

/** Pinch or ⌘ + wheel zooms around the cursor; horizontal wheel scrolls in time. */
function onWheel(event: WheelEvent): void {
  const box = laneMeasure.value?.getBoundingClientRect()
  if (!box) return
  if (event.ctrlKey || event.metaKey) {
    event.preventDefault()
    workspace.zoom(Math.exp(-event.deltaY * 0.01), event.clientX - box.left, song.duration)
  } else if (Math.abs(event.deltaX) > Math.abs(event.deltaY) || event.shiftKey) {
    event.preventDefault()
    const delta = event.shiftKey && !event.deltaX ? event.deltaY : event.deltaX
    workspace.scrollTo(workspace.viewStart + delta / workspace.pxPerSecond, song.duration)
  }
}

function measure(): void {
  if (laneMeasure.value) workspace.laneWidth = Math.max(200, laneMeasure.value.clientWidth)
}

onMounted(() => {
  measure()
  workspace.fit(song.duration)
  observer = new ResizeObserver(measure)
  if (laneMeasure.value) observer.observe(laneMeasure.value)
  rowsElement.value?.parentElement?.addEventListener('wheel', onWheel, { passive: false })
})

onBeforeUnmount(() => {
  observer?.disconnect()
  rowsElement.value?.parentElement?.removeEventListener('wheel', onWheel)
})

// Keep the playhead in view while playing.
watch(() => player.position, (position) => {
  if (!player.playing || !workspace.followPlayhead) return
  const visible = workspace.viewEnd - workspace.viewStart
  if (position > workspace.viewEnd - visible * 0.05 || position < workspace.viewStart) {
    workspace.scrollTo(position - visible * 0.1, song.duration)
  }
})
</script>

<template>
  <section class="timeline" :aria-label="t('workspace.timeline')" :style="{ '--header': `${HEADER_WIDTH}px` }">
    <div class="bands">
      <div class="corner label">{{ song.hasBars ? t('workspace.bars') : t('workspace.seconds') }}</div>
      <div ref="laneMeasure" class="cell"><TimelineRuler /></div>
      <div class="corner label">{{ t('workspace.sections') }}</div>
      <div class="cell"><SectionsBand :sections="song.sections" @pick="(section) => emit('pickSection', section)" /></div>
      <div class="corner label">{{ t('workspace.chords') }}</div>
      <div class="cell"><ChordsBand :chords="song.chords" @pick="(chord) => emit('pickChord', chord)" /></div>
      <div class="corner label">{{ t('workspace.events') }}</div>
      <div class="cell events">
        <button
          v-for="event in visibleEvents" :key="event.id" class="event" :class="event.type"
          :style="{ transform: `translateX(${workspace.timeToX(event.time) - 4}px)` }" :title="eventTitle(event)" :aria-label="eventTitle(event)"
          @click="player.seek(event.time)"
        />
      </div>
    </div>

    <div class="scroller">
      <div ref="rowsElement" class="rows">
        <template v-for="row in rows" :key="row.key">
          <div v-if="row.type === 'group'" class="group label">{{ row.label }}</div>
          <div v-else class="row" :data-track-key="row.key">
            <TrackHeader :track="row.track" :height="row.height" @edit-functions="editingTrackKey = $event.key" />
            <div class="lane" :data-track-key="row.key" @pointerdown="startSelection" @dblclick="openDetail(row.key)" @contextmenu="openLaneMenu($event, row.track)">
              <TrackLane :track="row.track" :height="row.height" :view="workspace.view" :dimmed="dimmedKeys.has(row.key)" />
            </div>
          </div>
        </template>
        <FunctionEditor :track="editingTrack" @close="editingTrackKey = null" />
        <p v-if="!rows.length" class="empty meta">{{ emptyMessage }}</p>
      </div>
    </div>

    <div class="bottom">
      <div class="corner label">{{ t('workspace.overview') }}</div>
      <div class="cell"><OverviewMap /></div>
    </div>

    <div v-if="playheadX >= 0 && playheadX <= workspace.laneWidth" class="playhead" :style="{ transform: `translateX(${HEADER_WIDTH + playheadX}px)` }" aria-hidden="true" />
  </section>
</template>

<style scoped lang="scss">
.timeline {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  background: var(--surface);
  user-select: none;
}

.bands,
.bottom {
  display: grid;
  flex: none;
  grid-template-columns: var(--header) 1fr;
}

.bands {
  border-bottom: 1px solid var(--border-strong);
}

.bottom {
  border-top: 1px solid var(--border);
  background: var(--panel);
}

.corner {
  display: flex;
  align-items: center;
  padding: 0 10px;
  border-right: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
  background: var(--panel);
  font-size: 10px;
}

.cell {
  min-width: 0;
  overflow: hidden;
}

.events {
  position: relative;
  height: 16px;
  border-bottom: 1px solid var(--border);
}

.event {
  position: absolute;
  top: 4px;
  left: 0;
  width: 8px;
  height: 8px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: var(--role-ritmo);
  cursor: pointer;

  &.entry {
    background: var(--accent);
  }

  &.exit {
    border: 1.5px solid var(--text-2);
    background: transparent;
  }

  &.spectral {
    border-radius: 1px;
    background: var(--role-destellos);
    transform-origin: center;
  }
}

.scroller {
  flex: 1;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
}

.row {
  display: grid;
  grid-template-columns: var(--header) 1fr;
}

.lane {
  min-width: 0;
  overflow: hidden;
  cursor: crosshair;
  touch-action: pan-y;
}

.group {
  position: sticky;
  z-index: 1;
  top: 0;
  padding: 6px 10px 3px;
  border-bottom: 1px solid var(--border);
  background: var(--panel);
}

.empty {
  padding: 24px;
}

.playhead {
  position: absolute;
  z-index: 3;
  top: 0;
  bottom: 30px;
  left: 0;
  width: 1.5px;
  background: var(--text);
  pointer-events: none;
}
</style>
