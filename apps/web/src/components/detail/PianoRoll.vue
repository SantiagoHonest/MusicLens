<script setup lang="ts">
/**
 * Piano roll of one track, aligned with the timeline window.
 * Edit mode: double click adds a note, drag moves it, drag its right edge resizes, Delete removes it.
 * Every edit is a correction: it can be undone and survives a new analysis.
 */
import { Notify } from 'quasar'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Note } from '@/api/types'
import DataTable from '@/components/common/DataTable.vue'
import { useCanvas } from '@/composables/useCanvas'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { cssColor } from '@/utils/canvas'
import { familyColor, isBlackKey, pitchName, trackColor } from '@/utils/music'
import { formatRange, formatTime, snapToBeat } from '@/utils/time'

/** `aligned`: sit under the timeline lanes. Inside a lab there is no timeline, so the roll uses the whole width. */
const props = withDefaults(defineProps<{ aligned?: boolean }>(), { aligned: true })

const KEYS_WIDTH = 44
const BASE_ROW = 9
const MAX_ROW = 22
const EDGE = 5
const song = useSongStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const canvas = ref<HTMLCanvasElement>()
const scroller = ref<HTMLElement>()
const editing = ref(false)
const quantized = ref(false)
const selectedId = ref<string | null>(null)
const hoveredId = ref<string | null>(null)
/** Row height: fixed under the timeline; inside a lab the rows grow to fill the free height. */
const rowHeight = ref(BASE_ROW)
const extraRows = ref(0)
const drag = ref<{ note: Note; start: number; end: number; pitch: number } | null>(null)

const tracksWithNotes = computed(() => song.tracks.filter((track) => song.notes.get(track.key)?.length || track.kind !== 'audio'))
const track = computed(() =>
  song.tracks.find((item) => item.key === workspace.detailTrackKey && song.notes.has(item.key)) ?? tracksWithNotes.value.find((item) => !item.isDrum && song.notes.get(item.key)?.length) ?? tracksWithNotes.value[0] ?? null,
)
const notes = computed(() => (track.value ? song.notes.get(track.value.key) ?? [] : []))
/** Pitches the track uses, with a margin; when the lab is taller than that, `extraRows` shows more keys around it. */
const usedRange = computed(() => {
  if (!notes.value.length) return { low: 48, high: 84 }
  const pitches = notes.value.map((note) => note.pitch)
  return { low: Math.max(0, Math.min(...pitches) - 4), high: Math.min(127, Math.max(...pitches) + 4) }
})
const usedRows = computed(() => usedRange.value.high - usedRange.value.low + 1)
const range = computed(() => ({
  low: Math.max(0, usedRange.value.low - Math.floor(extraRows.value / 2)),
  high: Math.min(127, usedRange.value.high + Math.ceil(extraRows.value / 2)),
}))
const rows = computed(() => range.value.high - range.value.low + 1)
const height = computed(() => rows.value * rowHeight.value)
const laneWidth = computed(() => workspace.laneWidth)
const width = computed(() => laneWidth.value + KEYS_WIDTH)
const visibleNotes = computed(() => notes.value.filter((note) => note.end > workspace.viewStart && note.start < workspace.viewEnd))
const selectedNote = computed(() => notes.value.find((note) => note.id === (hoveredId.value ?? selectedId.value)) ?? null)
const sixteenth = computed(() => {
  const tempo = song.beatMap?.tempo?.median
  return tempo ? 60 / tempo / 4 : null
})
const description = computed(() =>
  track.value
    ? t('detail.pianoAlt', { track: track.value.label, count: visibleNotes.value.length, range: formatRange({ start: workspace.viewStart, end: workspace.viewEnd }) })
    : '',
)
const tableRows = computed(() =>
  visibleNotes.value.slice(0, 300).map((note) => [
    pitchName(note.pitch), formatTime(note.start, 2), `${(note.end - note.start).toFixed(2)} s`,
    note.confidence == null ? t('detail.noConfidence') : note.confidence.toFixed(2), note.corrected ? t('track.sources.user') : note.source,
  ]),
)

function yOf(pitch: number): number {
  return (range.value.high - pitch) * rowHeight.value
}

function xOf(time: number): number {
  return KEYS_WIDTH + workspace.timeToX(time)
}

function shown(note: Note): { start: number; end: number; pitch: number } {
  if (drag.value?.note.id === note.id) return drag.value
  if (!quantized.value || !sixteenth.value) return note
  const step = sixteenth.value
  const start = Math.round(note.start / step) * step
  return { start, end: Math.max(start + step, Math.round(note.end / step) * step), pitch: note.pitch }
}

function drawKeys(context: CanvasRenderingContext2D, w: number): void {
  for (let pitch = range.value.low; pitch <= range.value.high; pitch++) {
    const y = yOf(pitch)
    context.fillStyle = cssColor(isBlackKey(pitch) ? '--panel' : '--surface')
    context.fillRect(0, y, w, rowHeight.value)
    if (pitch % 12 === 0) {
      context.fillStyle = cssColor('--grid-strong')
      context.fillRect(0, y + rowHeight.value - 1, w, 1)
      context.fillStyle = cssColor('--text-2')
      context.fillText(pitchName(pitch), 4, y + rowHeight.value - 1)
    }
  }
  context.fillStyle = cssColor('--border')
  context.fillRect(KEYS_WIDTH - 1, 0, 1, height.value)
}

function drawBeats(context: CanvasRenderingContext2D, h: number): void {
  for (const beat of song.beats) {
    if (beat.time < workspace.viewStart || beat.time > workspace.viewEnd) continue
    context.fillStyle = cssColor(beat.downbeat ? '--grid-strong' : '--grid')
    context.fillRect(Math.round(xOf(beat.time)), 0, 1, h)
  }
}

useCanvas(canvas, width, height, (context, w, h) => {
  context.font = `${Math.max(9, Math.min(12, rowHeight.value - 1))}px -apple-system, system-ui, sans-serif`
  drawKeys(context, w)
  drawBeats(context, h)
  const color = cssColor(track.value ? trackColor(track.value) : familyColor(null))
  for (const note of visibleNotes.value) {
    const view = shown(note)
    const x = xOf(view.start)
    context.globalAlpha = note.confidence == null ? 0.9 : 0.4 + 0.55 * note.confidence
    context.fillStyle = note.corrected ? cssColor('--accent') : color
    context.fillRect(x, yOf(view.pitch) + 1, Math.max(2, xOf(view.end) - x - 1), rowHeight.value - 2)
    if (note.id === selectedId.value) {
      context.globalAlpha = 1
      context.strokeStyle = cssColor('--focus')
      context.lineWidth = 2
      context.strokeRect(x - 1, yOf(view.pitch), Math.max(2, xOf(view.end) - x) + 1, rowHeight.value)
    }
  }
  context.globalAlpha = 1
  const selection = workspace.selection
  if (selection) {
    context.fillStyle = cssColor('--selection')
    context.fillRect(xOf(selection.start), 0, xOf(selection.end) - xOf(selection.start), h)
  }
})

// --- Editing --------------------------------------------------------------------------

function pointerPosition(event: MouseEvent): { time: number; pitch: number; x: number } {
  const box = canvas.value!.getBoundingClientRect()
  const x = event.clientX - box.left - KEYS_WIDTH
  const pitch = range.value.high - Math.floor((event.clientY - box.top) / rowHeight.value)
  return { time: workspace.xToTime(x), pitch, x }
}

function noteAt(time: number, pitch: number): Note | undefined {
  return visibleNotes.value.find((note) => note.pitch === pitch && note.start <= time && note.end >= time)
}

function snap(time: number, free: boolean): number {
  return free ? time : snapToBeat(song.beats, time, 6 / workspace.pxPerSecond)
}

async function apply(kind: string, payload: Record<string, unknown>): Promise<void> {
  try {
    await song.correct(kind, payload)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function onPointerDown(event: PointerEvent): void {
  const { time, pitch, x } = pointerPosition(event)
  if (x < 0) return
  const note = noteAt(time, pitch)
  selectedId.value = note?.id ?? null
  if (!editing.value || !note) return
  const resizing = xOf(note.end) - (x + KEYS_WIDTH) < EDGE
  const offset = time - note.start
  canvas.value!.setPointerCapture(event.pointerId)
  drag.value = { note, start: note.start, end: note.end, pitch: note.pitch }
  const move = (moveEvent: PointerEvent) => {
    const position = pointerPosition(moveEvent)
    if (!drag.value) return
    if (resizing) drag.value = { ...drag.value, end: Math.max(note.start + 0.03, snap(position.time, moveEvent.altKey)) }
    else {
      const start = Math.max(0, snap(position.time - offset, moveEvent.altKey))
      drag.value = { ...drag.value, start, end: start + (note.end - note.start), pitch: Math.min(127, Math.max(0, position.pitch)) }
    }
  }
  const stop = () => {
    canvas.value?.removeEventListener('pointermove', move)
    canvas.value?.removeEventListener('pointerup', stop)
    const result = drag.value
    drag.value = null
    if (!result || (result.start === note.start && result.end === note.end && result.pitch === note.pitch)) return
    void apply('note.update', {
      trackKey: track.value!.key, match: { pitch: note.pitch, start: note.start },
      changes: { start: round(result.start), end: round(result.end), pitch: result.pitch },
    })
  }
  canvas.value!.addEventListener('pointermove', move)
  canvas.value!.addEventListener('pointerup', stop)
}

function round(value: number): number {
  return Math.round(value * 1000) / 1000
}

function onHover(event: PointerEvent): void {
  if (drag.value) return
  const { time, pitch, x } = pointerPosition(event)
  hoveredId.value = x < 0 ? null : noteAt(time, pitch)?.id ?? null
}

function onDoubleClick(event: MouseEvent): void {
  if (!editing.value || !track.value) return
  const { time, pitch, x } = pointerPosition(event)
  if (x < 0 || noteAt(time, pitch)) return
  const start = snap(time, event.altKey)
  const length = sixteenth.value ? sixteenth.value * 2 : 0.25
  void apply('note.add', { trackKey: track.value.key, note: { start: round(start), end: round(start + length), pitch, velocity: 80 } })
}

function onKey(event: KeyboardEvent): void {
  const note = selectedNote.value
  if (!editing.value || !note || !track.value) return
  if (event.key === 'Delete' || event.key === 'Backspace') {
    event.preventDefault()
    selectedId.value = null
    void apply('note.delete', { trackKey: track.value.key, match: { pitch: note.pitch, start: note.start } })
  } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
    event.preventDefault()
    const pitch = note.pitch + (event.key === 'ArrowUp' ? 1 : -1)
    void apply('note.update', { trackKey: track.value.key, match: { pitch: note.pitch, start: note.start }, changes: { pitch } })
  }
}

/** Open around the middle of the track's register. */
async function centreRegister(): Promise<void> {
  await nextTick()
  if (!scroller.value || !notes.value.length) return
  const sorted = notes.value.map((note) => note.pitch).sort((a, b) => a - b)
  const median = sorted[Math.floor(sorted.length / 2)]!
  scroller.value.scrollTop = yOf(median) - scroller.value.clientHeight / 2
}

// Without a timeline above, the roll measures itself so the notes fill the lab.
let observer: ResizeObserver | null = null

function measureOwnWidth(): void {
  if (!scroller.value) return
  workspace.laneWidth = Math.max(200, scroller.value.clientWidth - KEYS_WIDTH)
  // Taller lab than the register needs: first make the rows taller (capped), then show more keys instead of empty space.
  const height = scroller.value.clientHeight
  rowHeight.value = Math.max(BASE_ROW, Math.min(MAX_ROW, Math.floor(height / usedRows.value)))
  extraRows.value = Math.max(0, Math.floor(height / rowHeight.value) - usedRows.value)
}

onMounted(centreRegister)
onBeforeUnmount(() => observer?.disconnect())
// The scroller only exists once the track has notes, so follow the element rather than the mount.
watch(scroller, (element) => {
  observer?.disconnect()
  if (props.aligned || !element) return
  observer = new ResizeObserver(measureOwnWidth)
  observer.observe(element)
  measureOwnWidth()
})
watch(() => track.value?.key, centreRegister)
// A track with another register needs another row height.
watch(usedRows, () => {
  if (!props.aligned) measureOwnWidth()
})
</script>

<template>
  <div class="piano">
    <p v-if="!tracksWithNotes.length" class="meta empty">{{ t('detail.noTracks') }}</p>
    <div v-else class="toolbar">
      <label class="field inline">
        <span>{{ t('detail.track') }}</span>
        <select class="input" :value="track?.key" @change="workspace.detailTrackKey = ($event.target as HTMLSelectElement).value">
          <option v-for="item in tracksWithNotes" :key="item.key" :value="item.key">{{ item.label }}</option>
        </select>
      </label>
      <button class="btn small" :aria-pressed="quantized" :disabled="!sixteenth" :title="t('detail.quantizeHint')" @click="quantized = !quantized">{{ t('detail.quantize') }}</button>
      <button class="btn small" :aria-pressed="editing" @click="editing = !editing">{{ t('detail.edit') }}</button>
      <span v-if="editing" class="meta">{{ t('detail.editHint') }}</span>
      <span v-if="selectedNote" class="meta num selected-note">
        {{ pitchName(selectedNote.pitch) }} · {{ formatTime(selectedNote.start, 2) }} · {{ (selectedNote.end - selectedNote.start).toFixed(2) }} s ·
        {{ t('detail.confidence') }} {{ selectedNote.confidence == null ? t('detail.noConfidence') : selectedNote.confidence.toFixed(2) }} ·
        {{ selectedNote.corrected ? t('track.sources.user') : selectedNote.source }}
      </span>
    </div>
    <p v-if="tracksWithNotes.length && (!track || !notes.length)" class="meta empty">{{ track ? t('detail.noNotes') : t('detail.chooseTrack') }}</p>
    <template v-else-if="track && notes.length">
      <div ref="scroller" class="scroll" :class="{ aligned }">
        <canvas
          ref="canvas" tabindex="0" :class="{ editing }" data-help="chart.piano-roll" :data-ctx-track="track.key" :style="{ width: `${width}px`, height: `${height}px` }" role="img" :aria-label="description"
          @pointerdown="onPointerDown" @pointermove="onHover" @pointerleave="hoveredId = null" @dblclick="onDoubleClick" @keydown="onKey"
        />
      </div>
      <DataTable :caption="description" :columns="[t('detail.pitch'), t('detail.start'), t('detail.duration'), t('detail.confidence'), t('detail.source')]" :rows="tableRows" />
    </template>
  </div>
</template>

<style scoped lang="scss">
.piano {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
}

.field.inline {
  display: flex;
  align-items: center;
  gap: 6px;

  .input {
    width: auto;
    min-height: 28px;
    padding: 2px 26px 2px 8px;
  }
}

.selected-note {
  margin-left: auto;
}

.scroll {
  flex: 1;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  border-top: 1px solid var(--border);

  &.aligned {
    margin-left: calc(var(--header-width, 220px) - 44px);
  }
}

canvas {
  display: block;

  &.editing {
    cursor: pointer;
  }
}

.empty {
  padding: 16px;
}
</style>
