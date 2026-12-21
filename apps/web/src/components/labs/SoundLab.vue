<script setup lang="ts">
/** Sound Lab: spectrogram, average spectrum, envelope and stereo image of one source over a short region. */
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
}

const MAX_SECONDS = 45
const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const canvas = ref<HTMLCanvasElement>()
const width = useWidth(host)

const audioTracks = computed(() => lab.song.tracks.filter((track) => track.hasAudio))
const trackKey = computed(() => ((props.pane.params?.trackKey as string[] | string | undefined) ?? 'original').toString())
/** The analyzer works on at most 45 s: a longer region is cut from its start. */
const params = computed(() => {
  const { start, end } = lab.regionParams.value
  return { start, end: Math.min(end, start + MAX_SECONDS), trackKey: trackKey.value }
})
const sonority = useAnalysis<SonorityData>('sonority', params)
const mode = computed(() => props.pane.mode ?? 'spectrogram')
const measurements = computed(() => Object.entries(sonority.data.value?.measurements ?? {}))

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

useCanvas(canvas, width, 220, (context, w, h) => {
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
      <p v-if="lab.region.value.end - lab.region.value.start > MAX_SECONDS" class="notice">{{ t('studio.sound.cut', { s: MAX_SECONDS }) }}</p>
      <canvas ref="canvas" :style="{ width: `${width}px`, height: '220px' }" role="img" :aria-label="t(`studio.modes.${mode}`)" />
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
      <button class="btn small" @click="lab.listen({ start: params.start, end: params.end }, trackKey === 'original' ? [] : [trackKey])">{{ t('studio.lab.listen') }}</button>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.sound { display: grid; gap: var(--space-2); justify-items: start; }
canvas { display: block; border-radius: var(--radius-s); background: var(--ws); }
.cols { display: grid; grid-template-columns: minmax(200px, 1fr) 2fr; gap: var(--space-4); width: 100%; }
.measures { display: grid; grid-template-columns: auto auto; gap: 2px var(--space-3); margin: 0; dd { margin: 0; } }
.hypotheses { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
</style>
