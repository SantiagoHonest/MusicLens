<script setup lang="ts">
/**
 * Musical Weave: every voice as a thread over time. The mode decides what the vertical axis or the thread
 * thickness means (register, rhythm, intensity, function, contour, prominence).
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import { useCanvas } from '@/composables/useCanvas'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { cssColor, withAlpha } from '@/utils/canvas'
import { pitchName } from '@/utils/music'

interface VoiceNote { start: number; end: number; pitch: number }
interface Voice { id: string; trackKey: string; trackLabel: string; label: string; family: string; notes: VoiceNote[]; register: { low: number; high: number } }
interface VoicesData { voices: Voice[] }
interface LayersData {
  windows: [number, number][]
  layers: { key: string; label: string; family: string; functions: string[]; activity: number[]; onsetsPerSecond: number[]; prominence: { score: number } }[]
}

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

const host = ref<HTMLElement>()
const canvas = ref<HTMLCanvasElement>()
const width = useWidth(host)
const BASE_HEIGHT = 320
/** The weave uses the free height of the pane (up to twice its authored height). */
const height = computed(() => Math.round(BASE_HEIGHT * lab.fit(BASE_HEIGHT, 2, 90)))
const GUTTER = 44

const voices = useAnalysis<VoicesData>('voices', lab.regionParams)
const layers = useAnalysis<LayersData>('layers', lab.regionParams)

const mode = computed(() => props.pane.mode ?? 'register')
const simplified = computed(() => Boolean(props.pane.params?.simplified))
const pitchRange = computed(() => {
  const all = voices.data.value?.voices.flatMap((voice) => [voice.register.low, voice.register.high]) ?? [48, 72]
  return { low: Math.min(...all) - 2, high: Math.max(...all) + 2 }
})
const layerRows = computed(() => layers.data.value?.layers ?? [])
const legend = computed(() => (voices.data.value?.voices ?? []).map((voice) => ({ id: voice.id, label: `${voice.trackLabel} · ${voice.label}`, key: voice.trackKey })))

/** Register mode: one thread per voice, y = pitch. Simplified keeps only the outer voices of each track. */
function drawRegister(context: CanvasRenderingContext2D, w: number, h: number): void {
  const x = timeScale(lab.region.value, w - GUTTER)
  const { low, high } = pitchRange.value
  const y = (pitch: number) => h - 8 - ((pitch - low) / Math.max(high - low, 1)) * (h - 16)
  context.fillStyle = cssColor('--text-3')
  context.font = '10px JetBrains Mono Variable, monospace'
  for (let pitch = Math.ceil(low / 12) * 12; pitch <= high; pitch += 12) {
    context.fillText(pitchName(pitch), 2, y(pitch) + 3)
    context.fillStyle = cssColor('--grid')
    context.fillRect(GUTTER, y(pitch), w - GUTTER, 1)
    context.fillStyle = cssColor('--text-3')
  }
  const list = voices.data.value?.voices ?? []
  const shown = simplified.value ? list.filter((voice, _, all) => {
    const same = all.filter((other) => other.trackKey === voice.trackKey)
    return same[0] === voice || same.at(-1) === voice
  }) : list
  for (const voice of shown) {
    const color = cssColor(lab.color(voice.trackKey, voice.family))
    const alpha = lab.faded(voice.trackKey) ? 0.15 : 1
    context.strokeStyle = withAlpha(color, 0.55 * alpha)
    context.lineWidth = lab.emphasised(voice.trackKey) ? 2.5 : 1.25
    context.beginPath()
    voice.notes.forEach((note, i) => {
      const px = GUTTER + x(note.start)
      if (i === 0) context.moveTo(px, y(note.pitch))
      else context.lineTo(px, y(note.pitch))
      context.lineTo(GUTTER + x(note.end), y(note.pitch))
    })
    context.stroke()
    context.fillStyle = withAlpha(color, 0.9 * alpha)
    for (const note of voice.notes) context.fillRect(GUTTER + x(note.start), y(note.pitch) - 2, Math.max(2, x(note.end) - x(note.start)), 4)
  }
}

/** Value per window, for the layer modes. */
function layerValues(layer: LayersData['layers'][number]): number[] {
  if (mode.value === 'rhythm') {
    const max = Math.max(1, ...layer.onsetsPerSecond)
    return layer.onsetsPerSecond.map((value) => value / max)
  }
  if (mode.value === 'prominence') return layer.activity.map((value) => value * layer.prominence.score)
  return layer.activity
}

/** Layer modes: one band per layer, thickness = value. Function mode colours by family and writes the function. */
function drawLayers(context: CanvasRenderingContext2D, w: number, h: number): void {
  const data = layers.data.value
  if (!data) return
  const x = timeScale(lab.region.value, w - GUTTER)
  const row = h / Math.max(layerRows.value.length, 1)
  data.layers.forEach((layer, index) => {
    const centre = row * index + row / 2
    const color = cssColor(lab.color(layer.key, layer.family))
    const alpha = lab.faded(layer.key) ? 0.15 : 1
    context.fillStyle = withAlpha(color, 0.75 * alpha)
    layerValues(layer).forEach((value, i) => {
      const window = data.windows[i]!
      const thickness = Math.max(1, value * (row - 6))
      context.fillRect(GUTTER + x(window[0]), centre - thickness / 2, Math.max(1, x(window[1]) - x(window[0]) - 1), thickness)
    })
    context.fillStyle = cssColor('--text-2')
    context.font = '10.5px Inter Variable, sans-serif'
    const name = mode.value === 'function' ? (layer.functions[0] ? t(`functions.${layer.functions[0]}`) : '—') : layer.label
    context.fillText(name.slice(0, 7), 2, centre + 3)
  })
}

/** Contour mode: each voice's direction over time (up, down, repeat), normalised per voice. */
function drawContour(context: CanvasRenderingContext2D, w: number, h: number): void {
  const x = timeScale(lab.region.value, w - GUTTER)
  const list = voices.data.value?.voices ?? []
  const row = h / Math.max(list.length, 1)
  list.forEach((voice, index) => {
    const base = row * index + row / 2
    const color = cssColor(lab.color(voice.trackKey, voice.family))
    context.strokeStyle = withAlpha(color, lab.faded(voice.trackKey) ? 0.15 : 0.9)
    context.lineWidth = 1.5
    context.beginPath()
    const span = Math.max(voice.register.high - voice.register.low, 1)
    voice.notes.forEach((note, i) => {
      const py = base + row * 0.4 - ((note.pitch - voice.register.low) / span) * row * 0.8
      if (i === 0) context.moveTo(GUTTER + x(note.start), py)
      else context.lineTo(GUTTER + x(note.start), py)
    })
    context.stroke()
    context.fillStyle = cssColor('--text-2')
    context.fillText(voice.label.slice(0, 7), 2, base + 3)
  })
}

useCanvas(canvas, width, height, (context, w, h) => {
  if (mode.value === 'register') drawRegister(context, w, h)
  else if (mode.value === 'contour') drawContour(context, w, h)
  else drawLayers(context, w, h)
  const x = timeScale(lab.region.value, w - GUTTER)
  context.fillStyle = cssColor('--playhead')
  context.fillRect(GUTTER + x(lab.player.position), 0, 1, h)
})

function clickCanvas(event: MouseEvent): void {
  const rect = canvas.value!.getBoundingClientRect()
  const share = (event.clientX - rect.left - GUTTER) / Math.max(rect.width - GUTTER, 1)
  if (share >= 0) void lab.player.seek(lab.region.value.start + share * (lab.region.value.end - lab.region.value.start))
}

function reload(): void {
  void voices.reload()
  void layers.reload()
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="voices.loading.value || layers.loading.value" :error="voices.error.value ?? layers.error.value"
    :findings="[...voices.findings.value, ...layers.findings.value]" :limitations="[...voices.limitations.value, ...layers.limitations.value]" @retry="reload"
  >
    <template #tools>
      <label class="meta toggle"><input type="checkbox" :checked="simplified" @change="lab.studio.updatePane(index, { params: { simplified: !simplified } })"> {{ t('studio.weave.simplified') }}</label>
    </template>
    <div ref="host" class="weave">
      <canvas ref="canvas" :style="{ width: `${width}px`, height: `${height}px` }" role="img" :aria-label="t('studio.weave.aria', { mode: t(`studio.modes.${mode}`) })" @click="clickCanvas" />
      <div class="legend">
        <button v-for="item in legend" :key="item.id" class="chip" :aria-pressed="lab.emphasised(item.key)" @click="lab.selectTracks([item.key])">
          <span class="dot" :style="{ background: lab.color(item.key) }" />{{ item.label }}
        </button>
      </div>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.weave { width: 100%; }
canvas { display: block; cursor: crosshair; }
.legend { display: flex; flex-wrap: wrap; gap: 4px; margin-top: var(--space-2); }
.legend .chip { background: none; cursor: pointer; &[aria-pressed='true'] { border-color: var(--accent); color: var(--text); } }
.toggle { display: flex; align-items: center; gap: 4px; white-space: nowrap; }
</style>
