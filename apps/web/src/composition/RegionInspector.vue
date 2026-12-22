<script setup lang="ts">
/** Inspector of a compositional region (level 2): its sections, active elements, what changes on entry, listening. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CompositionalRegion, MusicalElement } from './types'
import PlaybackActions from './PlaybackActions.vue'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { formatRange } from '@/utils/time'

const props = defineProps<{ region: CompositionalRegion }>()

const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const elementsOf = (ids: string[]) => ids.map((id) => composition.element(id)).filter((e): e is MusicalElement => Boolean(e))
const active = computed(() => elementsOf(props.region.elements))
const added = computed(() => elementsOf(props.region.changes.added))
const removed = computed(() => elementsOf(props.region.changes.removed))
const index = computed(() => composition.regions.findIndex((r) => r.id === props.region.id))
const previous = computed(() => composition.regions[index.value - 1] ?? null)
const next = computed(() => composition.regions[index.value + 1] ?? null)
const title = computed(() => `${props.region.letter ?? ''}${props.region.variant ? `·${props.region.variant + 1}` : ''}`)
const label = computed(() => [title.value, props.region.name].filter(Boolean).join(' · ') || formatRange(props.region))

function zoomToRegion(): void {
  const margin = (props.region.end - props.region.start) * 0.08
  exploration.view = { start: Math.max(0, props.region.start - margin), end: Math.min(composition.map!.duration, props.region.end + margin) }
}
</script>

<template>
  <section class="inspector" :aria-label="label">
    <header class="head">
      <h3 class="name">{{ label }}</h3>
      <span class="meta num">{{ formatRange(region) }}</span>
    </header>
    <h4 class="label">{{ t('composition.listen') }}</h4>
    <PlaybackActions :span="region" :label="label" />

    <template v-if="added.length || removed.length">
      <h4 class="label">{{ t('composition.onEntry') }}</h4>
      <p v-if="added.length" class="change">{{ t('composition.appears', { list: added.map((e) => e.name).join(', ') }) }}</p>
      <p v-if="removed.length" class="change">{{ t('composition.disappears', { list: removed.map((e) => e.name).join(', ') }) }}</p>
    </template>

    <div class="row">
      <button class="btn quiet small" @click="zoomToRegion">{{ t('composition.zoomRegion') }}</button>
      <button v-if="previous" class="btn quiet small" @click="exploration.startCompare(previous.id, region.id)">{{ t('composition.comparePrevious') }}</button>
      <button v-if="next" class="btn quiet small" @click="exploration.startCompare(region.id, next.id)">{{ t('composition.compareNext') }}</button>
    </div>
    <details>
      <summary>Elementos y secciones</summary>
      <h4 class="label">{{ t('composition.activeElements') }}</h4>
      <ul class="chips">
        <li v-for="e in active" :key="e.id">
          <button class="chip-btn" @click="exploration.selectElement(e.id)">
            <span class="swatch" :style="{ background: `var(--element-${e.colorIndex})` }" />{{ e.name }}
          </button>
        </li>
        <li v-if="!active.length" class="meta">{{ t('composition.noActive') }}</li>
      </ul>

      <p v-if="region.nameKind === 'interpretation'" class="meta">{{ t('composition.regionNameHelp') }}</p>
      <p v-if="region.long" class="meta">{{ t('composition.longRegionHelp') }}</p>
      <p class="meta">{{ t('composition.regionSections', { list: region.sectionLabels.join(', ') }) }}</p>
    </details>
  </section>
</template>

<style scoped lang="scss">
.inspector { display: grid; gap: var(--space-2); }
.head { display: flex; align-items: baseline; justify-content: space-between; gap: var(--space-2); }
.name { margin: 0; font-size: var(--text-panel); }
.meta, .change { margin: 0; }
.label { margin: var(--space-2) 0 0; color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.chips { display: flex; flex-wrap: wrap; gap: var(--space-1); margin: 0; padding: 0; list-style: none; }
.chip-btn { display: inline-flex; align-items: center; gap: 6px; padding: 2px 8px; border: 1px solid var(--border); border-radius: var(--radius-m);
  background: none; color: var(--text-2); cursor: pointer; &:hover { border-color: var(--border-strong); color: var(--text); } }
.swatch { width: 9px; height: 9px; border-radius: 2px; }
.row { display: flex; flex-wrap: wrap; gap: var(--space-1); }
</style>
