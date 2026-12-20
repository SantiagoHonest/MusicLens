<script setup lang="ts">
/** Bars when the meter is reliable, seconds otherwise. Drag to set the A/B loop, click to move the cursor. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useCanvas } from '@/composables/useCanvas'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { cssColor } from '@/utils/canvas'
import { formatTime, snapToBeat } from '@/utils/time'

const HEIGHT = 26
const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const canvas = ref<HTMLCanvasElement>()
const width = computed(() => workspace.laneWidth)

/** Step between labelled seconds so labels stay ~70 px apart. */
function secondStep(pxPerSecond: number): number {
  return [0.5, 1, 2, 5, 10, 15, 30, 60, 120].find((step) => step * pxPerSecond >= 70) ?? 300
}

function drawSeconds(context: CanvasRenderingContext2D, height: number): void {
  const step = secondStep(workspace.pxPerSecond)
  const first = Math.floor(workspace.viewStart / step) * step
  for (let time = first; time <= workspace.viewEnd; time += step) {
    const x = Math.round(workspace.timeToX(time)) + 0.5
    context.fillRect(x, height - 8, 1, 8)
    context.fillText(formatTime(time, step < 1 ? 1 : 0), x + 4, 12)
  }
}

function drawBars(context: CanvasRenderingContext2D, height: number): void {
  const downbeats = song.beats.filter((beat) => beat.downbeat)
  const barPixels = downbeats.length > 1 ? (song.duration / downbeats.length) * workspace.pxPerSecond : 100
  const every = [1, 2, 4, 8, 16, 32].find((n) => n * barPixels >= 44) ?? 64
  downbeats.forEach((beat, index) => {
    if (beat.time < workspace.viewStart - 1 || beat.time > workspace.viewEnd) return
    const x = Math.round(workspace.timeToX(beat.time)) + 0.5
    const labelled = index % every === 0
    context.fillRect(x, labelled ? height - 12 : height - 5, 1, labelled ? 12 : 5)
    if (labelled) context.fillText(String(index + 1), x + 4, 12)
  })
}

useCanvas(canvas, width, HEIGHT, (context, w, h) => {
  context.font = '11px -apple-system, system-ui, sans-serif'
  const loop = player.loop
  if (loop) {
    context.fillStyle = cssColor('--loop')
    const x = workspace.timeToX(loop.start)
    context.fillRect(x, 0, workspace.timeToX(loop.end) - x, h)
    context.fillStyle = cssColor('--accent')
    context.fillRect(x, 0, workspace.timeToX(loop.end) - x, player.loopEnabled ? 3 : 1)
  }
  context.fillStyle = cssColor('--text-2')
  if (song.hasBars) drawBars(context, h)
  else drawSeconds(context, h)
  context.fillStyle = cssColor('--border')
  context.fillRect(0, h - 1, w, 1)
})

function timeAt(event: PointerEvent): number {
  const box = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const time = workspace.xToTime(event.clientX - box.left)
  const snapped = event.altKey ? time : snapToBeat(song.beats, time, 8 / workspace.pxPerSecond)
  return Math.min(song.duration, Math.max(0, snapped))
}

function startDrag(event: PointerEvent): void {
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  const anchor = timeAt(event)
  let moved = false
  const move = (moveEvent: PointerEvent) => {
    const time = timeAt(moveEvent)
    if (Math.abs(time - anchor) * workspace.pxPerSecond < 4) return
    moved = true
    void player.setLoop({ start: Math.min(anchor, time), end: Math.max(anchor, time) })
  }
  const stop = () => {
    target.removeEventListener('pointermove', move)
    target.removeEventListener('pointerup', stop)
    if (!moved) void player.seek(anchor)
  }
  target.addEventListener('pointermove', move)
  target.addEventListener('pointerup', stop)
}
</script>

<template>
  <div class="ruler" :title="song.hasBars ? t('workspace.bars') : t('workspace.noBars')" @pointerdown="startDrag">
    <canvas ref="canvas" :style="{ width: `${width}px`, height: `${HEIGHT}px` }" role="img" :aria-label="song.hasBars ? t('workspace.bars') : t('workspace.seconds')" />
  </div>
</template>

<style scoped>
.ruler {
  height: 26px;
  cursor: text;
  touch-action: none;
}

canvas {
  display: block;
}
</style>
