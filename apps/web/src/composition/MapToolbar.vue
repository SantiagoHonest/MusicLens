<script setup lang="ts">
/** Map controls: optional layers, zoom (time) and secondary elements. Depth is chosen in the inspector, not here. */
import { Maximize2, ZoomIn, ZoomOut } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { zoomView } from './geometry'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore, type MapLayer } from '@/stores/exploration'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const LAYERS: MapLayer[] = ['structure', 'ideas', 'energy', 'density', 'register', 'events', 'harmony']

const duration = computed(() => composition.map?.duration ?? 0)
const hidden = computed(() => composition.elements.filter((e) => e.visibility !== 'main').length)

function zoom(factor: number): void {
  const view = exploration.view ?? { start: 0, end: duration.value }
  const next = zoomView(view, factor, (view.start + view.end) / 2, duration.value)
  exploration.view = next.end - next.start >= duration.value - 0.01 ? null : next
}
</script>

<template>
  <div class="toolbar" role="toolbar" :aria-label="t('composition.toolbar')">
    <div class="layers" role="group" :aria-label="t('composition.layersLabel')">
      <button
        v-for="layer in LAYERS" :key="layer" class="toggle" :aria-pressed="exploration.layers.has(layer)"
        :title="t(`composition.layerHelp.${layer}`)" @click="exploration.toggleLayer(layer)"
      >
        {{ t(`composition.layers.${layer}`) }}
      </button>
    </div>
    <span class="spacer" />
    <button v-if="hidden" class="btn quiet small" :aria-pressed="composition.showSecondary" @click="composition.showSecondary = !composition.showSecondary">
      {{ composition.showSecondary ? t('composition.hideSecondary') : t('composition.showSecondary', { count: hidden }) }}
    </button>
    <div class="zoom" role="group" :aria-label="t('composition.zoom')">
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomOut')" @click="zoom(0.67)"><ZoomOut :size="15" /></button>
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomFit')" :disabled="!exploration.view" @click="exploration.view = null"><Maximize2 :size="14" /></button>
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomIn')" @click="zoom(1.5)"><ZoomIn :size="15" /></button>
    </div>
  </div>
</template>

<style scoped lang="scss">
.toolbar { flex: none; display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); padding: var(--space-2) var(--space-3); border-bottom: 1px solid var(--border); }
.layers { display: flex; flex-wrap: wrap; gap: var(--space-1); }
.toggle { padding: 3px 10px; border: 1px solid var(--border); border-radius: 999px; background: none; color: var(--text-3); font-size: var(--text-small); cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
  &:focus-visible { outline: 2px solid var(--focus); outline-offset: 1px; } }
.spacer { flex: 1; }
.zoom { display: flex; }
</style>
