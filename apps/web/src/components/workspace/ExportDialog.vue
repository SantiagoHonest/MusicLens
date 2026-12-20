<script setup lang="ts">
import { Notify } from 'quasar'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, download, readError } from '@/api/client'
import { useSongStore } from '@/stores/song'

type Format = 'midi' | 'json' | 'markdown' | 'zip'
const open = defineModel<boolean>({ required: true })
const song = useSongStore()
const { t } = useI18n()
const format = ref<Format>('midi')
const includeAudio = ref(false)
const busy = ref(false)
const EXTENSIONS: Record<Format, string> = { midi: 'mid', json: 'json', markdown: 'md', zip: 'zip' }

async function save(): Promise<void> {
  busy.value = true
  try {
    const response = await api.raw('/exports', { projectId: song.id, format: format.value, includeAudio: includeAudio.value })
    if (!response.ok) throw await readError(response)
    const stem = (song.project?.title ?? 'musiclens').replace(/[^\p{L}\p{N} _-]+/gu, '').trim() || 'musiclens'
    await download(response, `${stem}.${EXTENSIONS[format.value]}`)
    Notify.create({ message: t('exports.done') })
    open.value = false
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <q-dialog v-model="open">
    <div class="dialog" role="dialog" aria-labelledby="export-title">
      <h2 id="export-title">{{ t('exports.title') }}</h2>
      <fieldset class="formats">
        <label v-for="item in (['midi', 'json', 'markdown', 'zip'] as const)" :key="item" class="option" :class="{ checked: format === item }">
          <input v-model="format" type="radio" name="format" :value="item" />
          <span><strong>{{ t(`exports.${item}`) }}</strong><span class="meta">{{ t(`exports.${item}Hint`) }}</span></span>
        </label>
      </fieldset>
      <label v-if="format === 'zip'" class="check"><input v-model="includeAudio" type="checkbox" />{{ t('exports.includeAudio') }}</label>
      <p v-if="format === 'zip' && includeAudio" class="notice warning">{{ t('exports.audioWarning') }}</p>
      <div class="actions">
        <button class="btn quiet" @click="open = false">{{ t('common.cancel') }}</button>
        <button class="btn primary" :disabled="busy" @click="save">{{ t('exports.download') }}</button>
      </div>
    </div>
  </q-dialog>
</template>

<style scoped lang="scss">
.formats {
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
  border: 0;
}

.option {
  display: flex;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  cursor: pointer;

  &.checked {
    border-color: var(--accent);
    background: var(--accent-soft);
  }

  input {
    margin-top: 3px;
    accent-color: var(--accent);
  }

  > span {
    display: grid;
  }
}

.check {
  display: flex;
  gap: 8px;
  margin-top: 12px;
  accent-color: var(--accent);
}

.notice {
  margin-top: 8px;
}
</style>
