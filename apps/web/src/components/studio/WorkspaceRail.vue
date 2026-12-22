<script setup lang="ts">
/** Vertical tool rail: workspace modes on top, focused tools below. */
import {
  Activity, ArrowLeftRight, AudioWaveform, BookOpenText, Boxes, Compass, Dna, Drum, FlaskConical, GraduationCap, Layers,
  Headphones, Lightbulb, Link2, Microscope, Music, Piano, Radio, Rows3, ScanLine, Spline,
} from '@lucide/vue'
import { computed, type Component } from 'vue'
import { useI18n } from 'vue-i18n'
import { helpForWorkspace } from '@/manual/content'
import { useLearningStore } from '@/stores/learning'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'

const song = useSongStore()
const studio = useStudioStore()
const learning = useLearningStore()
const { t } = useI18n()

const ICONS: Record<string, Component> = {
  overview: ScanLine, arrangement: Rows3, deep: Microscope, compare: ArrowLeftRight, sound: AudioWaveform,
  experiment: FlaskConical, learning: GraduationCap, anatomy: Boxes, layers: Layers, harmony: Piano, voices: Spline,
  rhythm: Drum, motifs: Dna, energy: Activity, notes: Music, live: Radio, discover: Lightbulb, story: BookOpenText,
  relationships: Link2,
}

/** The lab is organised by musical question; a workspace the catalog adds later falls into «Otras». */
const QUESTIONS: { id: string; workspaces: string[] }[] = [
  { id: 'form', workspaces: ['overview', 'arrangement', 'story', 'anatomy', 'compare', 'discover'] },
  { id: 'layers', workspaces: ['layers', 'voices', 'relationships'] },
  { id: 'material', workspaces: ['harmony', 'motifs', 'notes'] },
  { id: 'sound', workspaces: ['sound', 'energy', 'rhythm'] },
  { id: 'research', workspaces: ['deep', 'experiment', 'learning'] },
]

const groups = computed(() => {
  const available = [...studio.modes, ...studio.tools].map((item) => item.id)
  const placed = new Set(QUESTIONS.flatMap((q) => q.workspaces))
  const result = QUESTIONS.map((q) => ({ id: q.id, workspaces: q.workspaces.filter((id) => available.includes(id)) }))
  const others = available.filter((id) => !placed.has(id) && id !== 'listen' && !id.startsWith('live'))
  return [...result, { id: 'other', workspaces: others }].filter((g) => g.workspaces.length)
})

/** Live Studio only exists for projects that SynthMate sent: its labs read native data. */
const isNative = computed(() => song.project?.sourceType === 'synthmate')
const inLive = computed(() => studio.currentWorkspace?.kind === 'live')

/** Opening a workspace leaves the tour picker, but never closes a tour in progress. */
function openWorkspace(id: string): void {
  if (studio.inspectorTab === 'learning' && !learning.session) studio.inspectorTab = 'element'
  studio.openWorkspace(id)
}

function toggleTour(): void {
  studio.inspectorTab = studio.inspectorTab === 'learning' ? 'element' : 'learning'
}
</script>

<template>
  <nav class="rail" :aria-label="t('studio.rail.label')">
    <section v-for="group in groups" :key="group.id" class="group" :aria-labelledby="`rail-${group.id}`">
      <h3 :id="`rail-${group.id}`" class="question">{{ t(`studio.rail.questions.${group.id}`) }}</h3>
      <button
        v-for="id in group.workspaces" :key="id" class="tool" :aria-pressed="studio.workspaceId === id" :data-help="helpForWorkspace(id)"
        @click="openWorkspace(id)"
      >
        <component :is="ICONS[id] ?? ScanLine" :size="15" :stroke-width="1.75" aria-hidden="true" />
        <span>{{ t(`studio.workspaces.${id}`) }}</span>
      </button>
    </section>
    <section v-if="isNative" class="group">
      <h3 class="question">{{ t('studio.rail.questions.live') }}</h3>
      <button class="tool live" :aria-pressed="inLive" @click="openWorkspace('live')">
        <Radio :size="15" :stroke-width="1.75" aria-hidden="true" /><span>{{ t('studio.workspaces.live') }}</span>
      </button>
    </section>
    <section class="group">
      <h3 class="question">{{ t('studio.rail.questions.guide') }}</h3>
      <button class="tool" :aria-pressed="studio.workspaceId === 'listen'" data-testid="rail-listen" data-help="guide.companion" @click="openWorkspace('listen')">
        <Headphones :size="15" :stroke-width="1.75" aria-hidden="true" /><span>{{ t('studio.workspaces.listen') }}</span>
      </button>
      <button class="tool tour" :aria-pressed="studio.inspectorTab === 'learning'" data-testid="rail-tour" data-help="guide.tour" @click="toggleTour">
        <Compass :size="15" :stroke-width="1.75" aria-hidden="true" /><span>{{ t('learning.invite.restore') }}</span>
      </button>
    </section>
  </nav>
</template>

<style scoped lang="scss">
.rail { display: flex; flex: none; flex-direction: column; gap: var(--space-3); width: 176px; padding: var(--space-3) var(--space-2); border-right: 1px solid var(--border); background: var(--panel-1); overflow-y: auto; }
.group { display: grid; gap: 1px; }
.question { margin: 0 0 var(--space-1); padding: 0 var(--space-2); color: var(--text-3); font-size: var(--text-micro); font-weight: 500; line-height: 1.3; }
.tool {
  display: flex; align-items: center; gap: var(--space-2); width: 100%; padding: 5px var(--space-2); border: 0; border-radius: var(--radius-m); background: none;
  color: var(--text-2); font-size: var(--text-small); text-align: left; cursor: pointer; transition: background var(--motion-fast), color var(--motion-fast);
  &:hover { background: var(--raised); color: var(--text); }
  &[aria-pressed='true'] { background: var(--accent-soft); color: var(--text); }
  &:focus-visible { outline: 2px solid var(--focus); outline-offset: -2px; }
}
</style>
