<script setup lang="ts">
/**
 * The whole song in one strip: sections, overall level and the visible window. Drag to navigate; in `select` mode
 * (the labs) dragging marks the region every lab studies.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useCanvas } from '@/composables/useCanvas'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { cssColor } from '@/utils/canvas'

const props = withDefaults(defineProps<{ width?: number; mode?: 'navigate' | 'select' }>(), { width: 0, mode: 'navigate' })
const HEIGHT = 30
const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const canvas = ref<HTMLCanvasElement>()
const width = computed(() => props.width || workspace.laneWidth)
const scale = computed(() => width.value / Math.max(song.duration, 1))

useCanvas(canvas, width, HEIGHT, (context, w, h) => {
  const families = [...new Set(song.sections.map((s) => s.label.replace(/'+$/, '')))]
  const tones = ['--accent', '--role-pulso', '--role-base', '--role-ritmo'].map(cssColor)
  context.globalAlpha = 0.3
  for (const section of song.sections) {
    context.fillStyle = tones[families.indexOf(section.label.replace(/'+$/, '')) % 4]!
    context.fillRect(section.start * scale.value, 0, (section.end - section.start) * scale.value - 1, h)
  }
  context.globalAlpha = 1
  const peaks = song.peaks.get('original')
  const level = peaks?.levels.at(-1)
  if (peaks && level) {
    context.fillStyle = cssColor('--text-2')
    const perPixel = (level.data.length / 2) / w
    for (let x = 0; x < w; x++) {
      let high = 0
      for (let index = Math.floor(x * perPixel); index < Math.floor((x + 1) * perPixel) + 1; index++) high = Math.max(high, level.data[index * 2 + 1] ?? 0)
      const bar = (high / 127) * (h - 8)
      context.fillRect(x, h - 4 - bar, 1, bar)
    }
  }
  const frame = props.mode === 'select' ? workspace.selection : { start: workspace.viewStart, end: workspace.viewEnd }
  if (frame) {
    context.strokeStyle = cssColor('--focus')
    context.lineWidth = 1.5
    context.strokeRect(frame.start * scale.value + 0.75, 0.75, Math.max(4, (frame.end - frame.start) * scale.value) - 1.5, h - 1.5)
  }
  context.fillStyle = cssColor('--text')
  context.fillRect(player.position * scale.value, 0, 1, h)
})

function startDrag(event: PointerEvent): void {
  if (props.mode === 'select') return startSelection(event)
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  const box = target.getBoundingClientRect()
  const visible = workspace.viewEnd - workspace.viewStart
  const center = (clientX: number) => workspace.scrollTo((clientX - box.left) / scale.value - visible / 2, song.duration)
  center(event.clientX)
  const move = (moveEvent: PointerEvent) => center(moveEvent.clientX)
  const stop = () => {
    target.removeEventListener('pointermove', move)
    target.removeEventListener('pointerup', stop)
  }
  target.addEventListener('pointermove', move)
  target.addEventListener('pointerup', stop)
}

/** Select mode: press, drag and release to mark a region (a click without dragging clears it). */
function startSelection(event: PointerEvent): void {
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  const box = target.getBoundingClientRect()
  const timeAt = (clientX: number) => Math.min(song.duration, Math.max(0, (clientX - box.left) / scale.value))
  const anchor = timeAt(event.clientX)
  const move = (moveEvent: PointerEvent) => {
    const time = timeAt(moveEvent.clientX)
    workspace.select({ start: Math.min(anchor, time), end: Math.max(anchor, time) }, workspace.selectedTrackKeys)
  }
  const stop = (upEvent: PointerEvent) => {
    if (Math.abs(timeAt(upEvent.clientX) - anchor) < 0.2) workspace.select(null)
    target.removeEventListener('pointermove', move)
    target.removeEventListener('pointerup', stop)
  }
  target.addEventListener('pointermove', move)
  target.addEventListener('pointerup', stop)
}
</script>

<template>
  <div class="overview" :class="mode" :aria-label="t('workspace.overview')" role="img" @pointerdown="startDrag">
    <canvas ref="canvas" :style="{ width: `${width}px`, height: `${HEIGHT}px` }" />
  </div>
</template>

<style scoped lang="scss">
.overview {
  height: 30px;
  cursor: grab;

  &.select {
    cursor: crosshair;
  }
  touch-action: none;
}

canvas {
  display: block;
}
</style>
