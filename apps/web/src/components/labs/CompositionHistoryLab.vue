<script setup lang="ts">
/** Composition History: what changed between the revisions SynthMate sent. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'

interface HistoryStep {
  from: number
  to: number
  capturedAt: string | null
  layersAdded: string[]
  layersRemoved: string[]
  scenesAdded: string[]
  loopsAdded: string[]
  loopsChanged: string[]
  tempo: [number, number] | null
  tonality: [string, string] | null
}

defineProps<{ pane: PaneState; index: number }>()
const { t } = useI18n()

const noParams = computed(() => ({}))
const history = useAnalysis<{ steps: HistoryStep[] }>('composition-history', noParams)
const steps = computed(() => [...(history.data.value?.steps ?? [])].reverse())

/** The non-empty changes of one step, as label → items, so the template only lists them. */
function changesOf(step: HistoryStep): { label: string; items: string }[] {
  const rows = [
    { label: t('connect.labs.layersAdded'), items: step.layersAdded },
    { label: t('connect.labs.layersRemoved'), items: step.layersRemoved },
    { label: t('connect.labs.scenesAdded'), items: step.scenesAdded },
    { label: t('connect.labs.loopsAdded'), items: step.loopsAdded },
    { label: t('connect.labs.loopsChanged'), items: step.loopsChanged },
    { label: t('connect.labs.tempo'), items: step.tempo ? [`${step.tempo[0]} → ${step.tempo[1]} BPM`] : [] },
    { label: t('connect.labs.tonality'), items: step.tonality ? [`${step.tonality[0]} → ${step.tonality[1]}`] : [] },
  ]
  return rows.filter((row) => row.items.length).map((row) => ({ label: row.label, items: row.items.join(', ') }))
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="history.loading.value" :error="history.error.value"
    :findings="history.findings.value" :limitations="history.limitations.value" @retry="history.reload()"
  >
    <ProvenanceBadge provenance="native-configured" />
    <ol class="steps">
      <li v-for="step in steps" :key="step.to">
        <strong class="num">{{ t('connect.labs.revisionStep', { from: step.from, to: step.to }) }}</strong>
        <ul v-if="changesOf(step).length">
          <li v-for="change in changesOf(step)" :key="change.label">{{ change.label }}: {{ change.items }}</li>
        </ul>
        <p v-else class="meta">{{ t('connect.labs.noChanges') }}</p>
      </li>
    </ol>
  </LabFrame>
</template>

<style scoped lang="scss">
.steps { display: grid; gap: var(--space-2); margin: var(--space-2) 0 0; padding-left: var(--space-4); ul, p { margin: var(--space-1) 0 0; } }
</style>
