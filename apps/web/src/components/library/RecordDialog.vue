<script setup lang="ts">
import { Circle, Square } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import type { Profile } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { formatTime } from '@/utils/time'
import ProfilePicker from './ProfilePicker.vue'

type Phase = 'idle' | 'ready' | 'recording' | 'review' | 'saving' | 'denied' | 'unavailable'

const open = defineModel<boolean>({ required: true })
const library = useLibraryStore()
const router = useRouter()
const { t } = useI18n()

const phase = ref<Phase>('idle')
const level = ref(0)
const elapsed = ref(0)
const take = ref<Blob | null>(null)
const takeUrl = ref('')
const title = ref('')
const profile = ref<Profile>('light')
let stream: MediaStream | null = null
let recorder: MediaRecorder | null = null
let context: AudioContext | null = null
let frame = 0
let startedAt = 0
let chunks: Blob[] = []

const mimeType = computed(() => ['audio/webm;codecs=opus', 'audio/mp4'].find((type) => MediaRecorder.isTypeSupported(type)) ?? '')

watch(open, (value) => {
  if (value) {
    phase.value = 'idle'
    title.value = t('record.defaultTitle', { date: new Date().toLocaleString('es', { dateStyle: 'medium', timeStyle: 'short' }) })
  } else release()
})

/** Ask for the microphone only when the user presses the button. */
async function requestMicrophone(): Promise<void> {
  try {
    // Music needs the raw signal: speech processing would pump the dynamics.
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } })
  } catch (error) {
    phase.value = (error as DOMException).name === 'NotAllowedError' ? 'denied' : 'unavailable'
    return
  }
  context = new AudioContext()
  const analyser = new AnalyserNode(context, { fftSize: 1024 })
  context.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
  const meter = () => {
    analyser.getFloatTimeDomainData(samples)
    level.value = Math.min(1, Math.sqrt(samples.reduce((sum, value) => sum + value * value, 0) / samples.length) * 4)
    if (phase.value === 'recording') elapsed.value = (performance.now() - startedAt) / 1000
    frame = requestAnimationFrame(meter)
  }
  meter()
  phase.value = 'ready'
}

function start(): void {
  if (!stream) return
  chunks = []
  recorder = new MediaRecorder(stream, mimeType.value ? { mimeType: mimeType.value } : undefined)
  recorder.ondataavailable = (event) => chunks.push(event.data)
  recorder.onstop = () => {
    take.value = new Blob(chunks, { type: recorder?.mimeType })
    takeUrl.value = URL.createObjectURL(take.value)
    phase.value = 'review'
  }
  startedAt = performance.now()
  elapsed.value = 0
  recorder.start(500)
  phase.value = 'recording'
}

function stop(): void {
  recorder?.stop()
}

function discard(): void {
  URL.revokeObjectURL(takeUrl.value)
  take.value = null
  phase.value = 'ready'
}

async function keep(): Promise<void> {
  if (!take.value) return
  phase.value = 'saving'
  const extension = take.value.type.includes('mp4') ? 'm4a' : 'webm'
  try {
    const file = new File([take.value], `grabacion.${extension}`, { type: take.value.type })
    const project = await library.importFile(file, { title: title.value, artist: '', profile: profile.value, recorded: true }, () => undefined)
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
  void context?.close()
  stream = recorder = context = null
  URL.revokeObjectURL(takeUrl.value)
}

onBeforeUnmount(release)
</script>

<template>
  <q-dialog v-model="open">
    <div class="dialog" role="dialog" aria-labelledby="record-title">
      <h2 id="record-title">{{ t('record.title') }}</h2>

      <template v-if="phase === 'idle'">
        <p class="muted">{{ t('record.permission') }}</p>
        <div class="actions"><button class="btn primary" @click="requestMicrophone">{{ t('record.allow') }}</button></div>
      </template>

      <p v-else-if="phase === 'denied'" class="notice error" role="alert">{{ t('record.denied') }}</p>
      <p v-else-if="phase === 'unavailable'" class="notice error" role="alert">{{ t('record.unavailable') }}</p>

      <template v-else>
        <div class="recorder" :class="{ live: phase === 'recording' }">
          <span class="clock num" aria-live="polite">{{ formatTime(elapsed, 1) }}</span>
          <div class="meter" role="meter" :aria-valuenow="Math.round(level * 100)" aria-valuemin="0" aria-valuemax="100" aria-label="Nivel de entrada">
            <span :style="{ transform: `scaleX(${level})` }" />
          </div>
          <span v-if="phase === 'recording'" class="live-label"><Circle :size="10" fill="currentColor" />{{ t('record.recording') }}</span>
        </div>
        <p class="meta">{{ t('record.processing') }}</p>

        <template v-if="phase === 'review' || phase === 'saving'">
          <p class="muted">{{ t('record.listen') }}</p>
          <audio :src="takeUrl" controls class="take" />
          <label class="field"><span>{{ t('import.songTitle') }}</span><input v-model="title" class="input" /></label>
          <ProfilePicker v-model="profile" />
        </template>

        <div class="actions">
          <button v-if="phase === 'ready'" class="btn primary" @click="start"><Circle :size="12" fill="currentColor" />{{ t('record.start') }}</button>
          <button v-if="phase === 'recording'" class="btn danger" @click="stop"><Square :size="12" fill="currentColor" />{{ t('record.stop') }}</button>
          <template v-if="phase === 'review' || phase === 'saving'">
            <button class="btn quiet" :disabled="phase === 'saving'" @click="discard">{{ t('record.discard') }}</button>
            <button class="btn primary" :disabled="phase === 'saving'" @click="keep">{{ t('record.keep') }}</button>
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
