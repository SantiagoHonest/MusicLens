<script setup lang="ts">
/** Common header of the lab: what part of the piece you are looking at, and the way back to the map. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { regionTitle } from '@/composition/labels'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const parts = computed(() => {
  const region = composition.region(exploration.regionId)
  const element = composition.element(exploration.elementId)
  return [region ? regionTitle(region) : t('studio.context.piece'), element?.name].filter(Boolean)
})
</script>

<template>
  <div class="lab-context">
    <span class="meta">{{ t('studio.context.label') }}:</span>
    <span class="where">{{ parts.join(' › ') }}</span>
    <button class="btn quiet small" :title="t('studio.context.backToMapHint')" data-testid="back-to-map" @click="exploration.openIntent('composition')">
      ← {{ t('studio.context.backToMap') }}
    </button>
  </div>
</template>

<style scoped lang="scss">
.lab-context { display: flex; flex: 0 1 auto; align-items: center; gap: var(--space-2); min-width: 0; }
.where { min-width: 0; max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lab-context .btn { flex: none; }
</style>
