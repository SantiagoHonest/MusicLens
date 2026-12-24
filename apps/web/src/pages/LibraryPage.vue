<script setup lang="ts">
import { Mic, Search, Upload } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Project } from '@/api/types'
import ImportDialog from '@/components/library/ImportDialog.vue'
import IdentityDialog from '@/components/identity/IdentityDialog.vue'
import WaitingSessions from '@/components/research/WaitingSessions.vue'
import ProjectRow from '@/components/library/ProjectRow.vue'
import RecordDialog from '@/components/library/RecordDialog.vue'
import { confirmAction } from '@/composables/useConfirm'
import { useLibraryStore } from '@/stores/library'
import { useResearchStore } from '@/stores/research'

const library = useLibraryStore()
const research = useResearchStore()
const { t } = useI18n()
const importing = ref(false)
const recording = ref(false)
const waitingSessionId = ref('')
const editing = ref<Project | null>(null)
const droppedFile = ref<File | null>(null)
const dragging = ref(false)

const filtered = computed(() => Object.entries(library.filters).some(([key, value]) => key !== 'order' && value))

let searchTimer: ReturnType<typeof setTimeout> | undefined
watch(() => ({ ...library.filters }), () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => void library.loadProjects(), 180)
})

onMounted(() => {
  void library.loadProjects()
  void research.loadWaiting()
})

function startWaiting(sessionId: string, mode: 'import' | 'record'): void {
  waitingSessionId.value = sessionId
  if (mode === 'import') importing.value = true
  else recording.value = true
}

function clearFilters(): void {
  library.filters = { query: '', artist: '', status: '', tag: '', order: library.filters.order }
}

function onDrop(event: DragEvent): void {
  dragging.value = false
  const file = event.dataTransfer?.files[0]
  if (file) {
    droppedFile.value = file
    importing.value = true
  }
}

async function remove(project: Project): Promise<void> {
  const confirmed = await confirmAction(t('library.deleteTitle', { title: project.title }), t('library.deleteBody'), t('common.delete'))
  if (!confirmed) return
  try {
    await library.deleteProject(project.id)
    Notify.create({ message: t('library.deleted') })
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

async function reanalyse(project: Project): Promise<void> {
  try {
    await library.analyse(project.id, library.preferences.defaultProfile)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}
</script>

<template>
  <div class="library" :class="{ dragging }" @dragover.prevent="dragging = true" @dragleave.self="dragging = false" @drop.prevent="onDrop">
    <header>
      <div>
        <h1 class="music">{{ t('library.title') }}</h1>
        <p class="meta">{{ t('library.subtitle', { n: library.projects.length }, library.projects.length) }}</p>
      </div>
      <div class="actions">
        <button class="btn" @click="recording = true"><Mic :size="16" />{{ t('library.record') }}</button>
        <button class="btn primary large" @click="importing = true"><Upload :size="16" />{{ t('library.import') }}</button>
      </div>
    </header>

    <WaitingSessions @import="startWaiting($event, 'import')" @record="startWaiting($event, 'record')" />

    <div v-if="library.projects.length || filtered" class="filters" role="search">
      <label class="search">
        <Search :size="15" aria-hidden="true" />
        <span class="visually-hidden">{{ t('library.search') }}</span>
        <input v-model="library.filters.query" class="input" type="search" :placeholder="t('library.search')" />
      </label>
      <select v-model="library.filters.artist" class="input" :aria-label="t('library.artist')">
        <option value="">{{ t('library.allArtists') }}</option>
        <option v-for="artist in library.artists" :key="artist" :value="artist">{{ artist }}</option>
      </select>
      <select v-model="library.filters.status" class="input" :aria-label="t('library.status')">
        <option value="">{{ t('library.allStatus') }}</option>
        <option v-for="status in ['succeeded', 'partial', 'running', 'queued', 'failed', 'none']" :key="status" :value="status">
          {{ t(`status.${status}`) }}
        </option>
      </select>
      <select v-if="library.tags.length" v-model="library.filters.tag" class="input" :aria-label="t('library.tag')">
        <option value="">{{ t('library.allTags') }}</option>
        <option v-for="tag in library.tags" :key="tag" :value="tag">{{ tag }}</option>
      </select>
      <select v-model="library.filters.order" class="input order" :aria-label="t('library.order')">
        <option value="recent">{{ t('library.orderRecent') }}</option>
        <option value="created">{{ t('library.orderCreated') }}</option>
        <option value="title">{{ t('library.orderTitle') }}</option>
        <option value="artist">{{ t('library.orderArtist') }}</option>
        <option value="duration">{{ t('library.orderDuration') }}</option>
      </select>
    </div>

    <div v-if="library.projects.length" class="table" role="table" :aria-label="t('library.title')">
      <div class="head" role="row">
        <span role="columnheader">{{ t('library.columnTitle') }}</span>
        <span role="columnheader">{{ t('library.columnForm') }}</span>
        <span role="columnheader" class="right">{{ t('library.columnDuration') }}</span>
        <span role="columnheader">{{ t('library.columnStatus') }}</span>
        <span role="columnheader">{{ t('library.columnLast') }}</span>
        <span />
      </div>
      <ProjectRow
        v-for="project in library.projects" :key="project.id" :project="project" :job="library.jobFor(project.id)"
        @edit="editing = project" @remove="remove(project)" @reanalyse="reanalyse(project)"
        @cancel="(jobId) => library.cancel(jobId)"
      />
    </div>

    <div v-else-if="filtered && library.loaded" class="empty">
      <p>{{ t('library.noResults') }}</p>
      <button class="btn" @click="clearFilters">{{ t('library.clearFilters') }}</button>
    </div>

    <div v-else-if="library.loaded" class="empty first">
      <svg viewBox="0 0 240 64" width="240" height="64" aria-hidden="true" class="illustration">
        <rect x="0" y="8" width="70" height="14" rx="3" />
        <rect x="74" y="8" width="56" height="14" rx="3" class="b" />
        <rect x="134" y="8" width="70" height="14" rx="3" />
        <text x="6" y="19">A</text><text x="80" y="19">B</text><text x="140" y="19">A′</text>
        <rect x="0" y="30" width="204" height="6" rx="2" class="layer" />
        <rect x="74" y="40" width="130" height="6" rx="2" class="layer" />
        <rect x="134" y="50" width="70" height="6" rx="2" class="layer" />
      </svg>
      <h2 class="music">{{ t('library.emptyTitle') }}</h2>
      <p class="muted">{{ t('library.emptyBody') }}</p>
      <div class="actions">
        <button class="btn primary large" @click="importing = true"><Upload :size="16" />{{ t('library.import') }}</button>
        <button class="btn" @click="recording = true"><Mic :size="16" />{{ t('library.record') }}</button>
      </div>
    </div>

    <ImportDialog v-model="importing" :initial-file="droppedFile" :initial-session-id="waitingSessionId" @closed="droppedFile = null; waitingSessionId = ''" />
    <RecordDialog v-model="recording" :initial-session-id="waitingSessionId" />
    <IdentityDialog :project="editing" @close="editing = null" />
  </div>
</template>

<style scoped lang="scss">
.library {
  min-height: 100%;
  max-width: 1240px;
  padding: 32px 40px 48px;

  &.dragging {
    outline: 2px dashed var(--accent);
    outline-offset: -12px;
  }
}

header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;

  h1 {
    font-size: 28px;
    font-weight: 600;
    line-height: 1.1;
  }
}

.actions {
  display: flex;
  gap: 8px;
}

.btn.large {
  min-height: 36px;
  padding: 0 16px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;

  .input {
    width: auto;
  }
}

.search {
  position: relative;
  flex: 1 1 260px;

  svg {
    position: absolute;
    top: 9px;
    left: 10px;
    color: var(--text-2);
  }

  .input {
    width: 100%;
    padding-left: 32px;
  }
}

.table {
  border-top: 1px solid var(--border);
}

.head {
  display: grid;
  grid-template-columns: minmax(170px, 2.2fr) minmax(90px, 1.6fr) 64px 120px 120px 40px;
  gap: 16px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  color: var(--text-2);
  font-size: 12px;

  .right {
    text-align: right;
  }
}

.empty {
  display: grid;
  justify-items: start;
  gap: 12px;
  padding: 48px 0;

  &.first {
    max-width: 480px;
    padding-top: 72px;

    h2 {
      font-size: 22px;
    }
  }
}

.illustration {
  margin-bottom: 8px;
  fill: color-mix(in srgb, var(--accent) 24%, transparent);

  .b {
    fill: color-mix(in srgb, var(--role-pulso) 28%, transparent);
  }

  .layer {
    fill: var(--grid-strong);
  }

  text {
    fill: var(--text);
    font: italic 600 10px var(--font-music);
  }
}

@media (max-width: 900px) {
  .library {
    padding: 20px 16px;
  }

  .head {
    display: none;
  }
}
</style>
