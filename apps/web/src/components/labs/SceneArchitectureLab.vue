<script setup lang="ts">
/** Scene Architecture: the saved scenes in order, which layers enter and leave at each step, and which were played. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import { useConnectStore } from '@/stores/connect'
import { useSongStore } from '@/stores/song'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import type { NativeScene } from './native'

interface PlayedSpan { start: number; end: number; sceneId: string }

defineProps<{ pane: PaneState; index: number }>()
const connect = useConnectStore()
const song = useSongStore()
const lab = useLab()
const { t } = useI18n()

const noParams = computed(() => ({}))
const architecture = useAnalysis<{ scenes: NativeScene[]; played: PlayedSpan[] }>('scene-architecture', noParams)
const scenes = computed(() => architecture.data.value?.scenes ?? [])
const link = computed(() => connect.linkFor(song.id))

async function openScene(scene: NativeScene): Promise<void> {
  const span = architecture.data.value?.played.find((item) => item.sceneId === scene.sceneId)
  if (span) lab.selectRange({ start: span.start, end: span.end })
  if (link.value?.permissions.includes('control.playback')) await connect.send('scene.audition', { sceneId: scene.sceneId }, link.value.sessionId)
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="architecture.loading.value" :error="architecture.error.value"
    :findings="architecture.findings.value" :limitations="architecture.limitations.value" @retry="architecture.reload()"
  >
    <ol class="scenes">
      <li v-for="scene in scenes" :key="scene.sceneId" class="scene">
        <header>
          <button class="link" @click="openScene(scene)">{{ scene.name }}</button>
          <ProvenanceBadge :provenance="scene.timesPlayed.value ? 'native-performed' : 'native-configured'" />
          <span class="meta num">
            {{ scene.timesPlayed.value ? `${scene.timesPlayed.value}×` : t('connect.labs.notPlayed') }}
            <template v-if="scene.durationBars.value"> · {{ t('connect.labs.bars', { n: scene.durationBars.value }) }}</template>
          </span>
        </header>
        <p v-if="pane.mode === 'contrast'" class="meta">
          <span v-if="scene.entering.length">{{ t('connect.labs.entering') }}: {{ scene.entering.join(', ') }}</span>
          <span v-if="scene.leaving.length"> · {{ t('connect.labs.leaving') }}: {{ scene.leaving.join(', ') }}</span>
        </p>
        <p v-else class="meta">{{ scene.activeLayers.value.length }} {{ t('connect.labs.layer').toLowerCase() }}</p>
      </li>
    </ol>
  </LabFrame>
</template>

<style scoped lang="scss">
.scenes { display: grid; gap: var(--space-2); margin: 0; padding-left: var(--space-4); }
.scene header { display: flex; align-items: center; gap: var(--space-2); }
.scene p { margin: var(--space-1) 0 0; }
</style>
