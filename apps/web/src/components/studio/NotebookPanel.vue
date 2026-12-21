<script setup lang="ts">
/**
 * Learning Notebook: keep a finding with its region, layers, scene and a note on how to apply it. The technique
 * library gathers every song's entries by concept, so a technique learned in one song is found from any other.
 */
import { Notify } from 'quasar'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import type { NotebookEntry } from '@/studio/types'
import { useInsightsStore } from '@/stores/insights'
import { useListeningStore } from '@/stores/listening'
import { useNotebookStore } from '@/stores/notebook'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange } from '@/utils/time'

const notebook = useNotebookStore()
const insights = useInsightsStore()
const listening = useListeningStore()
const router = useRouter()
const song = useSongStore()
const studio = useStudioStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const title = ref('')
const body = ref('')
const concept = ref('')
const application = ref('')
const scope = ref<'song' | 'library'>('song')

const entries = computed(() => notebook.entries.filter((entry) => entry.projectId === song.id))
/** Group by technique id when the entry came from an insight, otherwise by the concept the person wrote. */
function techniqueKey(entry: NotebookEntry): string | null {
  const id = (entry.evidence as { techniqueId?: string }).techniqueId
  return id ?? (entry.concept ? entry.concept.trim().toLowerCase() : null)
}

const techniques = computed(() => {
  const groups = new Map<string, NotebookEntry[]>()
  for (const entry of notebook.entries) {
    const key = techniqueKey(entry)
    if (key) groups.set(key, [...(groups.get(key) ?? []), entry])
  }
  return [...groups.entries()]
    .map(([key, list]) => ({
      key, concept: insights.technique(key)?.concept ?? list[0]!.concept ?? key, entries: list,
      songs: new Set(list.map((entry) => entry.projectId)).size,
    }))
    .sort((a, b) => b.entries.length - a.entries.length)
})
const reviewing = ref<string | null>(null)
const historical = computed(() => notebook.opened?.historical ?? false)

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

/** Reopen the saved scene; an entry of another song opens that song first. */
async function revisit(entry: NotebookEntry): Promise<void> {
  if (entry.projectId === song.id) {
    await notebook.open(entry)
    return
  }
  notebook.pendingId = entry.id
  await router.push(`/song/${entry.projectId}`)
}

/** Review: listen to the saved example without its explanation, to check whether the technique is recognised. */
async function listenUnaided(entry: NotebookEntry): Promise<void> {
  await notebook.open(entry)
  if (studio.currentScene) studio.currentScene = { ...studio.currentScene, explanations: [] }
  const steps = (entry.evidence as { listen?: Parameters<typeof listening.prepare>[0] }).listen ?? []
  const region = entry.start !== null && entry.end !== null ? { start: entry.start, end: entry.end } : null
  listening.prepare(steps.length ? steps : region ? [{ label: entry.title, region, source: 'original' }] : [], entry.title)
  void listening.start()
}

function canListen(entry: NotebookEntry): boolean {
  return entry.projectId === song.id && (entry.start !== null || Boolean((entry.evidence as { listen?: unknown[] }).listen?.length))
}

// All entries: this song's list filters them, and the technique library needs the other songs too.
onMounted(() => {
  void notebook.load()
  insights.loadCatalog().catch((error: Error) => console.warn('Technique catalog was not loaded', error.message))
})
</script>

<template>
  <section class="notebook">
    <div class="segmented" role="group" :aria-label="t('studio.notebook.scope')">
      <button :aria-pressed="scope === 'song'" @click="scope = 'song'">{{ t('studio.notebook.thisSong') }}</button>
      <button :aria-pressed="scope === 'library'" @click="scope = 'library'">{{ t('studio.notebook.techniques') }}</button>
    </div>
    <p v-if="historical" class="notice" role="status">{{ t('studio.notebook.historical') }}</p>
    <ul v-if="scope === 'library'" class="entries techniques">
      <li v-for="technique in techniques" :key="technique.key">
        <strong>{{ technique.concept }}</strong>
        <span class="meta">{{ t('studio.notebook.techniqueCount', { entries: technique.entries.length, songs: technique.songs }) }}</span>
        <button class="btn quiet small review" :aria-pressed="reviewing === technique.key" @click="reviewing = reviewing === technique.key ? null : technique.key">
          {{ t('studio.notebook.review') }}
        </button>
        <p v-if="reviewing === technique.key" class="meta">{{ t('studio.notebook.reviewHint') }}</p>
        <div v-for="entry in technique.entries" :key="entry.id" class="example">
          <button class="link" @click="revisit(entry)">{{ entry.title }}</button>
          <template v-if="reviewing === technique.key">
            <button v-if="canListen(entry)" class="btn quiet small" @click="listenUnaided(entry)">{{ t('learning.relisten') }}</button>
            <span v-else-if="entry.projectId !== song.id" class="meta">{{ t('studio.notebook.otherSong') }}</span>
          </template>
          <span v-else-if="entry.application" class="meta">→ {{ entry.application }}</span>
        </div>
      </li>
      <li v-if="!techniques.length" class="meta">{{ t('studio.notebook.noTechniques') }}</li>
    </ul>
    <template v-else>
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
    </template>
  </section>
</template>

<style scoped lang="scss">
.notebook { display: grid; gap: var(--space-3); padding: var(--space-3); }
.new { display: grid; gap: 6px; justify-items: start; .input { width: 100%; } }
.entries { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; li { display: flex; gap: 4px; align-items: flex-start; } }
.example { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.link { padding: 0; border: 0; background: none; color: var(--text); text-align: left; text-decoration: underline; cursor: pointer; }
.review { justify-self: start; }
.techniques li { display: grid; gap: 2px; padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); }
.entry { display: grid; flex: 1; gap: 2px; justify-items: start; padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); text-align: left; cursor: pointer; }
</style>
