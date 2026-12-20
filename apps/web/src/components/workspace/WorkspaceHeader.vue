<script setup lang="ts">
import { ArrowLeft, Download, FileCheck2, PanelRight, RotateCw } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useLibraryStore } from '@/stores/library'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { prettyChord } from '@/utils/music'

defineEmits<{ export: []; reference: []; reanalyse: [] }>()
const song = useSongStore()
const library = useLibraryStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const editing = ref<'title' | 'artist' | null>(null)
const draft = ref('')

const job = computed(() => library.jobFor(song.id))
const running = computed(() => job.value && ['queued', 'running'].includes(job.value.status))
const status = computed(() => (running.value ? job.value!.status : song.project?.analysisStatus ?? 'none'))
const key = computed(() => song.harmony?.key)
const tempo = computed(() => song.beatMap?.tempo)

function edit(field: 'title' | 'artist'): void {
  editing.value = field
  draft.value = (field === 'title' ? song.project?.title : song.project?.artist) ?? ''
}

async function commit(): Promise<void> {
  const field = editing.value
  editing.value = null
  if (!field || !song.project) return
  const value = draft.value.trim()
  if (field === 'title' && !value) return
  await library.updateProject(song.id, { [field]: value || null })
  song.project = { ...song.project, [field]: value || null }
}
</script>

<template>
  <header class="header">
    <RouterLink to="/" class="btn quiet icon" :aria-label="t('workspace.back')" :title="t('workspace.back')"><ArrowLeft :size="18" /></RouterLink>

    <div class="identity">
      <input
        v-if="editing === 'title'" v-model="draft" class="input title-input" aria-label="Título" autofocus
        @blur="commit" @keydown.enter="commit" @keydown.esc="editing = null"
      />
      <button v-else class="title music" :title="t('workspace.rename')" @click="edit('title')">{{ song.project?.title }}</button>
      <input
        v-if="editing === 'artist'" v-model="draft" class="input artist-input" aria-label="Artista" autofocus
        @blur="commit" @keydown.enter="commit" @keydown.esc="editing = null"
      />
      <button v-else class="artist" :title="t('workspace.rename')" @click="edit('artist')">{{ song.project?.artist || t('library.noArtist') }}</button>
    </div>

    <dl class="facts">
      <div v-if="tempo && song.beatMap?.pulse?.clear">
        <dt class="visually-hidden">Tempo</dt>
        <dd class="num">{{ tempo.stable ? t('workspace.tempo', { bpm: Math.round(tempo.median) }) : t('workspace.tempoRange', { min: Math.round(tempo.min), max: Math.round(tempo.max) }) }}</dd>
      </div>
      <div v-else-if="song.beatMap?.pulse"><dd class="muted">{{ t('workspace.noPulse') }}</dd></div>
      <div v-if="key?.label" :title="t('workspace.keyCandidate')">
        <dt class="visually-hidden">{{ t('workspace.keyCandidate') }}</dt>
        <dd>
          <span class="music">{{ prettyChord(key.label.split(' ')[0]!) }} {{ key.label.split(' ')[1] }}</span>
          <span v-if="key.ambiguous" class="meta"> · {{ t('workspace.ambiguous') }}</span>
        </dd>
      </div>
    </dl>

    <StatusBadge :status="status" :progress="running ? job?.progress : null" />

    <div class="actions">
      <button class="btn quiet small" :disabled="Boolean(running)" @click="$emit('reanalyse')"><RotateCw :size="14" />{{ t('workspace.analysis') }}</button>
      <button class="btn quiet small" @click="$emit('reference')"><FileCheck2 :size="14" />{{ t('workspace.reference') }}</button>
      <button class="btn small" @click="$emit('export')"><Download :size="14" />{{ t('workspace.export') }}</button>
      <button
        class="btn quiet small icon" :aria-pressed="workspace.layout.mentorOpen"
        :aria-label="workspace.layout.mentorOpen ? t('workspace.mentorClose') : t('workspace.mentorOpen')"
        @click="workspace.layout.mentorOpen = !workspace.layout.mentorOpen"
      >
        <PanelRight :size="15" />
      </button>
    </div>
  </header>
</template>

<style scoped lang="scss">
.header {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 52px;
  padding: 0 12px;
  border-bottom: 1px solid var(--border);
  background: var(--surface);
}

.identity {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;

  button {
    overflow: hidden;
    padding: 2px 4px;
    border: 0;
    border-radius: 4px;
    background: none;
    text-overflow: ellipsis;
    white-space: nowrap;
    cursor: text;

    &:hover {
      background: var(--panel);
    }
  }
}

.title {
  max-width: 38vw;
  font-size: 20px;
  font-weight: 600;
}

.artist {
  color: var(--text-2);
}

.title-input {
  width: 320px;
  font-family: var(--font-music);
  font-size: 18px;
}

.artist-input {
  width: 200px;
}

.facts {
  display: flex;
  gap: 14px;
  margin: 0 0 0 4px;
  padding-left: 14px;
  border-left: 1px solid var(--border);

  dd {
    margin: 0;
    white-space: nowrap;
  }
}

.actions {
  display: flex;
  gap: 4px;
  margin-left: auto;
}

@media (max-width: 1100px) {
  .facts,
  .actions .quiet:not(.icon) {
    display: none;
  }
}
</style>
