<script setup lang="ts">
/** Layer Ecology: each layer's niche, the configured function beside the estimated one, register and presence. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import type { NativeLayer, Register } from './native'

defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

const noParams = computed(() => ({}))
const ecology = useAnalysis<{ layers: NativeLayer[] }>('layer-ecology', noParams)
const layers = computed(() => ecology.data.value?.layers ?? [])
const collisions = computed(() => ecology.findings.value.filter((finding) => (finding.elements?.length ?? 0) > 1))

function functionLabel(id: string | null | undefined): string {
  return id ? t(`functions.${id}`) : t('connect.labs.noFunction')
}

function estimatedLabel(layer: NativeLayer): string {
  return layer.estimatedFunctions.value.map((item) => functionLabel(item.role)).join(' · ') || '—'
}

function registerLabel(register: Register | null): string {
  return register?.label ?? '—'
}

function percent(value: number): string {
  return `${Math.round(value * 100)} %`
}

function selectCollision(elements: string[] | undefined): void {
  lab.selectTracks((elements ?? []).map((id) => `sm:${id}`))
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="ecology.loading.value" :error="ecology.error.value"
    :findings="ecology.findings.value" :limitations="ecology.limitations.value" @retry="ecology.reload()"
  >
    <table v-if="pane.mode !== 'collisions'" class="data-table">
      <thead>
        <tr>
          <th>{{ t('connect.labs.layer') }}</th>
          <th>{{ t('connect.labs.configured') }} <ProvenanceBadge provenance="native-configured" /></th>
          <th>{{ t('connect.labs.estimated') }} <ProvenanceBadge provenance="symbolic-inferred" /></th>
          <th>{{ t('connect.labs.register') }}</th>
          <th>{{ t('connect.labs.played') }} <ProvenanceBadge provenance="native-performed" /></th>
          <th>{{ t('connect.labs.presence') }}</th>
          <th>{{ t('connect.labs.perBar') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="layer in layers" :key="layer.layerId">
          <th><button class="link" @click="lab.selectTracks([`sm:${layer.layerId}`])">{{ layer.name }}</button></th>
          <td>{{ functionLabel(layer.configuredFunction.value) }}</td>
          <td>{{ estimatedLabel(layer) }}</td>
          <td class="num">{{ registerLabel(layer.effectiveRegister.value ?? layer.configuredRegister.value) }}</td>
          <td class="num">{{ registerLabel(layer.playedRegister.value) }}</td>
          <td class="num">{{ percent(layer.presence.value) }}</td>
          <td class="num">{{ layer.notesPerBar.value }}</td>
        </tr>
      </tbody>
    </table>
    <ul v-else class="collisions">
      <li v-for="finding in collisions" :key="finding.id">
        <button class="link" @click="selectCollision(finding.elements)">{{ finding.title }}</button>
        <p>{{ finding.body }}</p>
      </li>
    </ul>
  </LabFrame>
</template>

<style scoped lang="scss">
.collisions { display: grid; gap: var(--space-2); margin: 0; padding: 0; list-style: none; p { margin: var(--space-1) 0 0; color: var(--text-dim); } }
</style>
