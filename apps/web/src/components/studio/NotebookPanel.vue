<script setup lang="ts">
/** Learning Notebook: keep a finding with its region, layers, scene and a note on how to apply it. */
import { Notify } from 'quasar'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useNotebookStore } from '@/stores/notebook'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange } from '@/utils/time'

const notebook = useNotebookStore()
const song = useSongStore()
const studio = useStudioStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const title = ref('')
const body = ref('')
const concept = ref('')
const application = ref('')

const entries = computed(() => notebook.entries.filter((entry) => entry.projectId === song.id))

async function keep(): Promise<void> {
  if (!song.id || !title.value.trim()) return
  try {
    await notebook.add(song.id, {
      title: title.value.trim(), body: body.value, concept: concept.value || null, application: application.value || null, kind: 'interpretation',
      start: workspace.selection?.start ?? null, end: workspace.selection?.end ?? null, elements: workspace.selectedTrackKeys,
      visualization: studio.panes[studio.activePane]?.visualization ?? null, presentationId: studio.currentScene?.id ?? null,
    })
    title.value = body.value = concept.value = application.value = ''
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function revisit(entry: (typeof entries.value)[number]): void {
  if (entry.start !== null && entry.end !== null) workspace.select({ start: entry.start, end: entry.end }, entry.elements)
  if (entry.visualization) studio.openVisualization(entry.visualization)
}

onMounted(() => notebook.load(song.id || undefined))
</script>

<template>
  <section class="notebook">
    <form class="new" @submit.prevent="keep">
      <input v-model="title" class="input" maxlength="200" :placeholder="t('studio.notebook.title')">
      <textarea v-model="body" class="input" rows="2" :placeholder="t('studio.notebook.body')" />
      <input v-model="concept" class="input" maxlength="200" :placeholder="t('studio.notebook.concept')">
      <textarea v-model="application" class="input" rows="2" :placeholder="t('studio.notebook.application')" />
      <p class="meta">{{ workspace.selection ? t('studio.notebook.withRegion', { range: formatRange(workspace.selection) }) : t('studio.notebook.noRegion') }}</p>
      <button class="btn primary small" :disabled="!title.trim()">{{ t('studio.notebook.keep') }}</button>
    </form>
    <ul class="entries">
      <li v-for="entry in entries" :key="entry.id">
        <button class="entry" @click="revisit(entry)">
          <span class="kind" :class="entry.kind">{{ t(`studio.kinds.${entry.kind}`) }}</span>
          <strong>{{ entry.title }}</strong>
          <span v-if="entry.concept" class="chip">{{ entry.concept }}</span>
          <span v-if="entry.start !== null && entry.end !== null" class="meta num">{{ formatRange({ start: entry.start, end: entry.end }) }}</span>
          <span v-if="entry.body" class="meta">{{ entry.body }}</span>
          <span v-if="entry.application" class="meta">→ {{ entry.application }}</span>
        </button>
        <button class="btn quiet small icon" :aria-label="t('common.delete')" @click="notebook.remove(entry.id)">×</button>
      </li>
    </ul>
    <p v-if="!entries.length" class="meta">{{ t('studio.notebook.empty') }}</p>
  </section>
</template>

<style scoped lang="scss">
.notebook { display: grid; gap: var(--space-3); padding: var(--space-3); }
.new { display: grid; gap: 6px; justify-items: start; .input { width: 100%; } }
.entries { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; li { display: flex; gap: 4px; align-items: flex-start; } }
.entry { display: grid; flex: 1; gap: 2px; justify-items: start; padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); text-align: left; cursor: pointer; }
</style>
