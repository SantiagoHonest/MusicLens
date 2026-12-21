<script setup lang="ts">
/** Reference Bridge: your native piece beside an analysed song, the same measurements side by side. */
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import { useLibraryStore } from '@/stores/library'
import { useSongStore } from '@/stores/song'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'

interface Profile { tempo: number | null; key: string | null; sections: number; meanSectionSeconds: number | null }
interface FamilyRow { family: string; own: number; reference: number }
interface Bridge { own: Profile; reference: Profile; families: FamilyRow[]; referenceTitle: string }

const ANALYSED = ['succeeded', 'partial', 'degraded']

const props = defineProps<{ pane: PaneState; index: number }>()
const library = useLibraryStore()
const song = useSongStore()
const lab = useLab()
const { t } = useI18n()

const referenceId = computed(() => props.pane.params?.referenceId as string | undefined)
const params = computed(() => ({ referenceId: referenceId.value }))
const bridge = useAnalysis<Bridge>('reference-bridge', params)
const candidates = computed(() =>
  library.projects.filter((project) => project.id !== song.id && project.sourceType !== 'synthmate' && ANALYSED.includes(project.analysisStatus)),
)

function chooseReference(event: Event): void {
  lab.studio.updatePane(props.index, { params: { referenceId: (event.target as HTMLSelectElement).value } })
}

onMounted(() => {
  if (!library.projects.length) void library.loadProjects()
})
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="bridge.loading.value" :error="referenceId ? bridge.error.value : null"
    :findings="bridge.findings.value" :limitations="bridge.limitations.value" @retry="bridge.reload()"
  >
    <label class="meta">
      {{ t('connect.labs.chooseReference') }}
      <select :value="referenceId ?? ''" @change="chooseReference">
        <option value="" disabled>—</option>
        <option v-for="project in candidates" :key="project.id" :value="project.id">{{ project.title }}</option>
      </select>
    </label>
    <p v-if="!referenceId" class="meta">{{ t('connect.labs.noReference') }}</p>
    <template v-else-if="bridge.data.value">
      <table v-if="pane.mode !== 'form'" class="data-table">
        <thead>
          <tr>
            <th>{{ t('connect.labs.family') }}</th>
            <th>{{ t('connect.labs.own') }} <ProvenanceBadge provenance="native-configured" /></th>
            <th>{{ bridge.data.value.referenceTitle }} <ProvenanceBadge provenance="audio-inferred" /></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in bridge.data.value.families" :key="row.family">
            <th>{{ row.family }}</th>
            <td class="num">{{ row.own }}</td>
            <td class="num">{{ row.reference }}</td>
          </tr>
        </tbody>
      </table>
      <table v-else class="data-table">
        <thead><tr><th /><th>{{ t('connect.labs.own') }}</th><th>{{ bridge.data.value.referenceTitle }}</th></tr></thead>
        <tbody>
          <tr><th>{{ t('connect.labs.tempo') }}</th><td class="num">{{ bridge.data.value.own.tempo ?? '—' }}</td><td class="num">{{ bridge.data.value.reference.tempo ?? '—' }}</td></tr>
          <tr><th>{{ t('connect.labs.tonality') }}</th><td>{{ bridge.data.value.own.key ?? '—' }}</td><td>{{ bridge.data.value.reference.key ?? '—' }}</td></tr>
          <tr><th>{{ t('connect.labs.sections') }}</th><td class="num">{{ bridge.data.value.own.sections }}</td><td class="num">{{ bridge.data.value.reference.sections }}</td></tr>
          <tr><th>{{ t('connect.labs.meanSection') }}</th><td class="num">{{ bridge.data.value.own.meanSectionSeconds ?? '—' }} s</td><td class="num">{{ bridge.data.value.reference.meanSectionSeconds ?? '—' }} s</td></tr>
        </tbody>
      </table>
    </template>
  </LabFrame>
</template>
