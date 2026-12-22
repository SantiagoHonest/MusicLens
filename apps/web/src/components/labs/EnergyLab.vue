<script setup lang="ts">
/** Energy Landscape: the factors that may make a passage feel more intense, and their (adjustable) composite. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'

interface Factor { id: string; label: string; kind: string; method: string; normalised: number[] }
interface EnergyData {
  windows: [number, number][]
  factors: Factor[]
  composite: { values: number[]; weights: Record<string, number>; note: string }
  peaks: { start: number; end: number; value: number }[]
}

const COLORS: Record<string, string> = {
  intensity: 'var(--family-melody)', density: 'var(--family-pulse)', rhythmicActivity: 'var(--family-percussion)',
  harmonicInstability: 'var(--family-harmony)', roughness: 'var(--danger)', registerSpan: 'var(--family-bass)',
  novelty: 'var(--family-counterpoint)', expectation: 'var(--family-voice)',
}
const BASE_ROW = 34
const BASE_COMPOSITE = 140
const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)
const weights = ref<Record<string, number>>({})

const params = computed(() => ({ ...lab.regionParams.value, ...(Object.keys(weights.value).length ? { weights: weights.value } : {}) }))
const energy = useAnalysis<EnergyData>('energy', params)
const chosen = computed(() => new Set((props.pane.params?.factors as string[] | undefined) ?? []))
const factors = computed(() => (energy.data.value?.factors ?? []).filter((f) => !chosen.value.size || chosen.value.has(f.id)))
const x = computed(() => timeScale(lab.region.value, Math.max(width.value - 130, 10)))
const effectiveWeights = computed(() => ({ ...(energy.data.value?.composite.weights ?? {}), ...weights.value }))

/** Factor rows and the composite curve grow with the free height; the note and the weights keep their room. */
const ROW = computed(() => BASE_ROW * lab.fit(factors.value.length * BASE_ROW, 1.8, 70))
const compositeHeight = computed(() => BASE_COMPOSITE * lab.fit(BASE_COMPOSITE, 3, 110))

function path(values: number[], height: number): string {
  const windows = energy.data.value?.windows ?? []
  return values.map((value, i) => {
    const w = windows[i]!
    return `${i ? 'L' : 'M'}${x.value((w[0] + w[1]) / 2).toFixed(1)},${(height - value * (height - 4)).toFixed(1)}`
  }).join(' ')
}

function setWeight(id: string, event: Event): void {
  weights.value = { ...weights.value, [id]: Number((event.target as HTMLInputElement).value) }
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="energy.loading.value" :error="energy.error.value" :findings="energy.findings.value"
    :limitations="energy.limitations.value" @retry="energy.reload"
  >
    <div v-if="energy.data.value" ref="host" class="energy">
      <svg v-if="width" :width="width" :height="pane.mode === 'composite' ? compositeHeight : factors.length * ROW" role="img" :aria-label="t('studio.energy.aria')">
        <template v-if="pane.mode !== 'composite'">
          <g v-for="(factor, row) in factors" :key="factor.id" :transform="`translate(0 ${row * ROW})`">
            <text x="0" :y="ROW * 0.42" class="name">{{ factor.label }}</text>
            <text x="0" :y="ROW * 0.78" class="kind-text">{{ t(`studio.kinds.${factor.kind}`) }}</text>
            <g transform="translate(130 2)">
              <rect x="0" y="0" :width="x(lab.region.value.end)" :height="ROW - 6" class="bg" />
              <rect v-for="item in lab.studio.highlights" :key="`${row}-${item.start}`" :x="x(item.start)" y="0" :width="Math.max(2, x(item.end) - x(item.start))" :height="ROW - 6" class="peak" />
              <path :d="path(factor.normalised, ROW - 6)" fill="none" :stroke="COLORS[factor.id] ?? 'var(--accent)'" stroke-width="1.5" />
            </g>
          </g>
        </template>
        <g v-else transform="translate(130 4)">
          <rect v-for="item in lab.studio.highlights" :key="`h${item.start}`" :x="x(item.start)" y="0" :width="Math.max(2, x(item.end) - x(item.start))" :height="compositeHeight - 12" class="mark" />
          <rect v-for="peak in energy.data.value.peaks" :key="peak.start" :x="x(peak.start)" y="0" :width="Math.max(2, x(peak.end) - x(peak.start))" :height="compositeHeight - 12" class="peak" />
          <path :d="path(energy.data.value.composite.values, compositeHeight - 12)" fill="none" stroke="var(--accent)" stroke-width="2" />
        </g>
      </svg>
      <p class="meta">{{ energy.data.value.composite.note }}</p>
      <details v-if="pane.mode === 'composite'" class="weights">
        <summary class="meta">{{ t('studio.energy.weights') }}</summary>
        <label v-for="(value, id) in effectiveWeights" :key="id" class="weight">
          <span>{{ energy.data.value.factors.find((f) => f.id === id)?.label ?? id }}</span>
          <input type="range" min="0" max="1" step="0.05" :value="value" @change="setWeight(String(id), $event)">
          <span class="num">{{ Number(value).toFixed(2) }}</span>
        </label>
      </details>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.energy { display: grid; gap: var(--space-2); }
.name { fill: var(--text); font-size: calc(11px * var(--lab-scale, 1)); }
.kind-text { fill: var(--text-3); font-size: calc(9.5px * var(--lab-scale, 1)); }
.bg { fill: var(--panel-2); }
.peak { fill: var(--highlight); }
.mark { fill: none; stroke: var(--accent); stroke-dasharray: 3 2; }
.weights { display: grid; gap: 4px; }
.weight { display: grid; grid-template-columns: 160px 1fr 40px; gap: var(--space-2); align-items: center; }
</style>
