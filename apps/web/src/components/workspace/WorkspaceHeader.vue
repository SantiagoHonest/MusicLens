<script setup lang="ts">
import { ArrowLeft, Download, FileCheck2, PanelRight, RotateCw } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useLibraryStore } from '@/stores/library'
import { useSongStore } from '@/stores/song'
import { useExplorationStore } from '@/stores/exploration'
import { prettyChord } from '@/utils/music'

defineEmits<{ export: []; reference: []; reanalyse: []; identity: [] }>()
const song = useSongStore()
const library = useLibraryStore()
const panelOpen = defineModel<boolean>('panelOpen', { required: true })
const exploration = useExplorationStore()
const simple = computed(() => exploration.intent === 'composition' || exploration.intent === 'language')
const { t } = useI18n()

const job = computed(() => library.jobFor(song.id))
const running = computed(() => job.value && ['queued', 'running'].includes(job.value.status))
const status = computed(() => (running.value ? job.value!.status : song.project?.analysisStatus ?? 'none'))
const key = computed(() => song.harmony?.key)
const tempo = computed(() => song.beatMap?.tempo)

</script>

<template>
  <header class="header">
    <RouterLink to="/" class="btn quiet icon" :aria-label="t('workspace.back')" :title="t('workspace.back')"><ArrowLeft :size="18" /></RouterLink>

    <div class="identity">
      <button class="title music" :title="t('identity.edit')" data-testid="open-identity" @click="$emit('identity')">{{ song.project?.displayTitle }}</button>
      <button class="artist" :title="t('identity.edit')" @click="$emit('identity')">
        {{ song.project?.artist || t('library.noArtist') }}
        <span v-if="song.project?.pendingProposals" class="chip" :title="t('identity.pending', { n: song.project.pendingProposals })">{{ song.project.pendingProposals }}</span>
      </button>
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
      <button v-if="simple" class="btn quiet small" popovertarget="song-tools" aria-label="Opciones de canción">Opciones ▾</button>
      <div id="song-tools" :popover="simple ? 'auto' : undefined" :class="{ menu: simple }" @click="simple && ($event.currentTarget as HTMLElement).hidePopover()">
        <button class="btn quiet small" :disabled="Boolean(running)" @click="$emit('reanalyse')"><RotateCw :size="14" />{{ t('workspace.analysis') }}</button>
        <button class="btn quiet small" @click="$emit('reference')"><FileCheck2 :size="14" />{{ t('workspace.reference') }}</button>
        <button class="btn small" @click="$emit('export')"><Download :size="14" />{{ t('workspace.export') }}</button>
      </div>
      <button
        class="btn quiet small" :class="{ icon: !simple }" :aria-pressed="panelOpen"
        :aria-label="panelOpen ? t('workspace.mentorClose') : t('workspace.mentorOpen')"
        @click="panelOpen = !panelOpen"
      >
        <PanelRight :size="15" /><span v-if="simple">Panel de estudio</span>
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

#song-tools:not(.menu) { display: contents; }
.menu {
  position: fixed; inset: 48px 14px auto auto; margin: 0; padding: 6px;
  background: var(--surface); color: var(--text); border: 1px solid var(--border); border-radius: 10px;
  box-shadow: 0 10px 24px #0002;
  &:popover-open { display: grid; gap: 4px; }
  .btn { justify-content: flex-start; }
}
.actions {
  display: flex;
  gap: 4px;
  margin-left: auto;
}

@media (max-width: 1100px) {
  .facts,
  .actions #song-tools:not(.menu) .quiet:not(.icon) {
    display: none;
  }
}
</style>
