<script setup lang="ts">
/** Navigation by intention, with words: each tab answers one question about the piece. */
import StudioInbox from '@/components/studio/StudioInbox.vue'
import { useI18n } from 'vue-i18n'
import { INTENTS, useExplorationStore } from '@/stores/exploration'

const exploration = useExplorationStore()
const { t } = useI18n()
</script>

<template>
  <nav class="intents" :aria-label="t('intents.label')">
    <div role="tablist" class="tabs">
      <button
        v-for="intent in INTENTS" :key="intent" role="tab" class="tab" :data-testid="`intent-${intent}`"
        :aria-selected="exploration.intent === intent" :title="t(`intents.questions.${intent}`)" @click="exploration.openIntent(intent)"
      >
        {{ t(`intents.${intent}`) }}
      </button>
    </div>
    <span class="question meta">{{ t(`intents.questions.${exploration.intent}`) }}</span>
    <StudioInbox />
  </nav>
</template>

<style scoped lang="scss">
.intents { display: flex; align-items: center; gap: var(--space-4); padding: 0 var(--space-3); border-bottom: 1px solid var(--border); background: var(--surface); }
.tabs { display: flex; min-width: 0; overflow-x: auto; }
.tab { padding: 10px 12px 8px; border: none; border-bottom: 2px solid transparent; background: none; color: var(--text-2); font-size: var(--text-panel); cursor: pointer;
  &[aria-selected='true'] { border-bottom-color: var(--accent); color: var(--text); font-weight: 600; }
  &:hover { color: var(--text); }
  &:focus-visible { outline: 2px solid var(--focus); outline-offset: -2px; } }
.question { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
