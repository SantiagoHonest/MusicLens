<script setup lang="ts">
import { FileUp, ShieldCheck } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import type { Profile, SessionSummary } from '@/api/types'
import ResearchSessionPicker from '@/components/research/ResearchSessionPicker.vue'
import { useLibraryStore } from '@/stores/library'
import { useResearchStore } from '@/stores/research'
import ProfilePicker from './ProfilePicker.vue'

const open = defineModel<boolean>({ required: true })
const props = defineProps<{ initialFile?: File | null; initialSessionId?: string }>()
const emit = defineEmits<{ closed: [] }>()
const library = useLibraryStore()
const research = useResearchStore()
const router = useRouter()
const { t } = useI18n()

const ACCEPT = '.mp3,.wav,.flac,.m4a,.mid,.midi,audio/*,audio/midi'
const file = ref<File | null>(null)
const title = ref('')
const artist = ref('')
const sessionId = ref('')
const profile = ref<Profile>(library.preferences.defaultProfile)
const progress = ref<number | null>(null)
const error = ref<string | null>(null)
const over = ref(false)
const input = ref<HTMLInputElement>()

const limits = computed(() => library.capabilities?.limits ?? { uploadMb: 500, durationMinutes: 30 })

watch(open, async (value) => {
  if (!value) return
  reset()
  await research.loadWaiting()
  if (props.initialSessionId) {
    sessionId.value = props.initialSessionId
    prefill(research.waiting.find((session) => session.id === props.initialSessionId) ?? null)
  }
  if (props.initialFile) choose(props.initialFile)
})

/** What the mentor expected fills the form, visibly and editable: it is the user who confirms it by importing. */
function prefill(session: SessionSummary | null): void {
  const expected = session?.expected ?? {}
  title.value = (expected.work_title as string | undefined) ?? title.value
  artist.value = (expected.artist as string | undefined) ?? artist.value
}

function reset(): void {
  file.value = null
  title.value = artist.value = sessionId.value = ''
  progress.value = error.value = null
  profile.value = library.preferences.defaultProfile
}

function choose(selected: File | undefined | null): void {
  if (!selected) return
  file.value = selected
  error.value = null
  title.value ||= selected.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ')
}

function onDrop(event: DragEvent): void {
  over.value = false
  choose(event.dataTransfer?.files[0])
}

async function submit(analyse: boolean): Promise<void> {
  if (!file.value) return
  error.value = null
  progress.value = 0
  try {
    const details = { title: title.value, artist: artist.value, profile: profile.value, analyse, researchSessionId: sessionId.value }
    const project = await library.importFile(file.value, details, (share) => (progress.value = share))
    open.value = false
    Notify.create({ message: t('import.done', { title: project.title }) })
    await router.push(`/song/${project.id}`)
  } catch (failure) {
    error.value = (failure as Error).message
    progress.value = null
  }
}
</script>

<template>
  <q-dialog v-model="open" @hide="emit('closed')">
    <div class="dialog" role="dialog" aria-labelledby="import-title">
      <h2 id="import-title">{{ t('import.title') }}</h2>

      <div
        class="drop" :class="{ over, chosen: file }" @dragover.prevent="over = true" @dragleave="over = false"
        @drop.prevent="onDrop"
      >
        <FileUp :size="22" aria-hidden="true" />
        <template v-if="file">
          <strong>{{ file.name }}</strong>
          <span class="meta num">{{ (file.size / 1e6).toFixed(1) }} MB</span>
        </template>
        <template v-else>
          <strong>{{ t('import.drop') }}</strong>
          <span class="meta">{{ t('import.formats', { mb: limits.uploadMb, minutes: limits.durationMinutes }) }}</span>
        </template>
        <button type="button" class="btn small" @click="input?.click()">{{ t('import.choose') }}</button>
        <input ref="input" type="file" :accept="ACCEPT" hidden data-testid="file-input" @change="choose(($event.target as HTMLInputElement).files?.[0])" />
      </div>

      <div v-if="file" class="fields">
        <label class="field"><span>{{ t('import.songTitle') }}</span><input v-model="title" class="input" maxlength="300" /></label>
        <label class="field"><span>{{ t('import.artist') }}</span><input v-model="artist" class="input" maxlength="300" /></label>
        <ResearchSessionPicker v-model="sessionId" @pick="prefill" />
        <ProfilePicker v-model="profile" />
      </div>

      <p class="notice"><ShieldCheck :size="15" />{{ t('import.privacy') }}</p>
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <div v-if="progress !== null" class="progress" role="progressbar" :aria-valuenow="Math.round(progress * 100)" aria-valuemin="0" aria-valuemax="100">
        <span :style="{ transform: `scaleX(${progress})` }" />
        <em class="meta num">{{ t('import.uploading', { percent: Math.round(progress * 100) }) }}</em>
      </div>

      <div class="actions">
        <button class="btn quiet" @click="open = false">{{ t('common.cancel') }}</button>
        <button class="btn" :disabled="!file || progress !== null" @click="submit(false)">{{ t('import.onlyImport') }}</button>
        <button class="btn primary" :disabled="!file || progress !== null" @click="submit(true)">{{ t('import.start') }}</button>
      </div>
    </div>
  </q-dialog>
</template>

<style scoped lang="scss">
.drop {
  display: grid;
  justify-items: center;
  gap: 4px;
  padding: 24px 16px;
  border: 1.5px dashed var(--border-strong);
  border-radius: var(--radius-m);
  background: var(--bg);
  text-align: center;

  &.over {
    border-color: var(--accent);
    background: var(--accent-soft);
  }

  &.chosen {
    border-style: solid;
  }

  svg {
    color: var(--accent);
  }

  .btn {
    margin-top: 8px;
  }
}

.fields {
  display: grid;
  gap: 12px;
  margin-top: 16px;
}

.notice {
  margin-top: 14px;
}

.progress {
  position: relative;
  height: 4px;
  margin-top: 14px;
  border-radius: 2px;
  background: var(--panel);

  span {
    position: absolute;
    inset: 0;
    border-radius: 2px;
    background: var(--accent);
    transform-origin: left;
  }

  em {
    position: absolute;
    top: 8px;
    font-style: normal;
  }
}
</style>
