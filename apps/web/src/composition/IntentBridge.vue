<script setup lang="ts">
/** Entry to an intent whose questions are answered by lab workspaces: one button per question. */
import { useI18n } from 'vue-i18n'
import { useStudioStore } from '@/stores/studio'

defineProps<{ intent: 'voices' | 'language' }>()

const studio = useStudioStore()
const { t } = useI18n()

const LINKS: Record<'voices' | 'language', string[]> = {
  voices: ['layers', 'voices', 'relationships', 'sound'],
  language: ['harmony', 'motifs', 'notes'],
}
</script>

<template>
  <section class="bridge">
    <h2 class="title">{{ t(`intents.questions.${intent}`) }}</h2>
    <ul class="links">
      <li v-for="id in LINKS[intent]" :key="id">
        <button class="btn" @click="studio.openWorkspace(id)">{{ t(`studio.workspaces.${id}`) }}</button>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
.bridge { display: grid; align-content: start; gap: var(--space-3); padding: var(--space-4); background: var(--ws); flex: 1; }
.title { margin: 0; font-size: var(--text-panel); }
.links { display: flex; flex-wrap: wrap; gap: var(--space-2); margin: 0; padding: 0; list-style: none; }
</style>
