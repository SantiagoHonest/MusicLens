<script setup lang="ts">
/** What the reading says about the whole piece when nothing is selected. Every sentence is built from the payload. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CompositionMap } from './types'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { usePlayerStore } from '@/stores/player'
import { formatTime } from '@/utils/time'

const props = defineProps<{ map: CompositionMap }>()

const composition = useCompositionStore()
const exploration = useExplorationStore()
const player = usePlayerStore()
const { t } = useI18n()

const MAX_EVENTS = 12

const secondary = computed(() => props.map.elements.filter((e) => e.visibility !== 'main').length)
const longRegions = computed(() => props.map.regions.filter((r) => r.long).length)
const regionsText = computed(() => {
  const count = props.map.regions.length
  if (!longRegions.value) return t('composition.summary.regions', { count })
  if (longRegions.value === 1) return t('composition.summary.regionsLongOne', { count })
  return t('composition.summary.regionsLong', { count, long: longRegions.value })
})
const keyText = computed(() => {
  const key = props.map.key
  if (!key) return t('composition.summary.noKey')
  const others = key.candidates.slice(1, 3).map((c) => c.label).join(', ')
  return key.ambiguous && others ? t('composition.summary.keyAmbiguous', { key: key.label, others }) : t('composition.summary.key', { key: key.label })
})
const majorEvents = computed(() => props.map.events.filter((e) => e.significance === 'major').slice(0, MAX_EVENTS))
</script>

<template>
  <section class="summary" :aria-label="t('composition.summary.title')">
    <h3 class="title">{{ t('composition.summary.title') }}</h3>
    <p>{{ t('composition.summary.elements', { main: composition.mainElements.length, secondary }) }}</p>
    <p>{{ regionsText }}</p>
    <p>{{ map.meter.text }}</p>
    <p>{{ keyText }}</p>
    <p v-if="map.absentSources.length" class="meta">{{ t('composition.summary.absent', { list: map.absentSources.map((s) => s.label).join(', ') }) }}</p>
    <p v-if="map.conflicts.length" class="notice">{{ t('composition.summary.conflicts', { count: map.conflicts.length }) }}</p>

    <template v-if="map.ideas.length">
      <h4 class="label">{{ t('composition.ideas') }}</h4>
      <ul class="plain">
        <li v-for="idea in map.ideas" :key="idea.id">
          <button class="link" @click="exploration.selectIdea(idea.id)">{{ idea.label }}</button>
          <span class="meta">{{ t(idea.elements.length === 1 ? 'composition.summary.ideaLineOne' : 'composition.summary.ideaLine', { count: idea.appearances.length, elements: idea.elements.length }) }}</span>
        </li>
      </ul>
    </template>

    <template v-if="majorEvents.length">
      <h4 class="label">{{ t('composition.events') }}</h4>
      <ul class="plain">
        <li v-for="event in majorEvents" :key="event.id">
          <button class="link num" :title="t('composition.summary.seek')" @click="player.seek(event.time)">{{ formatTime(event.time) }}</button>
          <span>{{ event.title }}</span>
        </li>
      </ul>
    </template>
    <p class="meta hint">{{ t('composition.summary.hint') }}</p>
  </section>
</template>

<style scoped lang="scss">
.summary { display: grid; gap: var(--space-2); p { margin: 0; } }
.title { margin: 0; font-size: var(--text-panel); }
.label { margin: var(--space-2) 0 0; color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.plain { display: grid; gap: var(--space-1); margin: 0; padding: 0; list-style: none; li { display: flex; gap: var(--space-2); align-items: baseline; } }
.link { padding: 0; border: none; background: none; color: var(--accent); cursor: pointer; &:hover { text-decoration: underline; } }
.hint { margin-top: var(--space-2); }
</style>
