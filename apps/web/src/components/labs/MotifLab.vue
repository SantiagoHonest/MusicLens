<script setup lang="ts">
/** Motif DNA: where each motif returns, and how each occurrence is transformed (transposed, varied, contracted…). */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { pitchName } from '@/utils/music'
import { shorten } from '@/utils/text'

interface Occurrence { index: number; start: number; end: number; transformations: { id: string; label: string }[]; notes: { start: number; end: number; pitch: number }[] }
interface MotifResult {
  id: string
  trackKey: string
  reference: { pitches: number[]; intervals: number[]; contour: number[] }
  occurrences: Occurrence[]
  spread: { coverage: number; meanGapSeconds: number | null }
  summary: Record<string, number>
}
interface MotifData { motifs: MotifResult[] }

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)

const params = computed(() => ({ motifId: props.pane.params?.motifId }))
const motifs = useAnalysis<MotifData>('motif-transformations', params)
const list = computed(() => motifs.data.value?.motifs ?? [])
const GUTTER = 150
const x = computed(() => timeScale({ start: 0, end: Math.max(lab.song.duration, 1) }, Math.max(width.value - GUTTER, 10)))
const BASE_ROW = 30
/** The rows grow with the free height (the legend keeps its room); the bars follow the row. */
const ROW = computed(() => BASE_ROW * lab.fit(list.value.length * BASE_ROW + 10, 2.2, 40))
const BAR = computed(() => ROW.value * 0.55)

function transformationClass(occurrence: Occurrence): string {
  return occurrence.transformations[0]?.id ?? 'literal'
}

function pickMotif(motif: MotifResult): void {
  lab.studio.updatePane(props.index, { params: { motifId: props.pane.params?.motifId === motif.id ? undefined : motif.id } })
  lab.workspace.selectedTrackKeys = [motif.trackKey]
}

function listen(occurrence: Occurrence, motif: MotifResult): void {
  void lab.listen({ start: occurrence.start, end: occurrence.end }, [motif.trackKey])
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="motifs.loading.value" :error="motifs.error.value" :findings="motifs.findings.value"
    :limitations="motifs.limitations.value" :empty="motifs.data.value && !list.length ? t('studio.motifs.none') : null" @retry="motifs.reload"
  >
    <div ref="host" class="dna">
      <svg v-if="width && pane.mode !== 'stack'" :width="width" :height="list.length * ROW + 10" role="img" :aria-label="t('studio.motifs.aria')">
        <g v-for="(motif, row) in list" :key="motif.id" :transform="`translate(0 ${row * ROW})`" :opacity="lab.faded(motif.trackKey) ? 0.25 : 1">
          <text x="0" :y="ROW / 2 - 3" class="name hit" @click="pickMotif(motif)"><title>{{ lab.label(motif.trackKey) }}</title>{{ shorten(lab.label(motif.trackKey), 22) }}</text>
          <text x="0" :y="ROW / 2 + 11" class="notes mono">{{ motif.reference.pitches.map(pitchName).slice(0, 4).join(' ') }}</text>
          <g transform="translate(150 0)">
            <line x1="0" :x2="x(lab.song.duration)" :y1="ROW / 2" :y2="ROW / 2" class="axis" />
            <g v-for="occurrence in motif.occurrences" :key="occurrence.index" class="hit" @click="listen(occurrence, motif)">
              <title>{{ occurrence.transformations.map((item) => item.label).join(', ') || t('studio.motifs.literal') }}</title>
              <rect
                :x="x(occurrence.start)" :y="(ROW - BAR) / 2" :width="Math.max(4, x(occurrence.end) - x(occurrence.start))" :height="BAR" rx="3"
                class="occ" :class="transformationClass(occurrence)" :fill="lab.color(motif.trackKey)"
              />
            </g>
          </g>
        </g>
      </svg>
      <div v-else class="stack">
        <article v-for="motif in list" :key="motif.id" class="motif">
          <header class="meta"><span class="family-dot" :style="{ background: lab.color(motif.trackKey) }" /> {{ lab.label(motif.trackKey) }} · {{ t('studio.motifs.count', { n: motif.occurrences.length }) }}</header>
          <div class="occurrences">
            <button v-for="occurrence in motif.occurrences" :key="occurrence.index" class="chip" @click="listen(occurrence, motif)">
              <span class="mono">{{ occurrence.notes.map((note) => pitchName(note.pitch)).slice(0, 5).join(' ') }}</span>
              <span v-for="item in occurrence.transformations" :key="item.id" class="kind hypothesis">{{ item.label }}</span>
            </button>
          </div>
        </article>
      </div>
      <p class="meta legend">
        <span class="occ-key literal" /> {{ t('studio.motifs.literal') }}
        <span class="occ-key transposed" /> {{ t('studio.motifs.transformed') }}
      </p>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.name { fill: var(--text); font-size: calc(11px * var(--lab-scale, 1)); }
.notes { fill: var(--text-2); font-size: calc(10px * var(--lab-scale, 1)); }
.axis { stroke: var(--grid-strong); }
.occ { fill-opacity: 0.9; &:not(.literal) { fill-opacity: 0.35; stroke: currentcolor; stroke-dasharray: 3 2; } }
.hit { cursor: pointer; }
.stack { display: grid; gap: var(--space-2); }
.motif header { display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }
.occurrences { display: flex; flex-wrap: wrap; gap: 4px; .chip { background: none; cursor: pointer; } }
.legend { display: flex; align-items: center; gap: 6px; margin-top: var(--space-2); }
.occ-key { display: inline-block; width: 14px; height: 8px; border-radius: 2px; background: var(--text-2); &.transposed { opacity: 0.4; outline: 1px dashed var(--text-2); } }
</style>
