<script setup lang="ts">
/** Loop Evolution: every loop from its first take, with overdubs, transformations and where it was heard. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import { useConnectStore } from '@/stores/connect'
import { useSongStore } from '@/stores/song'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import type { NativeLoop } from './native'

defineProps<{ pane: PaneState; index: number }>()
const connect = useConnectStore()
const song = useSongStore()
const lab = useLab()
const { t } = useI18n()

const noParams = computed(() => ({}))
const evolution = useAnalysis<{ loops: NativeLoop[] }>('loop-evolution', noParams)
const loops = computed(() => evolution.data.value?.loops ?? [])
const byAppearances = computed(() => [...loops.value].sort((a, b) => b.appearances.value - a.appearances.value))
const link = computed(() => connect.linkFor(song.id))
const canAudition = computed(() => Boolean(link.value?.permissions.includes('control.playback')))

async function audition(loop: NativeLoop): Promise<void> {
  if (link.value) await connect.send('loop.audition', { loopId: loop.loopId }, link.value.sessionId)
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="evolution.loading.value" :error="evolution.error.value"
    :findings="evolution.findings.value" :limitations="evolution.limitations.value" @retry="evolution.reload()"
  >
    <table class="data-table">
      <thead>
        <tr>
          <th>Loop</th>
          <th>{{ t('connect.labs.length', { n: '' }) }}</th>
          <th>{{ t('connect.labs.played') }} <ProvenanceBadge provenance="native-performed" /></th>
          <th v-if="pane.mode !== 'appearances'">{{ t('connect.labs.overdubs', { n: '' }) }}</th>
          <th v-if="pane.mode !== 'appearances'">Δ</th>
          <th>{{ t('connect.labs.timesPlayed') }}</th>
          <th v-if="canAudition" />
        </tr>
      </thead>
      <tbody>
        <tr v-for="loop in pane.mode === 'appearances' ? byAppearances : loops" :key="loop.loopId">
          <th><button class="link" @click="lab.selectTracks([`sm:${loop.layerId}`])">{{ loop.name }}</button></th>
          <td class="num">{{ loop.lengthBeats.value }}</td>
          <td class="num">{{ t('connect.labs.notesCount', { n: loop.notes.value }) }}</td>
          <td v-if="pane.mode !== 'appearances'" class="num">{{ loop.overdubs.value }}</td>
          <td v-if="pane.mode !== 'appearances'" class="num">
            {{ t('connect.labs.added', { n: loop.added }) }} · {{ t('connect.labs.removed', { n: loop.removed }) }}
          </td>
          <td class="num">{{ loop.appearances.value }}</td>
          <td v-if="canAudition"><button class="ghost" @click="audition(loop)">▶</button></td>
        </tr>
      </tbody>
    </table>
  </LabFrame>
</template>
