<script setup lang="ts">
/**
 * Sound Lab: how one source evolves over the whole region (windows), and a detailed reading — spectrogram,
 * spectrum, envelope, stereo — of up to 45 s that the user moves by choosing a window of the evolution.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import { useCanvas } from '@/composables/useCanvas'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab, useWidth } from '@/studio/useLab'
import { cssColor } from '@/utils/canvas'

interface SonorityData {
  start: number
  end: number
  label: string
  spectrogram: { bins: number; frames: number; minHz: number; maxHz: number; data: number[][] }
  measurements: Record<string, number>
  bands: { hz: number; db: number }[]
  spectrum: { hz: number[]; db: number[] }
  envelope: { stepSeconds: number; db: number[] }
  hypotheses: { id: string; text: string; confidence: string }[]
  detail: { start: number; end: number }
  evolution: {
    windows: EvolutionWindow[]
    coverage: { regionSeconds: number; windowSeconds: number; sampledSeconds: number; share: number }
  }
}
interface EvolutionWindow { start: number; end: number; centroidHz: number | null; flatness: number | null; rmsDb: number }

const STRIP_HEIGHT = 56
const BASE_CANVAS = 220
const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const canvas = ref<HTMLCanvasElement>()
const width = useWidth(host)

const audioTracks = computed(() => lab.song.tracks.filter((track) => track.hasAudio))
const trackKey = computed(() => ((props.pane.params?.trackKey as string[] | string | undefined) ?? 'original').toString())
const detailTime = computed(() => (props.pane.params?.time as number | undefined) ?? undefined)
const params = computed(() => ({ ...lab.regionParams.value, trackKey: trackKey.value, time: detailTime.value }))
const sonority = useAnalysis<SonorityData>('sonority', params)
const mode = computed(() => props.pane.mode ?? 'spectrogram')
const measurements = computed(() => Object.entries(sonority.data.value?.measurements ?? {}))
const windows = computed(() => sonority.data.value?.evolution.windows ?? [])
const coverage = computed(() => sonority.data.value?.evolution.coverage ?? null)
const detail = computed(() => sonority.data.value?.detail ?? null)
const centroidRange = computed(() => {
  const values = windows.value.map((w) => w.centroidHz).filter((v): v is number => v !== null)
  return { low: Math.min(...values, 0), high: Math.max(...values, 1) }
})
const rmsRange = computed(() => {
  const values = windows.value.map((w) => w.rmsDb)
  return { low: Math.min(...values, -60), high: Math.max(...values, -59) }
})

function drawSpectrogram(context: CanvasRenderingContext2D, w: number, h: number, data: SonorityData): void {
  // data[bin][frame], bin 0 = lowest frequency; it is drawn with the lows at the bottom.
  const rows = data.spectrogram.data
  const frames = rows[0]?.length ?? 0
  if (!rows.length || !frames) return
  const image = context.createImageData(frames, rows.length)
  const accent = hex(cssColor('--accent'))
  rows.forEach((row, bin) => row.forEach((value, fx) => {
    const offset = ((rows.length - 1 - bin) * frames + fx) * 4
    const v = value / 255
    image.data.set([accent[0] * v, accent[1] * v, accent[2] * v + 20 * (1 - v), 255], offset)
  }))
  const off = new OffscreenCanvas(frames, rows.length)
  off.getContext('2d')!.putImageData(image, 0, 0)
  context.imageSmoothingEnabled = true
  context.drawImage(off, 0, 0, w, h)
}

function drawLine(context: CanvasRenderingContext2D, w: number, h: number, values: number[], color: string): void {
  const finite = values.filter(Number.isFinite)
  const low = Math.min(...finite)
  const high = Math.max(...finite)
  context.strokeStyle = cssColor(color)
  context.lineWidth = 1.5
  context.beginPath()
  values.forEach((value, i) => {
    const px = (i / Math.max(values.length - 1, 1)) * w
    const py = h - 4 - ((Number.isFinite(value) ? value - low : 0) / Math.max(high - low, 1)) * (h - 8)
    if (i === 0) context.moveTo(px, py)
    else context.lineTo(px, py)
  })
  context.stroke()
}

function hex(color: string): [number, number, number] {
  const value = color.replace('#', '')
  return [0, 2, 4].map((i) => parseInt(value.slice(i, i + 2), 16) || 0) as [number, number, number]
}

/** The detailed reading grows with the free height; the evolution strip and the measurements keep their room. */
const canvasHeight = computed(() => Math.round(BASE_CANVAS * lab.fit(BASE_CANVAS, 2.2, 340)))

useCanvas(canvas, width, canvasHeight, (context, w, h) => {
  const data = sonority.data.value
  if (!data) return
  if (mode.value === 'spectrogram') drawSpectrogram(context, w, h, data)
  else if (mode.value === 'spectrum') drawLine(context, w, h, data.spectrum.db, '--family-melody')
  else if (mode.value === 'envelope') drawLine(context, w, h, data.envelope.db, '--family-pulse')
  else drawStereo(context, w, h, data.measurements)
})

/** Stereo mode: correlation from -1 (opposed) to +1 (mono), and how loud the sides are against the centre. */
function drawStereo(context: CanvasRenderingContext2D, w: number, h: number, m: Record<string, number>): void {
  const correlation = m.stereoCorrelation ?? 0
  context.fillStyle = cssColor('--grid-strong')
  context.fillRect(20, h / 2 - 1, w - 40, 2)
  context.fillStyle = cssColor('--family-counterpoint')
  context.beginPath()
  context.arc(20 + ((correlation + 1) / 2) * (w - 40), h / 2, 8, 0, Math.PI * 2)
  context.fill()
  context.fillStyle = cssColor('--text-2')
  context.font = '11px Inter Variable, sans-serif'
  context.fillText('−1', 14, h / 2 + 24)
  context.fillText('0', w / 2 - 3, h / 2 + 24)
  context.fillText('+1 mono', w - 60, h / 2 + 24)
}

function chooseTrack(event: Event): void {
  lab.studio.updatePane(props.index, { params: { trackKey: (event.target as HTMLSelectElement).value } })
}

function windowX(window: EvolutionWindow, w: number): { x: number; width: number } {
  const region = sonority.data.value!
  const span = Math.max(region.end - region.start, 1e-6)
  const x = ((window.start - region.start) / span) * w
  return { x, width: Math.max(1, ((window.end - window.start) / span) * w - 1) }
}

function rmsHeight(window: EvolutionWindow): number {
  const { low, high } = rmsRange.value
  return Math.max(1, ((window.rmsDb - low) / Math.max(high - low, 1)) * (STRIP_HEIGHT - 4))
}

function centroidPath(w: number): string {
  const { low, high } = centroidRange.value
  return windows.value
    .filter((window) => window.centroidHz !== null)
    .map((window, i) => {
      const { x, width } = windowX(window, w)
      const y = STRIP_HEIGHT - 2 - ((window.centroidHz! - low) / Math.max(high - low, 1)) * (STRIP_HEIGHT - 6)
      return `${i ? 'L' : 'M'}${(x + width / 2).toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
}

function inDetail(window: EvolutionWindow): boolean {
  return !!detail.value && window.start < detail.value.end && window.end > detail.value.start
}

function chooseWindow(window: EvolutionWindow): void {
  lab.studio.updatePane(props.index, { params: { trackKey: trackKey.value, time: window.start } })
}

function windowTitle(window: EvolutionWindow): string {
  return t('studio.sound.windowTitle', {
    start: window.start.toFixed(1), end: window.end.toFixed(1), centroid: window.centroidHz ?? '—', rms: window.rmsDb,
  })
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="sonority.loading.value" :error="sonority.error.value" :findings="sonority.findings.value"
    :limitations="sonority.limitations.value" @retry="sonority.reload"
  >
    <template #tools>
      <select class="input" :value="trackKey" :aria-label="t('studio.sound.source')" @change="chooseTrack">
        <option v-for="track in audioTracks" :key="track.key" :value="track.key">{{ track.label }}</option>
      </select>
    </template>
    <div ref="host" class="sound">
      <section v-if="windows.length > 1 && width" class="evolution" :aria-label="t('studio.sound.evolution')">
        <h3 class="meta label">{{ t('studio.sound.evolution') }}</h3>
        <svg :width="width" :height="STRIP_HEIGHT" role="img" :aria-label="t('studio.sound.evolutionAria')">
          <rect
            v-for="window in windows" :key="window.start" :x="windowX(window, width).x" :y="STRIP_HEIGHT - rmsHeight(window)"
            :width="windowX(window, width).width" :height="rmsHeight(window)" class="rms hit" :class="{ detail: inDetail(window) }"
            @click="chooseWindow(window)"
          >
            <title>{{ windowTitle(window) }}</title>
          </rect>
          <path :d="centroidPath(width)" class="centroid" />
        </svg>
        <p class="meta">
          {{ t('studio.sound.evolutionLegend') }}
          <template v-if="coverage"> · {{ t('studio.sound.coverage', { window: coverage.windowSeconds, share: Math.round(coverage.share * 100) }) }}</template>
        </p>
      </section>
      <p v-if="detail && sonority.data.value && (detail.start > sonority.data.value.start || detail.end < sonority.data.value.end)" class="meta">
        {{ t('studio.sound.detail', { start: detail.start.toFixed(1), end: detail.end.toFixed(1) }) }}
      </p>
      <canvas ref="canvas" :style="{ width: `${width}px`, height: `${canvasHeight}px` }" role="img" :aria-label="t(`studio.modes.${mode}`)" />
      <p v-if="mode === 'spectrogram' && sonority.data.value" class="meta num axis">
        {{ Math.round(sonority.data.value.spectrogram.minHz) }} Hz – {{ Math.round(sonority.data.value.spectrogram.maxHz) }} Hz · {{ t('studio.sound.logAxis') }}
      </p>
      <div class="cols">
        <dl class="measures">
          <template v-for="[key, value] in measurements" :key="key">
            <dt class="meta">{{ t(`studio.sound.m.${key}`) }}</dt>
            <dd class="num">{{ value }}</dd>
          </template>
        </dl>
        <ul class="hypotheses">
          <li v-for="item in sonority.data.value?.hypotheses ?? []" :key="item.id">
            <span class="kind hypothesis">{{ t('studio.kinds.inference') }} · {{ item.confidence }}</span> {{ item.text }}
          </li>
        </ul>
      </div>
      <button v-if="detail" class="btn small" @click="lab.listen(detail, trackKey === 'original' ? [] : [trackKey])">{{ t('studio.lab.listen') }}</button>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.sound { display: grid; gap: var(--space-2); justify-items: start; }
canvas { display: block; border-radius: var(--radius-s); background: var(--ws); }
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: var(--space-4); width: 100%; }
.measures { display: grid; grid-template-columns: auto auto; gap: 2px var(--space-3); margin: 0; dd { margin: 0; } }
.hypotheses { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.evolution { display: grid; gap: 4px; width: 100%; }
.label { margin: 0; text-transform: uppercase; letter-spacing: 0.04em; }
.rms { fill: var(--panel-2); &.detail { fill: var(--accent-soft); } &:hover { fill: var(--raised); } }
.centroid { fill: none; stroke: var(--family-melody); stroke-width: 1.5; pointer-events: none; }
.hit { cursor: pointer; }
</style>
