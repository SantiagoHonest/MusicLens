<script setup lang="ts">
import { AppWindow, Circle, ExternalLink, Mic, Square } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import type { Profile, SessionSummary } from '@/api/types'
import { PcmRecorder, SILENCE_PEAK } from '@/audio/pcmRecorder'
import { toEmbedSource, toHttpsUrl } from '@/utils/embed'
import ResearchSessionPicker from '@/components/research/ResearchSessionPicker.vue'
import { useLibraryStore } from '@/stores/library'
import { useResearchStore } from '@/stores/research'
import { formatTime } from '@/utils/time'
import EmbeddedSource from './EmbeddedSource.vue'
import ProfilePicker from './ProfilePicker.vue'

type Phase = 'idle' | 'ready' | 'recording' | 'review' | 'saving' | 'denied' | 'unavailable' | 'noAudio'
type Source = 'microphone' | 'tab'

const open = defineModel<boolean>({ required: true })
const props = defineProps<{ initialSessionId?: string }>()
const library = useLibraryStore()
const research = useResearchStore()
const router = useRouter()
const { t } = useI18n()

const phase = ref<Phase>('idle')
const source = ref<Source>('microphone')
const silentTake = ref(false)
const sourceUrl = ref('')
const level = ref(0)
const elapsed = ref(0)
const take = ref<Blob | null>(null)
const takeUrl = ref('')
const title = ref('')
const sessionId = ref('')
const profile = ref<Profile>('light')
let stream: MediaStream | null = null
let recorder: MediaRecorder | null = null
let pcmRecorder: PcmRecorder | null = null
let context: AudioContext | null = null
let frame = 0
let startedAt = 0
let chunks: Blob[] = []

const canCaptureTab = computed(() => typeof navigator.mediaDevices?.getDisplayMedia === 'function')
const embed = computed(() => toEmbedSource(sourceUrl.value))
const openableUrl = computed(() => toHttpsUrl(sourceUrl.value)?.href ?? null)
const showsPlayer = computed(() => embed.value !== null && ['idle', 'ready', 'recording'].includes(phase.value))
const deniedMessage = computed(() => t(source.value === 'tab' ? 'record.tabDenied' : 'record.denied'))
const mimeType = computed(() => ['audio/webm;codecs=opus', 'audio/mp4'].find((type) => MediaRecorder.isTypeSupported(type)) ?? '')

watch(open, async (value) => {
  if (value) {
    phase.value = 'idle'
    title.value = defaultTitle('record.defaultTitle')
    sessionId.value = ''
    await research.loadWaiting()
    if (props.initialSessionId) {
      sessionId.value = props.initialSessionId
      prefill(research.waiting.find((session) => session.id === props.initialSessionId) ?? null)
    }
  } else release()
})

/** What the mentor expected fills the title, visibly and editable: the user confirms it by keeping the take. */
function prefill(session: SessionSummary | null): void {
  const expected = session?.expected.work_title
  if (typeof expected === 'string') title.value = expected
}

function defaultTitle(key: 'record.defaultTitle' | 'record.defaultTabTitle'): string {
  return t(key, { date: new Date().toLocaleString('es', { dateStyle: 'medium', timeStyle: 'short' }) })
}

/** Ask for the microphone only when the user presses the button. */
async function requestMicrophone(): Promise<void> {
  source.value = 'microphone'
  try {
    // Music needs the raw signal: speech processing would pump the dynamics.
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } })
  } catch (error) {
    phase.value = (error as DOMException).name === 'NotAllowedError' ? 'denied' : 'unavailable'
    return
  }
  startMeter(stream)
  phase.value = 'ready'
}

/**
 * Capture the audio of one browser tab. The browser asks which tab to share; the user must tick
 * "Share tab audio". Only digital audio is captured, so room noise never enters the take.
 */
async function requestTab(): Promise<void> {
  source.value = 'tab'
  try {
    // Chrome requires a video request; only the audio track is kept.
    // With an embedded player the tab to capture is MusicLens itself, so the picker preselects it.
    const capturesThisTab = embed.value !== null
    stream = await navigator.mediaDevices.getDisplayMedia({
      video: true,
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      preferCurrentTab: capturesThisTab,
      selfBrowserSurface: capturesThisTab ? 'include' : 'exclude',
    } as DisplayMediaStreamOptions)
  } catch (error) {
    phase.value = (error as DOMException).name === 'NotAllowedError' ? 'denied' : 'unavailable'
    return
  }
  stream.getVideoTracks().forEach((track) => track.stop())
  const [audioTrack] = stream.getAudioTracks()
  if (!audioTrack) {
    release()
    phase.value = 'noAudio'
    return
  }
  audioTrack.onended = onTabSharingEnded
  title.value = defaultTitle('record.defaultTabTitle')
  const graph = startMeter(stream)
  try {
    pcmRecorder = await PcmRecorder.create(graph.context, graph.source)
  } catch {
    release()
    phase.value = 'unavailable'
    return
  }
  phase.value = 'ready'
}

/** Opens the link in a regular Chrome window of this profile, which then shows up in the capture picker. */
function openSourceWindow(): void {
  if (openableUrl.value) window.open(openableUrl.value, '_blank', 'noopener,noreferrer')
}

/** The user pressed "Stop sharing" in the browser bar. */
function onTabSharingEnded(): void {
  if (phase.value === 'recording') stop()
  else if (phase.value === 'ready') {
    release()
    phase.value = 'idle'
  }
}

function startMeter(mediaStream: MediaStream): { context: AudioContext; source: MediaStreamAudioSourceNode } {
  context = new AudioContext()
  const analyser = new AnalyserNode(context, { fftSize: 1024 })
  const sourceNode = context.createMediaStreamSource(mediaStream)
  sourceNode.connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
  const meter = () => {
    analyser.getFloatTimeDomainData(samples)
    level.value = Math.min(1, Math.sqrt(samples.reduce((sum, value) => sum + value * value, 0) / samples.length) * 4)
    if (phase.value === 'recording') elapsed.value = (performance.now() - startedAt) / 1000
    frame = requestAnimationFrame(meter)
  }
  meter()
  return { context, source: sourceNode }
}

function start(): void {
  if (!stream) return
  startedAt = performance.now()
  elapsed.value = 0
  if (source.value === 'tab') {
    pcmRecorder?.start()
    phase.value = 'recording'
    return
  }
  chunks = []
  recorder = new MediaRecorder(stream, mimeType.value ? { mimeType: mimeType.value } : undefined)
  recorder.ondataavailable = (event) => chunks.push(event.data)
  recorder.onstop = () => {
    take.value = new Blob(chunks, { type: recorder?.mimeType })
    takeUrl.value = URL.createObjectURL(take.value)
    phase.value = 'review'
  }
  recorder.start(500)
  phase.value = 'recording'
}

function stop(): void {
  if (source.value === 'tab') finishTabTake()
  else recorder?.stop()
}

function finishTabTake(): void {
  if (!pcmRecorder) return
  silentTake.value = pcmRecorder.peak < SILENCE_PEAK
  take.value = pcmRecorder.stop()
  takeUrl.value = URL.createObjectURL(take.value)
  phase.value = 'review'
}

function discard(): void {
  URL.revokeObjectURL(takeUrl.value)
  take.value = null
  silentTake.value = false
  phase.value = 'ready'
}

async function keep(): Promise<void> {
  if (!take.value) return
  phase.value = 'saving'
  const extension = source.value === 'tab' ? 'wav' : take.value.type.includes('mp4') ? 'm4a' : 'webm'
  try {
    const file = new File([take.value], `${source.value === 'tab' ? 'pestana' : 'grabacion'}.${extension}`, { type: take.value.type })
    const project = await library.importFile(file, { title: title.value, artist: '', profile: profile.value, recorded: true, researchSessionId: sessionId.value, importSource: source.value === 'tab' ? 'tab-capture' : 'microphone' }, () => undefined)
    open.value = false
    await router.push(`/song/${project.id}`)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
    phase.value = 'review'
  }
}

/** Stop the microphone completely: nothing records once the dialog is closed. */
function release(): void {
  cancelAnimationFrame(frame)
  if (recorder?.state === 'recording') recorder.stop()
  stream?.getTracks().forEach((track) => track.stop())
  pcmRecorder?.dispose()
  void context?.close()
  stream = recorder = context = pcmRecorder = null
  silentTake.value = false
  URL.revokeObjectURL(takeUrl.value)
}

onBeforeUnmount(release)
</script>

<template>
  <q-dialog v-model="open">
    <div class="dialog" role="dialog" aria-labelledby="record-title">
      <h2 id="record-title">{{ t('record.title') }}</h2>

      <EmbeddedSource v-if="showsPlayer && embed" :embed="embed" />

      <template v-if="phase === 'idle'">
        <p class="muted">{{ t('record.permission') }}</p>
        <template v-if="canCaptureTab">
          <p class="muted">{{ t('record.tabHint') }}</p>
          <label class="field">
            <span>{{ t('record.sourceUrl') }}</span>
            <input v-model="sourceUrl" class="input" type="url" :placeholder="t('record.sourcePlaceholder')" data-testid="source-url" />
          </label>
          <p v-if="sourceUrl && !embed" class="muted">{{ t(openableUrl ? 'record.notEmbeddable' : 'record.invalidUrl') }}</p>
          <button v-if="openableUrl" class="btn quiet" @click="openSourceWindow"><ExternalLink :size="14" />{{ t('record.openWindow') }}</button>
        </template>
        <div class="actions">
          <button v-if="canCaptureTab" class="btn" @click="requestTab"><AppWindow :size="16" />{{ t('record.tab') }}</button>
          <button class="btn primary" @click="requestMicrophone"><Mic :size="16" />{{ t('record.allow') }}</button>
        </div>
      </template>

      <p v-else-if="phase === 'denied'" class="notice error" role="alert">{{ deniedMessage }}</p>
      <p v-else-if="phase === 'noAudio'" class="notice error" role="alert">{{ t('record.noAudio') }}</p>
      <p v-else-if="phase === 'unavailable'" class="notice error" role="alert">{{ t(source === 'tab' ? 'record.tabUnavailable' : 'record.unavailable') }}</p>

      <template v-else>
        <div class="recorder" :class="{ live: phase === 'recording' }">
          <span class="clock num" aria-live="polite">{{ formatTime(elapsed, 1) }}</span>
          <div class="meter" role="meter" :aria-valuenow="Math.round(level * 100)" aria-valuemin="0" aria-valuemax="100" aria-label="Nivel de entrada">
            <span :style="{ transform: `scaleX(${level})` }" />
          </div>
          <span v-if="phase === 'recording'" class="live-label"><Circle :size="10" fill="currentColor" />{{ t('record.recording') }}</span>
        </div>
        <p class="meta">{{ t(source === 'tab' ? 'record.tabProcessing' : 'record.processing') }}</p>
        <p v-if="phase === 'ready' && source === 'tab'" class="muted">{{ t('record.tabReady') }}</p>
        <p v-if="silentTake" class="notice error" role="alert">{{ t('record.silent') }}</p>

        <template v-if="phase === 'review' || phase === 'saving'">
          <p class="muted">{{ t('record.listen') }}</p>
          <audio :src="takeUrl" controls class="take" />
          <label class="field"><span>{{ t('import.songTitle') }}</span><input v-model="title" class="input" /></label>
          <ResearchSessionPicker v-model="sessionId" @pick="prefill" />
          <ProfilePicker v-model="profile" />
        </template>

        <div class="actions">
          <button v-if="phase === 'ready'" class="btn primary" @click="start"><Circle :size="12" fill="currentColor" />{{ t('record.start') }}</button>
          <button v-if="phase === 'recording'" class="btn danger" @click="stop"><Square :size="12" fill="currentColor" />{{ t('record.stop') }}</button>
          <template v-if="phase === 'review' || phase === 'saving'">
            <button class="btn quiet" :disabled="phase === 'saving'" @click="discard">{{ t('record.discard') }}</button>
            <button class="btn primary" :disabled="phase === 'saving' || silentTake" @click="keep">{{ t('record.keep') }}</button>
          </template>
        </div>
      </template>
    </div>
  </q-dialog>
</template>

<style scoped lang="scss">
.recorder {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  margin-bottom: 8px;

  &.live {
    border-color: var(--danger);
  }
}

.clock {
  font-size: 22px;
  font-weight: 600;
}

.meter {
  flex: 1;
  height: 8px;
  overflow: hidden;
  border-radius: 4px;
  background: var(--panel);

  span {
    display: block;
    height: 100%;
    background: var(--accent);
    transform-origin: left;
    transition: transform 60ms linear;
  }
}

.live-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--danger);
  font-weight: 600;
}

.take {
  width: 100%;
  margin: 8px 0 12px;
}

.field {
  margin-bottom: 12px;
}
</style>
