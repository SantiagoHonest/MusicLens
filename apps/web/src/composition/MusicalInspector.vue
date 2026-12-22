<script setup lang="ts">
/** The shared inspector: shows whatever is selected (comparison, idea, element, region) or the piece summary. */
import { computed } from 'vue'
import CompareInspector from './CompareInspector.vue'
import CompositionSummary from './CompositionSummary.vue'
import ElementInspector from './ElementInspector.vue'
import IdeaInspector from './IdeaInspector.vue'
import RegionInspector from './RegionInspector.vue'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'

const composition = useCompositionStore()
const exploration = useExplorationStore()

const compared = computed(() => {
  const pair = exploration.compare
  const a = pair && composition.region(pair[0])
  const b = pair && composition.region(pair[1])
  return a && b ? { a, b } : null
})
const idea = computed(() => composition.ideas.find((i) => i.id === exploration.ideaId) ?? null)
const element = computed(() => composition.element(exploration.elementId))
const region = computed(() => composition.region(exploration.regionId))
</script>

<template>
  <aside class="musical-inspector" aria-live="polite">
    <CompareInspector v-if="compared" :a="compared.a" :b="compared.b" />
    <IdeaInspector v-else-if="idea" :key="idea.id" :idea="idea" />
    <ElementInspector v-else-if="element" :element="element" />
    <RegionInspector v-else-if="region" :region="region" />
    <CompositionSummary v-else-if="composition.map" :map="composition.map" />
  </aside>
</template>

<style scoped lang="scss">
.musical-inspector { padding: var(--space-3) var(--space-4); overflow: auto; }
</style>
