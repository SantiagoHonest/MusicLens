<script setup lang="ts">
/** Composition Blueprint: scenes × layers as SynthMate configured them, and the scenes as they were played. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import { useConnectStore } from '@/stores/connect'
import { useSongStore } from '@/stores/song'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import type { Fact, NativeLayer, NativeScene } from './native'

interface SceneData { scenes: NativeScene[]; played: { start: number; end: number; label: string; sceneId: string }[] }
interface EcologyData { layers: NativeLayer[] }

const props = defineProps<{ pane: PaneState; index: number }>()
const connect = useConnectStore()
const song = useSongStore()
const lab = useLab()
const { t } = useI18n()

const noParams = computed(() => ({}))
const scenes = useAnalysis<SceneData>('scene-architecture', noParams)
const ecology = useAnalysis<EcologyData>('layer-ecology', noParams)

const sceneList = computed(() => scenes.data.value?.scenes ?? [])
const layerList = computed(() => ecology.data.value?.layers ?? [])
const played = computed(() => scenes.data.value?.played ?? [])
const duration = computed(() => song.duration || 1)
const link = computed(() => connect.linkFor(song.id))

function active(scene: NativeScene, layerId: string): boolean {
  return (scene.activeLayers as Fact<string[]>).value.includes(layerId)
}

function functionLabel(layer: NativeLayer): string {
  const id = layer.configuredFunction.value
  return id ? t(`functions.${id}`) : t('connect.labs.noFunction')
}

/** A scene that sounded is selected on the timeline; with a live link it can also be heard in SynthMate. */
async function openScene(scene: NativeScene): Promise<void> {
  const span = played.value.find((item) => item.sceneId === scene.sceneId)
  if (span) lab.selectRange({ start: span.start, end: span.end })
  if (link.value?.permissions.includes('control.playback')) await connect.send('scene.audition', { sceneId: scene.sceneId }, link.value.sessionId)
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="scenes.loading.value || ecology.loading.value" :error="scenes.error.value ?? ecology.error.value"
    :findings="[...scenes.findings.value, ...ecology.findings.value]" :limitations="scenes.limitations.value" @retry="scenes.reload(); ecology.reload()"
  >
    <div v-if="pane.mode !== 'timeline'" class="matrix-wrap">
      <table class="data-table matrix">
        <thead>
          <tr>
            <th>{{ t('connect.labs.layer') }} <ProvenanceBadge provenance="native-configured" /></th>
            <th v-for="scene in sceneList" :key="scene.sceneId">
              <button class="link" @click="openScene(scene)">{{ scene.name }}</button>
              <div class="meta num">{{ scene.timesPlayed.value ? `${scene.timesPlayed.value}×` : t('connect.labs.notPlayed') }}</div>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="layer in layerList" :key="layer.layerId">
            <th>
              <button class="link" @click="lab.selectTracks([`sm:${layer.layerId}`])">{{ layer.name }}</button>
              <div class="meta">{{ functionLabel(layer) }}</div>
            </th>
            <td v-for="scene in sceneList" :key="scene.sceneId" :class="{ on: active(scene, layer.layerId) }" />
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else class="played">
      <div class="strip">
        <button
          v-for="span in played" :key="`${span.sceneId}-${span.start}`" class="span"
          :style="{ left: `${(span.start / duration) * 100}%`, width: `${((span.end - span.start) / duration) * 100}%` }"
          @click="lab.selectRange({ start: span.start, end: span.end })"
        >
          {{ span.label }}
        </button>
      </div>
      <ProvenanceBadge provenance="native-performed" />
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.matrix-wrap { overflow: auto; }
.matrix { td { width: 48px; min-width: 32px; border: 1px solid var(--border); &.on { background: var(--accent-soft); box-shadow: inset 0 0 0 2px var(--accent); } } th { text-align: left; white-space: nowrap; } }
.played { display: grid; gap: var(--space-2); }
.strip { position: relative; height: 40px; border-radius: var(--radius-m); background: var(--panel-2); }
.span { position: absolute; top: 4px; bottom: 4px; overflow: hidden; border: 1px solid var(--accent); border-radius: var(--radius-s); background: var(--accent-soft); color: var(--text); font-size: var(--font-xs); white-space: nowrap; cursor: pointer; }
</style>
