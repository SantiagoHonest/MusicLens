<script setup lang="ts">
/** One track drawn on canvas: waveform (audio view) or note blocks (MIDI view), with activity and grid. */
import { computed, ref } from 'vue'
import type { Note, Peaks, Track } from '@/api/types'
import { useCanvas } from '@/composables/useCanvas'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore, type View } from '@/stores/workspace'
import { cssColor } from '@/utils/canvas'
import { mainRole, roleColor } from '@/utils/music'

const props = defineProps<{ track: Track; height: number; view: View; dimmed: boolean }>()
const song = useSongStore()
const workspace = useWorkspaceStore()
const canvas = ref<HTMLCanvasElement>()
const width = computed(() => workspace.laneWidth)

const notes = computed(() => song.notes.get(props.track.key) ?? [])
const peaks = computed(() => song.peaks.get(props.track.key))
const showWave = computed(() => props.view !== 'midi' && Boolean(peaks.value))
const pitchRange = computed(() => {
  if (!notes.value.length) return { low: 48, high: 72 }
  let low = 127
  let high = 0
  for (const note of notes.value) {
    low = Math.min(low, note.pitch)
    high = Math.max(high, note.pitch)
  }
  return { low: low - 1, high: high + 1 }
})

function drawGrid(context: CanvasRenderingContext2D, h: number): void {
  context.fillStyle = cssColor('--grid')
  for (const beat of song.beats) {
    if (!beat.downbeat || beat.time < workspace.viewStart || beat.time > workspace.viewEnd) continue
    context.fillRect(Math.round(workspace.timeToX(beat.time)), 0, 1, h)
  }
}

function drawActivity(context: CanvasRenderingContext2D, h: number, color: string): void {
  context.fillStyle = color
  context.globalAlpha = 0.07
  for (const region of props.track.activity.regions) {
    const x = workspace.timeToX(region.start)
    context.fillRect(x, 0, workspace.timeToX(region.end) - x, h)
  }
  context.globalAlpha = 1
}

/** The coarsest peak level that still gives at least one peak per pixel. */
function pickLevel(data: Peaks): Peaks['levels'][number] | undefined {
  const secondsPerPixel = 1 / workspace.pxPerSecond
  const fitting = data.levels.filter((level) => level.samplesPerPeak / data.sampleRate <= secondsPerPixel)
  return fitting.at(-1) ?? data.levels[0]
}

function drawWave(context: CanvasRenderingContext2D, w: number, h: number, color: string): void {
  const data = peaks.value!
  const level = pickLevel(data)
  if (!level) return
  const peaksPerSecond = data.sampleRate / level.samplesPerPeak
  const middle = h / 2
  const scale = (h / 2 - 3) / 127
  context.fillStyle = color
  for (let x = 0; x < w; x++) {
    const first = Math.floor(workspace.xToTime(x) * peaksPerSecond)
    const last = Math.max(first + 1, Math.floor(workspace.xToTime(x + 1) * peaksPerSecond))
    let low = 0
    let high = 0
    for (let index = Math.max(first, 0); index < last; index++) {
      low = Math.min(low, level.data[index * 2] ?? 0)
      high = Math.max(high, level.data[index * 2 + 1] ?? 0)
    }
    if (high - low > 0) context.fillRect(x, middle - high * scale, 1, Math.max(1, (high - low) * scale))
  }
}

function drawNotes(context: CanvasRenderingContext2D, h: number, color: string, list: Note[]): void {
  const { low, high } = pitchRange.value
  const rowHeight = Math.max(1.5, Math.min(6, (h - 6) / (high - low + 1)))
  const span = h - 6 - rowHeight
  context.fillStyle = color
  for (const note of list) {
    if (note.end < workspace.viewStart || note.start > workspace.viewEnd) continue
    const x = workspace.timeToX(note.start)
    const y = 3 + span * (1 - (note.pitch - low) / Math.max(1, high - low))
    // Opacity follows the model's confidence when it reports one.
    context.globalAlpha = note.confidence == null ? 0.9 : 0.35 + 0.6 * note.confidence
    context.fillRect(x, y, Math.max(1.5, workspace.timeToX(note.end) - x - 0.5), rowHeight)
  }
  context.globalAlpha = 1
}

function drawRange(context: CanvasRenderingContext2D, h: number, token: string, range: { start: number; end: number } | null): void {
  if (!range) return
  context.fillStyle = cssColor(token)
  const x = workspace.timeToX(range.start)
  context.fillRect(x, 0, workspace.timeToX(range.end) - x, h)
}

useCanvas(canvas, width, computed(() => props.height), (context, w, h) => {
  const color = cssColor(roleColor(mainRole(props.track)))
  drawGrid(context, h)
  drawActivity(context, h, color)
  context.globalAlpha = props.dimmed ? 0.35 : 1
  if (showWave.value) drawWave(context, w, h, color)
  else drawNotes(context, h, color, notes.value)
  // In the audio view, a short track also shows its notes on top of the waveform when expanded.
  if (showWave.value && h > 60 && notes.value.length) {
    context.globalAlpha = 0.55
    drawNotes(context, h, cssColor('--text'), notes.value)
  }
  context.globalAlpha = 1
  const selected = !workspace.selectedTrackKeys.length || workspace.selectedTrackKeys.includes(props.track.key)
  if (selected) drawRange(context, h, '--selection', workspace.selection)
  drawRange(context, h, '--loop', workspace.highlight)
  context.fillStyle = cssColor('--border')
  context.fillRect(0, h - 1, w, 1)
})
</script>

<template>
  <canvas ref="canvas" class="lane" :style="{ width: `${width}px`, height: `${height}px` }" aria-hidden="true" />
</template>

<style scoped>
.lane {
  display: block;
}
</style>
