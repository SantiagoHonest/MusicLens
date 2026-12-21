<script setup lang="ts">
/** Sessions the mentor prepared that still wait for their recording: a quiet band, not a dashboard. */
import { Mic, Trash2, Upload } from '@lucide/vue'
import { useI18n } from 'vue-i18n'
import { useResearchStore } from '@/stores/research'

defineEmits<{ import: [sessionId: string]; record: [sessionId: string] }>()
const research = useResearchStore()
const { t } = useI18n()
</script>

<template>
  <section v-if="research.waiting.length" class="waiting" :aria-label="t('research.waitingTitle')" data-testid="waiting-sessions">
    <h2>{{ t('research.waitingTitle') }}</h2>
    <p class="meta">{{ t('research.waitingHint') }}</p>
    <ul>
      <li v-for="session in research.waiting" :key="session.id">
        <span>
          <strong class="music">{{ session.title }}</strong>
          <span v-if="session.learningGoal" class="meta"> · {{ session.learningGoal }}</span>
        </span>
        <span class="buttons">
          <button class="btn small" @click="$emit('import', session.id)"><Upload :size="14" />{{ t('research.waitingImport') }}</button>
          <button class="btn small" @click="$emit('record', session.id)"><Mic :size="14" />{{ t('research.waitingRecord') }}</button>
          <button class="btn quiet small icon" :aria-label="t('research.remove')" @click="research.remove(session.id)"><Trash2 :size="14" /></button>
        </span>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
.waiting { margin-bottom: var(--space-4); padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-1); }
h2 { margin: 0 0 2px; font-size: var(--text-panel); font-weight: 600; }
ul { display: grid; gap: var(--space-2); margin: var(--space-2) 0 0; padding: 0; list-style: none; }
li { display: flex; justify-content: space-between; align-items: center; gap: var(--space-3); }
.buttons { display: flex; gap: 6px; flex-shrink: 0; }
</style>
