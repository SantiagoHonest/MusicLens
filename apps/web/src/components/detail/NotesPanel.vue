<script setup lang="ts">
import { Bot, Trash2 } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Annotation } from '@/api/types'
import { confirmAction } from '@/composables/useConfirm'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange, formatTime } from '@/utils/time'

const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const body = ref('')
const trackKey = ref('')
const editingId = ref<string | null>(null)
const editingBody = ref('')

const anchor = computed(() => workspace.selection ?? { start: player.position, end: null })
const anchorLabel = computed(() =>
  workspace.selection ? t('notes.add', { range: formatRange(workspace.selection) }) : t('notes.addAt', { time: formatTime(player.position, 1) }),
)
const sorted = computed(() => [...song.annotations].sort((a, b) => a.start - b.start))

function rangeOf(note: Annotation): string {
  return note.end == null ? formatTime(note.start, 1) : formatRange({ start: note.start, end: note.end })
}

async function add(): Promise<void> {
  if (!body.value.trim()) return
  try {
    await song.addAnnotation(anchor.value.start, anchor.value.end, body.value.trim(), trackKey.value || null)
    body.value = ''
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function go(note: Annotation): void {
  if (note.end != null) workspace.select({ start: note.start, end: note.end }, note.trackKey ? [note.trackKey] : [])
  workspace.reveal({ start: note.start, end: note.end ?? note.start + 1 }, song.duration)
  void player.seek(note.start)
}

async function saveEdit(note: Annotation): Promise<void> {
  if (!editingBody.value.trim()) return
  await song.editAnnotation(note.id, editingBody.value.trim())
  editingId.value = null
}

async function remove(note: Annotation): Promise<void> {
  if (await confirmAction(t('common.delete'), note.body.slice(0, 120), t('common.delete'))) await song.removeAnnotation(note.id)
}
</script>

<template>
  <div class="notes">
    <form class="composer" @submit.prevent="add">
      <label class="field">
        <span>{{ anchorLabel }}</span>
        <textarea v-model="body" class="input" rows="3" maxlength="4000" :placeholder="t('notes.placeholder')" @keydown.meta.enter="add" />
      </label>
      <div class="row">
        <select v-model="trackKey" class="input" :aria-label="t('notes.track')">
          <option value="">{{ t('notes.allTracks') }}</option>
          <option v-for="track in song.tracks" :key="track.key" :value="track.key">{{ track.label }}</option>
        </select>
        <button class="btn primary small" type="submit" :disabled="!body.trim()">{{ t('common.save') }}</button>
      </div>
    </form>
    <ol v-if="sorted.length" class="list">
      <li v-for="note in sorted" :key="note.id">
        <button class="time num" @click="go(note)">{{ rangeOf(note) }}</button>
        <div class="body">
          <span v-if="note.author === 'mentor'" class="chip"><Bot :size="11" />{{ t('notes.mentor') }}</span>
          <span v-if="note.trackKey" class="chip">{{ song.tracks.find((track) => track.key === note.trackKey)?.label ?? note.trackKey }}</span>
          <form v-if="editingId === note.id" class="edit" @submit.prevent="saveEdit(note)">
            <textarea v-model="editingBody" class="input" rows="2" />
            <button class="btn small primary" type="submit">{{ t('common.save') }}</button>
            <button class="btn small quiet" type="button" @click="editingId = null">{{ t('common.cancel') }}</button>
          </form>
          <p v-else @dblclick="editingId = note.id; editingBody = note.body">{{ note.body }}</p>
        </div>
        <div class="tools">
          <button class="btn quiet small" @click="editingId = note.id; editingBody = note.body">{{ t('common.edit') }}</button>
          <button class="btn quiet small icon" :aria-label="t('common.delete')" @click="remove(note)"><Trash2 :size="13" /></button>
        </div>
      </li>
    </ol>
    <p v-else class="meta">{{ t('notes.empty') }}</p>
  </div>
</template>

<style scoped lang="scss">
.notes {
  display: grid;
  grid-template-columns: minmax(260px, 1fr) minmax(300px, 1.5fr);
  align-items: start;
  gap: 24px;
  height: 100%;
  padding: 12px 16px;
  overflow: auto;
}

.composer {
  display: grid;
  gap: 8px;

  .row {
    display: flex;
    gap: 8px;

    .input {
      flex: 1;
    }
  }
}

.list {
  display: grid;
  gap: 0;
  margin: 0;
  padding: 0;
  list-style: none;

  li {
    display: grid;
    grid-template-columns: 96px 1fr auto;
    gap: 10px;
    padding: 8px 0;
    border-bottom: 1px solid var(--border);
  }
}

.time {
  align-self: start;
  padding: 0;
  border: 0;
  background: none;
  color: var(--accent);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.body {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;

  p {
    width: 100%;
    white-space: pre-wrap;
  }
}

.edit {
  display: grid;
  gap: 4px;
  width: 100%;
}

.tools {
  display: flex;
  opacity: 0.4;
}

li:hover .tools,
.tools:focus-within {
  opacity: 1;
}
</style>
