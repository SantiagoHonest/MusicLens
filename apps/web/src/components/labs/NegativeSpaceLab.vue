<script setup lang="ts">
/** Negative Space: silences, gaps of each layer, melodic rests and density valleys — what is not playing. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { shorten } from '@/utils/text'

interface Span { start: number; end: number }
interface NegativeData {
  silences: Span[]
  silenceShare: number
  layerGaps: Record<string, Span[]>
  melodicRests: Record<string, Span[]>
  densityValleys: Span[]
  sections: { id: string; label: string; silenceShare: number; meanLayers: number }[]
}

defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)

const space = useAnalysis<NegativeData>('negative-space', lab.regionParams)
const x = computed(() => timeScale(lab.region.value, Math.max(width.value - 130, 10)))
const gapRows = computed(() => Object.entries(space.data.value?.layerGaps ?? {}))
const restRows = computed(() => Object.entries(space.data.value?.melodicRests ?? {}))
const BASE_ROW = 16
/** Rows grow with the free height; the sections table below keeps its room. */
const ROW = computed(() => {
  const base = BASE_ROW * 2 + 12 + (gapRows.value.length + restRows.value.length) * (BASE_ROW + 4) + 4
  return BASE_ROW * lab.fit(base, 2, 150)
})

function spanWidth(span: Span): number {
  return Math.max(1, x.value(span.end) - x.value(span.start))
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="space.loading.value" :error="space.error.value" :findings="space.findings.value"
    :limitations="space.limitations.value" @retry="space.reload"
  >
    <div v-if="space.data.value" ref="host" class="space">
      <p class="meta">
        <span class="kind measurement">{{ t('studio.kinds.measurement') }}</span>
        {{ t('studio.negative.share', { n: Math.round(space.data.value.silenceShare * 100) }) }}
      </p>
      <svg v-if="width && pane.mode !== 'layers'" :width="width" :height="ROW * 2 + 12" role="img" :aria-label="t('studio.negative.aria')">
        <text x="0" :y="ROW / 2" class="name">{{ t('studio.negative.silence') }}</text>
        <text x="0" :y="ROW + 6 + ROW / 2" class="name">{{ t('studio.negative.valleys') }}</text>
        <g transform="translate(130 0)">
          <rect x="0" y="0" :width="x(lab.region.value.end)" :height="ROW" class="filled" />
          <rect v-for="span in space.data.value.silences" :key="`s${span.start}`" :x="x(span.start)" y="0" :width="spanWidth(span)" :height="ROW" class="hole hit" @click="lab.listen(span)" />
          <rect x="0" :y="ROW + 6" :width="x(lab.region.value.end)" :height="ROW" class="filled" />
          <rect v-for="span in space.data.value.densityValleys" :key="`v${span.start}`" :x="x(span.start)" :y="ROW + 6" :width="spanWidth(span)" :height="ROW" class="valley hit" @click="lab.listen(span)" />
        </g>
      </svg>
      <svg v-if="width" :width="width" :height="(gapRows.length + restRows.length) * (ROW + 4) + 4" role="img" :aria-label="t('studio.negative.gapsAria')">
        <g v-for="([key, gaps], row) in gapRows" :key="key" :transform="`translate(0 ${row * (ROW + 4)})`" :opacity="lab.faded(key) ? 0.25 : 1">
          <text x="0" :y="ROW / 2" class="name hit" @click="lab.selectTracks([key])">{{ shorten(lab.label(key), 18) }}</text>
          <g transform="translate(130 0)">
            <rect x="0" y="2" :width="x(lab.region.value.end)" :height="ROW - 4" rx="2" :fill="lab.color(key)" fill-opacity="0.55" />
            <rect v-for="gap in gaps" :key="gap.start" :x="x(gap.start)" y="0" :width="spanWidth(gap)" :height="ROW" class="gap hit" @click="lab.listen(gap)" />
          </g>
        </g>
        <g v-for="([key, rests], row) in restRows" :key="`r${key}`" :transform="`translate(0 ${(gapRows.length + row) * (ROW + 4)})`">
          <text x="0" :y="ROW / 2" class="name">{{ t('studio.negative.rests', { name: shorten(lab.label(key), 10) }) }}</text>
          <g transform="translate(130 0)">
            <rect v-for="rest in rests" :key="rest.start" :x="x(rest.start)" y="3" :width="spanWidth(rest)" :height="ROW - 6" class="rest" />
          </g>
        </g>
      </svg>
      <table class="data-table">
        <thead><tr><th>{{ t('studio.negative.section') }}</th><th>{{ t('studio.negative.silence') }}</th><th>{{ t('studio.negative.layers') }}</th></tr></thead>
        <tbody>
          <tr v-for="section in space.data.value.sections" :key="section.id">
            <td>{{ section.label }}</td><td class="num">{{ Math.round(section.silenceShare * 100) }} %</td><td class="num">{{ section.meanLayers.toFixed(1) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.space { display: grid; gap: var(--space-2); }
.name { fill: var(--text-2); font-size: calc(10.5px * var(--lab-scale, 1)); dominant-baseline: central; }
.filled { fill: var(--panel-2); }
.hole { fill: var(--ws); stroke: var(--text-3); stroke-dasharray: 2 2; }
.valley { fill: var(--accent-soft); stroke: var(--accent); }
.gap { fill: var(--ws); }
.rest { fill: none; stroke: var(--family-melody); stroke-dasharray: 2 2; }
.hit { cursor: pointer; }
</style>
