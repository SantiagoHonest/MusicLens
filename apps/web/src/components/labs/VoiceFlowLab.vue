<script setup lang="ts">
/** Voice Flow: trajectories of the separated voices and how each pair moves (parallel, similar, contrary, oblique). */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import { useCanvas } from '@/composables/useCanvas'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { cssColor, withAlpha } from '@/utils/canvas'

interface Voice { id: string; trackKey: string; label: string; family: string; notes: { start: number; end: number; pitch: number }[]; register: { low: number; high: number } }
interface Relationship {
  voices: [string, string]
  samples: number
  motion: Record<'parallel' | 'similar' | 'contrary' | 'oblique', { count: number; share: number; label: string }>
  crossings: number[]
  perfectParallels: number[]
  rhythmicIndependence: number
  alternationShare: number
  sentences: string[]
}
interface VoicesData { voices: Voice[]; relationships: Relationship[] }

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const canvas = ref<HTMLCanvasElement>()
const width = useWidth(host)
const pair = ref<string | null>(null)

const voices = useAnalysis<VoicesData>('voices', lab.regionParams)
const chosen = computed(() => new Set((props.pane.params?.voices as string[] | undefined) ?? []))
const shownVoices = computed(() => (voices.data.value?.voices ?? []).filter((voice) => !chosen.value.size || chosen.value.has(voice.id)))
const relationships = computed(() => (voices.data.value?.relationships ?? []).filter((r) => r.samples > 0 && (!chosen.value.size || r.voices.every((id) => chosen.value.has(id)))))
const selectedPair = computed(() => relationships.value.find((r) => r.voices.join('|') === pair.value) ?? null)
// With several layers, "Voz única" alone is ambiguous: name the layer too.
const voiceLabel = computed(() => {
  const all = voices.data.value?.voices ?? []
  const severalLayers = new Set(all.map((voice) => voice.trackKey)).size > 1
  return new Map(all.map((voice) => [voice.id, severalLayers ? `${lab.label(voice.trackKey)} · ${voice.label}` : voice.label]))
})
const motionKinds = ['parallel', 'similar', 'contrary', 'oblique'] as const
/** The trajectories grow with the free height; the legend and the pair table keep their room. */
const canvasHeight = computed(() => Math.round(240 * lab.fit(240, 2, 230)))

useCanvas(canvas, width, canvasHeight, (context, w, h) => {
  const all = shownVoices.value.flatMap((voice) => [voice.register.low, voice.register.high])
  if (!all.length) return
  const low = Math.min(...all) - 1
  const high = Math.max(...all) + 1
  const x = timeScale(lab.region.value, w)
  const y = (pitch: number) => h - 6 - ((pitch - low) / Math.max(high - low, 1)) * (h - 12)
  const focus = new Set(selectedPair.value?.voices ?? [])
  for (const voice of shownVoices.value) {
    const dim = (focus.size && !focus.has(voice.id)) || lab.faded(voice.trackKey)
    context.strokeStyle = withAlpha(cssColor(lab.color(voice.trackKey, voice.family)), dim ? 0.15 : 0.95)
    context.lineWidth = focus.has(voice.id) ? 2.5 : 1.5
    context.beginPath()
    voice.notes.forEach((note, i) => {
      if (i === 0) context.moveTo(x(note.start), y(note.pitch))
      else context.lineTo(x(note.start), y(note.pitch))
      context.lineTo(x(note.end), y(note.pitch))
    })
    context.stroke()
  }
  if (selectedPair.value && props.pane.params?.showMotion !== false) {
    context.fillStyle = cssColor('--danger')
    for (const time of selectedPair.value.perfectParallels) context.fillRect(x(time) - 1, 0, 2, h)
    context.fillStyle = cssColor('--warning')
    for (const time of selectedPair.value.crossings) context.fillRect(x(time) - 1, h - 10, 2, 10)
  }
})

function pairKey(r: Relationship): string {
  return r.voices.join('|')
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="voices.loading.value" :error="voices.error.value"
    :findings="voices.findings.value" :limitations="voices.limitations.value"
    :empty="voices.data.value && !voices.data.value.voices.length ? t('studio.voices.none') : null" @retry="voices.reload"
  >
    <div ref="host" class="flow">
      <canvas v-show="pane.mode !== 'intervals'" ref="canvas" :style="{ width: `${width}px`, height: `${canvasHeight}px` }" role="img" :aria-label="t('studio.voices.aria')" />
      <p class="meta">
        <span class="kind inference">{{ t('studio.kinds.inference') }}</span> {{ t('studio.voices.inferred') }}
        <span class="legend-mark danger" /> {{ t('studio.voices.parallels') }} <span class="legend-mark warning" /> {{ t('studio.voices.crossings') }}
      </p>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr><th>{{ t('studio.voices.pair') }}</th><th v-for="kind in motionKinds" :key="kind">{{ t(`studio.voices.motion.${kind}`) }}</th><th>{{ t('studio.voices.independence') }}</th></tr>
          </thead>
          <tbody>
            <tr v-for="r in relationships" :key="pairKey(r)" class="pair-row" :class="{ on: pair === pairKey(r) }" tabindex="0" @click="pair = pair === pairKey(r) ? null : pairKey(r)">
              <td>{{ voiceLabel.get(r.voices[0]) }} · {{ voiceLabel.get(r.voices[1]) }}</td>
              <td v-for="kind in motionKinds" :key="kind" class="num">{{ Math.round(r.motion[kind].share * 100) }} %</td>
              <td class="num">{{ Math.round(r.rhythmicIndependence * 100) }} %</td>
            </tr>
          </tbody>
        </table>
      </div>
      <ul v-if="selectedPair" class="sentences">
        <li v-for="sentence in selectedPair.sentences" :key="sentence">{{ sentence }}</li>
      </ul>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.flow { display: grid; gap: var(--space-2); min-width: 0; }
.table-scroll { overflow-x: auto; td:first-child { min-width: 150px; } }
canvas { display: block; }
.legend-mark { display: inline-block; width: 10px; height: 3px; margin-left: 8px; &.danger { background: var(--danger); } &.warning { background: var(--warning); } }
.pair-row { cursor: pointer; &.on td { background: var(--accent-soft); } }
.sentences { margin: 0; padding-left: 18px; color: var(--text-2); }
</style>
