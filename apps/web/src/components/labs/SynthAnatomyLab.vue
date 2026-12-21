<script setup lang="ts">
/** Synth Anatomy: one layer's sound as SynthMate built it, every parameter with its own label and unit. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import { useSongStore } from '@/stores/song'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import type { PatchParameter } from './native'

interface Anatomy {
  layerId: string
  name: string | null
  preset: string | null
  instrument: { name?: string | null; engine?: string | null }
  groups: Record<string, PatchParameter[]>
  effects: { id: string; kind: string; bypassed?: boolean }[]
  unsupported: { path: string }[]
}

const props = defineProps<{ pane: PaneState; index: number }>()
const song = useSongStore()
const lab = useLab()
const { t } = useI18n()

const nativeTracks = computed(() => song.layers.filter((track) => track.key.startsWith('sm:')))
const layerId = computed(() => (props.pane.params?.layerId as string | undefined) ?? nativeTracks.value[0]?.key)
const params = computed(() => ({ layerId: layerId.value }))
const anatomy = useAnalysis<Anatomy>('synth-anatomy', params)
const groups = computed(() => {
  const all = Object.entries(anatomy.data.value?.groups ?? {})
  if (props.pane.mode !== 'changed') return all
  return all.map(([name, list]) => [name, list.filter((item) => item.changedFromDefault)] as const).filter(([, list]) => list.length)
})

function valueLabel(parameter: PatchParameter): string {
  if (parameter.unitValue === null || parameter.unitValue === undefined) return `${Math.round(parameter.value * 100)} %`
  return `${Number(parameter.unitValue.toFixed(2))} ${parameter.unit ?? ''}`.trim()
}

function chooseLayer(event: Event): void {
  lab.studio.updatePane(props.index, { params: { layerId: (event.target as HTMLSelectElement).value } })
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="anatomy.loading.value" :error="anatomy.error.value"
    :findings="anatomy.findings.value" :limitations="anatomy.limitations.value" @retry="anatomy.reload()"
  >
    <label class="meta">
      {{ t('connect.labs.chooseLayer') }}
      <select :value="layerId" @change="chooseLayer">
        <option v-for="track in nativeTracks" :key="track.key" :value="track.key">{{ track.name }}</option>
      </select>
    </label>
    <p v-if="anatomy.data.value" class="meta">
      {{ t('connect.labs.instrument') }}: {{ anatomy.data.value.instrument.name ?? anatomy.data.value.preset ?? '—' }}
      · {{ t('connect.labs.engine') }}: {{ anatomy.data.value.instrument.engine ?? '—' }}
      <ProvenanceBadge provenance="native-configured" />
    </p>
    <section v-for="[name, list] in groups" :key="name" class="group">
      <h4>{{ name }}</h4>
      <dl>
        <template v-for="parameter in list" :key="parameter.id">
          <dt :class="{ changed: parameter.changedFromDefault }">{{ parameter.label }}</dt>
          <dd class="num">{{ valueLabel(parameter) }}</dd>
        </template>
      </dl>
    </section>
    <section v-if="anatomy.data.value?.effects.length" class="group">
      <h4>{{ t('connect.labs.effects') }}</h4>
      <ul>
        <li v-for="effect in anatomy.data.value.effects" :key="effect.id">
          {{ effect.kind }}<span v-if="effect.bypassed" class="meta"> · {{ t('connect.labs.bypassed') }}</span>
        </li>
      </ul>
    </section>
    <p v-if="anatomy.data.value?.unsupported.length" class="meta">
      {{ t('connect.labs.unsupported') }}: {{ anatomy.data.value.unsupported.map((item) => item.path).join(', ') }}
    </p>
  </LabFrame>
</template>

<style scoped lang="scss">
.group { h4 { margin: var(--space-2) 0 var(--space-1); text-transform: capitalize; } ul { margin: 0; } }
dl { display: grid; grid-template-columns: 1fr auto; gap: var(--space-1) var(--space-3); margin: 0; }
dd { margin: 0; }
.changed { color: var(--accent); }
</style>
