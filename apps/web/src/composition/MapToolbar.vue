<script setup lang="ts">
/** Map controls: optional layers, zoom (time) and secondary elements. Depth is chosen in the inspector, not here. */
import { SlidersHorizontal, Maximize2, ZoomIn, ZoomOut } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import MapLegend from './MapLegend.vue'
import { zoomView } from './geometry'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore, type MapLayer } from '@/stores/exploration'

defineProps<{ summary: boolean; selected: boolean }>()
defineEmits<{ summary: [] }>()
const expanded = ref(false)
const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const LAYERS: MapLayer[] = ['structure', 'ideas', 'energy', 'density', 'register', 'events', 'harmony']

const duration = computed(() => composition.map?.duration ?? 0)
const hidden = computed(() => composition.elements.filter((e) => e.visibility === 'secondary').length)
const counts = computed(() => {
  const parts = composition.regions.length
  const elements = composition.visibleElements.length
  return `${t('composition.overview.parts', { n: parts }, parts)} · ${t('composition.overview.elements', { n: elements }, elements)}`
})

function zoom(factor: number): void {
  const view = exploration.view ?? { start: 0, end: duration.value }
  const next = zoomView(view, factor, (view.start + view.end) / 2, duration.value)
  exploration.view = next.end - next.start >= duration.value - 0.01 ? null : next
}
</script>

<template>
  <div class="toolbar" role="toolbar" :aria-label="t('composition.toolbar')">
    <h2 v-if="!selected">{{ t('composition.overview.title') }}</h2>
    <span v-if="!selected" class="meta">{{ counts }}</span>
    <span class="spacer" />
    <button v-if="!selected" class="btn quiet small" :aria-pressed="summary" @click="$emit('summary')">{{ t('composition.overview.summary') }}</button>
    <button class="btn quiet small" :aria-expanded="expanded" @click="expanded = !expanded"><SlidersHorizontal :size="15" /> {{ t('composition.overview.layersAndGuide') }}</button>
    <div v-if="expanded || selected || exploration.view" class="zoom" role="group" :aria-label="t('composition.zoom')">
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomOut')" @click="zoom(0.67)"><ZoomOut :size="15" /></button>
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomFit')" :disabled="!exploration.view" @click="exploration.view = null"><Maximize2 :size="14" /></button>
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomIn')" @click="zoom(1.5)"><ZoomIn :size="15" /></button>
    </div>
  </div>
  <div v-if="expanded" class="options">
    <div class="layers" role="group" :aria-label="t('composition.layersLabel')">
      <button
        v-for="layer in LAYERS" :key="layer" class="toggle" :aria-pressed="exploration.layers.has(layer)"
        :title="t(`composition.layerHelp.${layer}`)" @click="exploration.toggleLayer(layer)"
      >
        {{ t(`composition.layers.${layer}`) }}
      </button>
    </div>
    <button v-if="hidden" class="btn quiet small" :aria-pressed="composition.showSecondary" @click="composition.showSecondary = !composition.showSecondary">
      {{ composition.showSecondary ? t('composition.hideSecondary') : t('composition.showSecondary', { count: hidden }) }}
    </button>
    <button class="btn quiet small" @click="exploration.resetLayers(); composition.showSecondary = false">{{ t('composition.overview.simpleView') }}</button>
    <MapLegend />
    <span class="meta">{{ t('composition.overview.legendHint') }}</span>
  </div>
</template>

<style scoped lang="scss">
h2 { font-size: 18px; font-weight: 620; margin: 0 6px 0 0; line-height: 1.4; letter-spacing: -.02em; }
.options { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 16px; background: var(--panel); border-bottom: 1px solid var(--border); }
.options :deep(.legend) { padding: 2px 0; flex-basis: 100%; }
.toolbar { flex: none; display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); padding: 16px 18px 6px; }
.layers { display: flex; flex-wrap: wrap; gap: var(--space-1); }
.toggle { padding: 3px 10px; border: 1px solid var(--border); border-radius: 999px; background: none; color: var(--text-3); font-size: var(--text-small); cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
  &:focus-visible { outline: 2px solid var(--focus); outline-offset: 1px; } }
.spacer { flex: 1; }
.zoom { display: flex; }
</style>
