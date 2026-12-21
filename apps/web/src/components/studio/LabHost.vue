<script setup lang="ts">
/** The workspace area: one, two side-by-side or two stacked lab panes, as the workspace or the scene declares. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { LAB_COMPONENTS } from '@/components/labs/registry'
import { useStudioStore } from '@/stores/studio'

const studio = useStudioStore()
const { t } = useI18n()

const panes = computed(() => studio.panes.filter((pane) => LAB_COMPONENTS[pane.visualization]))
const layoutClass = computed(() => (panes.value.length > 1 ? studio.split : 'single'))
</script>

<template>
  <div class="host" :class="layoutClass">
    <div v-if="!panes.length" class="empty-state">
      <p>{{ t('studio.host.empty') }}</p>
    </div>
    <div v-for="(pane, index) in panes" :key="`${index}-${pane.visualization}`" class="pane">
      <component :is="LAB_COMPONENTS[pane.visualization]" :pane="pane" :index="index" />
    </div>
  </div>
</template>

<style scoped lang="scss">
.host { display: grid; gap: var(--space-2); height: 100%; min-height: 0; padding: var(--space-2); background: var(--ws); }
.host.single { grid-template: 1fr / 1fr; }
.host.horizontal { grid-template: 1fr / 1fr 1fr; }
.host.vertical { grid-template: 1fr 1fr / 1fr; }
.pane { min-width: 0; min-height: 0; }
@media (width < 1100px) { .host.horizontal { grid-template: 1fr 1fr / 1fr; } }
</style>
