<script setup lang="ts">
/** Vertical tool rail: workspace modes on top, focused tools below. */
import {
  Activity, ArrowLeftRight, AudioWaveform, Boxes, Dna, Drum, FlaskConical, GraduationCap, Layers, Microscope, Music,
  Piano, Radio, Rows3, ScanLine, Spline,
} from '@lucide/vue'
import { computed, type Component } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'

const song = useSongStore()
const studio = useStudioStore()
const { t } = useI18n()

const ICONS: Record<string, Component> = {
  overview: ScanLine, arrangement: Rows3, deep: Microscope, compare: ArrowLeftRight, sound: AudioWaveform,
  experiment: FlaskConical, learning: GraduationCap, anatomy: Boxes, layers: Layers, harmony: Piano, voices: Spline,
  rhythm: Drum, motifs: Dna, energy: Activity, notes: Music, live: Radio,
}

/** Live Studio only exists for projects that SynthMate sent: its labs read native data. */
const isNative = computed(() => song.project?.sourceType === 'synthmate')
const inLive = computed(() => studio.currentWorkspace?.kind === 'live')
</script>

<template>
  <nav class="rail" :aria-label="t('studio.rail.label')">
    <button
      v-for="item in studio.modes" :key="item.id" class="tool" :aria-pressed="studio.workspaceId === item.id"
      :title="t(`studio.workspaces.${item.id}`)" @click="studio.openWorkspace(item.id)"
    >
      <component :is="ICONS[item.id] ?? ScanLine" :size="17" :stroke-width="1.75" aria-hidden="true" />
      <span class="visually-hidden">{{ t(`studio.workspaces.${item.id}`) }}</span>
    </button>
    <button
      v-if="isNative" class="tool live" :aria-pressed="inLive" :title="t('studio.workspaces.live')" @click="studio.openWorkspace('live')"
    >
      <Radio :size="17" :stroke-width="1.75" aria-hidden="true" />
      <span class="visually-hidden">{{ t('studio.workspaces.live') }}</span>
    </button>
    <span class="divider" />
    <button
      v-for="item in studio.tools" :key="item.id" class="tool" :aria-pressed="studio.workspaceId === item.id"
      :title="t(`studio.workspaces.${item.id}`)" @click="studio.openWorkspace(item.id)"
    >
      <component :is="ICONS[item.id] ?? ScanLine" :size="17" :stroke-width="1.75" aria-hidden="true" />
      <span class="visually-hidden">{{ t(`studio.workspaces.${item.id}`) }}</span>
    </button>
  </nav>
</template>

<style scoped lang="scss">
.rail { display: flex; flex: none; flex-direction: column; align-items: center; gap: 2px; width: var(--rail-w); padding: var(--space-2) 0; border-right: 1px solid var(--border); background: var(--panel-1); overflow-y: auto; scrollbar-width: none; }
.tool {
  display: grid; place-items: center; width: 36px; height: 34px; flex: none; border: 0; border-radius: var(--radius-m); background: none; color: var(--text-2); cursor: pointer;
  transition: background var(--motion-fast), color var(--motion-fast);
  &:hover { background: var(--raised); color: var(--text); }
  &[aria-pressed='true'] { background: var(--accent-soft); color: var(--accent); }
}
.divider { width: 24px; height: 1px; margin: var(--space-1) 0; background: var(--border); }
</style>
