<script setup lang="ts">
/** Chat with a local Ollama model. Answers cite time ranges as [m:ss], which become clickable. */
import { Bot, Plus, Square, Wrench } from '@lucide/vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, readError, readEvents } from '@/api/client'
import type { MentorMessage, MentorSession, MentorStatus, Range, ToolUse } from '@/api/types'
import { useHelpStore } from '@/stores/help'
import { useLibraryStore } from '@/stores/library'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange, parseAnswer } from '@/utils/time'

type StreamPart = { type: 'token'; text: string } | ({ type: 'tool' } & ToolUse) | { type: 'done' } | { type: 'error'; message: string }

const song = useSongStore()
const library = useLibraryStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const help = useHelpStore()
const { t } = useI18n()

const status = ref<MentorStatus | null>(null)
const sessions = ref<MentorSession[]>([])
const sessionId = ref<string | null>(null)
const messages = ref<MentorMessage[]>([])
const draft = ref('')
const streaming = ref<{ text: string; tools: ToolUse[] } | null>(null)
const error = ref<string | null>(null)
const log = ref<HTMLElement>()
let controller: AbortController | null = null

const model = computed({
  get: () => library.preferences.mentorModel ?? status.value?.models.find((item) => item.tools)?.name ?? status.value?.models[0]?.name ?? '',
  set: (value: string) => void library.savePreferences({ mentorModel: value }),
})
const modelInfo = computed(() => status.value?.models.find((item) => item.name === model.value))
const analysisRunning = computed(() => library.activeJobs.some((job) => job.kind === 'analysis' && job.status === 'running'))
const selectionLabel = computed(() => (workspace.selection ? formatRange(workspace.selection) : t('mentor.none')))

async function loadStatus(): Promise<void> {
  status.value = await api.get<MentorStatus>('/mentor/status')
}

async function loadSessions(): Promise<void> {
  sessions.value = await api.get<MentorSession[]>('/sessions', { projectId: song.id })
  if (!sessionId.value && sessions.value[0]) await openSession(sessions.value[0].id)
}

async function openSession(id: string): Promise<void> {
  sessionId.value = id
  messages.value = await api.get<MentorMessage[]>(`/sessions/${id}/messages`)
  await scrollDown()
}

async function newSession(): Promise<string> {
  const created = await api.post<MentorSession>('/sessions', { projectId: song.id })
  sessions.value = [created, ...sessions.value]
  sessionId.value = created.id
  messages.value = []
  return created.id
}

async function scrollDown(): Promise<void> {
  await nextTick()
  log.value?.scrollTo({ top: log.value.scrollHeight })
}

async function send(text = draft.value): Promise<void> {
  const content = text.trim()
  if (!content || streaming.value || !model.value) return
  error.value = null
  draft.value = ''
  const id = sessionId.value ?? (await newSession())
  messages.value = [...messages.value, { id: Date.now(), role: 'user', content, details: {} }]
  streaming.value = { text: '', tools: [] }
  controller = new AbortController()
  const selection = workspace.selection ? { ...workspace.selection, trackKeys: workspace.selectedTrackKeys } : null
  try {
    const response = await api.raw(`/sessions/${id}/messages`, { content, model: model.value, selection }, controller.signal)
    if (!response.ok) throw await readError(response)
    for await (const part of readEvents<StreamPart>(response)) {
      if (part.type === 'token') streaming.value.text += part.text
      else if (part.type === 'tool') streaming.value.tools.push(part)
      else if (part.type === 'error') error.value = part.message
      void scrollDown()
    }
  } catch (failure) {
    if ((failure as Error).name !== 'AbortError') error.value = t('mentor.error', { message: (failure as Error).message })
  } finally {
    streaming.value = null
    controller = null
    await openSession(id)
  }
}

function stop(): void {
  controller?.abort()
}

function cite(range: Range): void {
  workspace.select(range)
  workspace.reveal(range, song.duration)
  void player.seek(range.start)
}

onMounted(async () => {
  await loadStatus()
  if (status.value?.running) await loadSessions()
})
watch(() => song.id, () => {
  sessionId.value = null
  messages.value = []
  if (status.value?.running) void loadSessions()
})
// A question prepared from the context menu: the user reviews it and sends it.
watch(() => help.mentorDraft, (question) => {
  if (!question) return
  draft.value = question
  help.mentorDraft = null
}, { immediate: true })
</script>

<template>
  <div class="mentor">
    <div v-if="status && !status.running" class="off">
      <Bot :size="22" aria-hidden="true" />
      <h3 class="music">{{ t('mentor.offTitle') }}</h3>
      <p class="muted">{{ t('mentor.offBody') }}</p>
      <code>{{ t('mentor.offSteps') }}</code>
      <p class="meta">{{ t('mentor.claude') }}</p>
      <button class="btn small" @click="loadStatus">{{ t('common.retry') }}</button>
    </div>
    <p v-else-if="!status" class="meta pad">{{ t('common.loading') }}</p>

    <template v-else>
      <div class="bar">
        <select v-model="model" class="input" :aria-label="t('mentor.model')">
          <option v-for="item in status.models" :key="item.name" :value="item.name">{{ item.name }}{{ item.parameters ? ` · ${item.parameters}` : '' }}</option>
        </select>
        <select v-if="sessions.length > 1" class="input" :value="sessionId ?? ''" :aria-label="t('mentor.history')" @change="openSession(($event.target as HTMLSelectElement).value)">
          <option v-for="item in sessions" :key="item.id" :value="item.id">{{ new Date(item.createdAt).toLocaleString('es', { dateStyle: 'short', timeStyle: 'short' }) }}</option>
        </select>
        <button class="btn quiet small icon" :aria-label="t('mentor.newChat')" :title="t('mentor.newChat')" @click="newSession"><Plus :size="15" /></button>
      </div>
      <p v-if="modelInfo && !modelInfo.tools" class="meta pad">{{ t('mentor.noTools') }}</p>

      <div ref="log" class="log" aria-live="polite">
        <div v-if="!messages.length && !streaming" class="suggested">
          <h4 class="label">{{ t('mentor.suggested') }}</h4>
          <button v-for="question in song.questions" :key="question" class="question" :disabled="analysisRunning" @click="send(question)">{{ question }}</button>
        </div>
        <article v-for="message in messages" :key="message.id" class="message" :class="message.role">
          <p>
            <template v-for="(part, index) in parseAnswer(message.content)" :key="index">
              <button v-if="part.range" class="cite num" @click="cite(part.range)">{{ part.text }}</button>
              <strong v-else-if="part.bold">{{ part.text }}</strong>
              <template v-else>{{ part.text }}</template>
            </template>
          </p>
          <footer v-if="message.role === 'assistant'" class="meta">
            <span v-if="message.details.tools?.length"><Wrench :size="11" /> {{ t('mentor.tools') }}: {{ message.details.tools.map((tool) => tool.name).join(', ') }}</span>
            <span v-if="message.details.interrupted"> · {{ t('mentor.interrupted') }}</span>
          </footer>
        </article>
        <article v-if="streaming" class="message assistant">
          <p v-if="streaming.text">
            <template v-for="(part, index) in parseAnswer(streaming.text)" :key="index">
              <button v-if="part.range" class="cite num" @click="cite(part.range)">{{ part.text }}</button>
              <strong v-else-if="part.bold">{{ part.text }}</strong>
              <template v-else>{{ part.text }}</template>
            </template>
          </p>
          <p v-else class="meta">{{ t('mentor.thinking') }}</p>
          <footer v-if="streaming.tools.length" class="meta"><Wrench :size="11" /> {{ streaming.tools.map((tool) => tool.name).join(', ') }}</footer>
        </article>
        <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      </div>

      <form class="composer" @submit.prevent="send()">
        <p class="meta context">{{ t('mentor.context') }}: {{ t('mentor.selection') }} <span class="num">{{ selectionLabel }}</span></p>
        <p v-if="analysisRunning" class="notice warning">{{ t('mentor.busy') }}</p>
        <div class="row">
          <textarea v-model="draft" class="input" rows="2" maxlength="4000" :placeholder="t('mentor.placeholder')" :disabled="analysisRunning" @keydown.enter.exact.prevent="send()" />
          <button v-if="streaming" type="button" class="btn icon" :aria-label="t('mentor.stop')" :title="t('mentor.stop')" @click="stop"><Square :size="13" fill="currentColor" /></button>
          <button v-else type="submit" class="btn primary" :disabled="!draft.trim() || analysisRunning">{{ t('mentor.send') }}</button>
        </div>
      </form>
    </template>
  </div>
</template>

<style scoped lang="scss">
.mentor {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.pad {
  padding: 0 16px;
}

.off {
  display: grid;
  justify-items: start;
  gap: 8px;
  padding: 20px 16px;

  svg {
    color: var(--accent);
  }

  code {
    padding: 6px 8px;
    border-radius: var(--radius-s);
    background: var(--panel);
    font-size: 11px;
  }
}

.bar {
  display: flex;
  gap: 6px;
  padding: 10px 12px;

  .input {
    min-height: 28px;
    padding: 2px 26px 2px 8px;
    font-size: 12px;
  }
}

.log {
  display: grid;
  flex: 1;
  align-content: start;
  gap: 12px;
  min-height: 0;
  padding: 4px 16px 12px;
  overflow-y: auto;
}

.suggested {
  display: grid;
  gap: 6px;
}

.question {
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  background: var(--surface);
  text-align: left;
  cursor: pointer;

  &:hover:not(:disabled) {
    border-color: var(--accent);
  }
}

.message {
  p {
    line-height: 1.55;
    white-space: pre-wrap;
  }

  &.user {
    justify-self: end;
    max-width: 88%;
    padding: 8px 12px;
    border-radius: 12px 12px 2px;
    background: var(--panel);
  }

  footer {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: 4px;
  }
}

.cite {
  padding: 0 4px;
  border: 0;
  border-radius: 3px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  cursor: pointer;
}

.composer {
  display: grid;
  gap: 6px;
  padding: 10px 12px 12px;
  border-top: 1px solid var(--border);

  .row {
    display: flex;
    gap: 6px;
    align-items: flex-end;
  }

  textarea {
    resize: none;
  }
}
</style>
