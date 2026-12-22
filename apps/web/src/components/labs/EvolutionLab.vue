<script setup lang="ts">
/** Evolution Lab: what stays, enters, leaves and changes from one region (section) to the next. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import { formatRange } from '@/utils/time'

type Dimension = 'register' | 'rhythm' | 'function' | 'harmony' | 'dynamics' | 'sonority'
interface Change { dimension: Dimension; text: string }
/** One thing that stays, enters or leaves between two regions: a layer, a chord or a motif. */
interface RegionItem { kind: 'track' | 'chord' | 'motif' | 'measure'; ref: string; label: string; detail: string }
interface Step {
  from: [number, number]
  to: [number, number]
  common: RegionItem[]
  added: RegionItem[]
  removed: RegionItem[]
  modified: RegionItem[]
  changes: Change[]
  byDimension: Record<Dimension, Change[]>
}
interface DevelopmentData { regions: [number, number][]; steps: Step[]; meanChange: number; labels: Record<string, string> }

const DIMENSIONS: Dimension[] = ['register', 'rhythm', 'function', 'harmony', 'dynamics', 'sonority']
const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

/** Regions come from the scene (params.regions) or default to the song's sections. */
const params = computed(() => {
  const regions = props.pane.params?.regions as { start: number; end: number }[] | undefined
  return regions?.length ? { regions } : {}
})
const development = useAnalysis<DevelopmentData>('development', params)
const steps = computed(() => development.data.value?.steps ?? [])

/** Human-readable name of an item; raw motif ids such as "mix:basic-pitch#m3" become "Motivo 3". */
function itemName(item: RegionItem): string {
  if (item.kind === 'track') return development.data.value?.labels[item.ref] ?? lab.label(item.ref)
  if (item.kind === 'motif') return t('studio.evolution.motif', { n: item.ref.split('#m').pop() })
  return item.label
}

function names(items: RegionItem[]): string {
  return [...new Set(items.map(itemName))].join(', ') || '—'
}

function range(span: [number, number]): string {
  return formatRange({ start: span[0], end: span[1] })
}

function sectionAt(span: [number, number]): string {
  return lab.song.sections.find((section) => Math.abs(section.start - span[0]) < 0.5)?.label ?? range(span)
}

function compare(step: Step): void {
  lab.workspace.compareA = { start: step.from[0], end: step.from[1] }
  lab.workspace.compareB = { start: step.to[0], end: step.to[1] }
  lab.selectRange({ start: step.from[0], end: step.to[1] })
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="development.loading.value" :error="development.error.value" :findings="development.findings.value"
    :limitations="development.limitations.value" :empty="development.data.value && !steps.length ? t('studio.evolution.single') : null" @retry="development.reload"
  >
    <div v-if="pane.mode !== 'dimensions'" class="steps">
      <article v-for="(step, i) in steps" :key="i" class="step">
        <header>
          <strong>{{ sectionAt(step.from) }} → {{ sectionAt(step.to) }}</strong>
          <span class="meta num">{{ range(step.from) }} · {{ range(step.to) }}</span>
          <button class="btn quiet small" @click="compare(step)">{{ t('studio.evolution.compare') }}</button>
          <button class="btn quiet small" @click="lab.listen({ start: Math.max(step.to[0] - 4, 0), end: step.to[0] + 4 })">{{ t('studio.evolution.listenChange') }}</button>
        </header>
        <div class="groups">
          <p><span class="label">{{ t('studio.evolution.common') }}</span> {{ names(step.common) }}</p>
          <p class="added"><span class="label">{{ t('studio.evolution.added') }}</span> {{ names(step.added) }}</p>
          <p class="removed"><span class="label">{{ t('studio.evolution.removed') }}</span> {{ names(step.removed) }}</p>
        </div>
        <ul class="changes">
          <li v-for="change in step.changes" :key="change.text"><span class="chip">{{ t(`studio.evolution.dims.${change.dimension}`) }}</span> {{ change.text }}</li>
        </ul>
      </article>
    </div>
    <table v-else class="data-table matrix">
      <thead><tr><th /><th v-for="dimension in DIMENSIONS" :key="dimension">{{ t(`studio.evolution.dims.${dimension}`) }}</th></tr></thead>
      <tbody>
        <tr v-for="(step, i) in steps" :key="i">
          <th>{{ sectionAt(step.from) }} → {{ sectionAt(step.to) }}</th>
          <td v-for="dimension in DIMENSIONS" :key="dimension" :title="step.byDimension[dimension].map((c) => c.text).join('\n')">
            <span class="dots">{{ '●'.repeat(Math.min(step.byDimension[dimension].length, 5)) || '·' }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </LabFrame>
</template>

<style scoped lang="scss">
.steps { display: grid; gap: var(--space-3); }
.step { padding: var(--space-2) var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); }
.step header { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); }
.groups { display: grid; grid-template-columns: repeat(3, 1fr); gap: var(--space-2); margin: var(--space-2) 0; .label { display: block; } }
.added { color: var(--success); }
.removed { color: var(--danger); }
.changes { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; color: var(--text-2); }
.dots { color: var(--accent); letter-spacing: 1px; }
</style>
