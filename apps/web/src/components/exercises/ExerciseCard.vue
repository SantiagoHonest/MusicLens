<script setup lang="ts">
import { Check, Download, Play, Square, Trash2 } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, download } from '@/api/client'
import type { Exercise, Role } from '@/api/types'
import { scheduleNote, type SynthNote } from '@/audio/synth'
import { prettyChord, roleColor } from '@/utils/music'

const props = defineProps<{ exercise: Exercise; songTitle: string | null }>()
const emit = defineEmits<{ toggle: []; remove: [] }>()
const { t } = useI18n()
const playing = ref(false)
let context: AudioContext | null = null
let stopTimer: ReturnType<typeof setTimeout> | undefined

interface Spec {
  tempo: number
  key: string
  progression: string[]
  structure: { label: string; bars: number }[]
  layers: { role: Role }[]
  instructions: string[]
  originality: string
}

const spec = computed(() => props.exercise.spec as unknown as Spec)

async function play(): Promise<void> {
  if (playing.value) {
    stop()
    return
  }
  const layers = await api.get<{ label: string; role: Role; notes: SynthNote[] }[]>(`/exercises/${props.exercise.id}/notes`)
  context = new AudioContext()
  const output = new GainNode(context, { gain: 0.8 })
  output.connect(context.destination)
  const start = context.currentTime + 0.1
  let end = 0
  for (const layer of layers) {
    for (const note of layer.notes) {
      scheduleNote(context, output, note, layer.role, start + note.start, note.end - note.start)
      end = Math.max(end, note.end)
    }
  }
  playing.value = true
  stopTimer = setTimeout(stop, (end + 0.6) * 1000)
}

function stop(): void {
  clearTimeout(stopTimer)
  void context?.close()
  context = null
  playing.value = false
}

async function saveMidi(): Promise<void> {
  try {
    const response = await fetch(`/api/v1/exercises/${props.exercise.id}/midi`)
    await download(response, `${props.exercise.title}.mid`)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function saveJson(): void {
  const blob = new Blob([JSON.stringify(props.exercise.spec, null, 2)], { type: 'application/json' })
  void download(new Response(blob), `${props.exercise.title}.json`)
}

onBeforeUnmount(stop)
</script>

<template>
  <article class="card" :class="{ done: exercise.done }">
    <header>
      <div>
        <h3 class="music">{{ exercise.title }}</h3>
        <p class="meta">{{ songTitle ? t('exercises.from', { title: songTitle }) : '' }} · {{ new Date(exercise.createdAt).toLocaleDateString('es') }}</p>
      </div>
      <button class="btn small" :aria-pressed="exercise.done" @click="emit('toggle')"><Check :size="14" />{{ exercise.done ? t('exercises.done') : t('exercises.pending') }}</button>
    </header>
    <p>{{ exercise.objective }}</p>
    <dl class="facts">
      <div><dt>{{ t('exercises.key') }}</dt><dd class="music">{{ prettyChord(spec.key) }}</dd></div>
      <div><dt>{{ t('exercises.tempo') }}</dt><dd class="num">{{ spec.tempo }} ppm</dd></div>
      <div><dt>{{ t('exercises.progression') }}</dt><dd class="music">{{ spec.progression.map(prettyChord).join(' – ') }}</dd></div>
      <div><dt>{{ t('exercises.structure') }}</dt><dd>{{ spec.structure.map((part) => `${part.label} (${part.bars})`).join(' · ') }}</dd></div>
    </dl>
    <div class="layers">
      <span class="label">{{ t('exercises.layers') }}</span>
      <span v-for="(layer, index) in spec.layers" :key="index" class="chip"><span class="dot" :style="{ background: roleColor(layer.role) }" />{{ t(`roles.${layer.role}`) }}</span>
    </div>
    <ol class="steps">
      <li v-for="step in spec.instructions" :key="step">{{ step }}</li>
    </ol>
    <p class="meta">{{ t('exercises.originality') }}</p>
    <footer>
      <button class="btn small" @click="play"><Square v-if="playing" :size="12" /><Play v-else :size="12" />{{ playing ? t('exercises.stop') : t('exercises.listen') }}</button>
      <button class="btn small" @click="saveMidi"><Download :size="13" />{{ t('exercises.midi') }}</button>
      <button class="btn small quiet" @click="saveJson">{{ t('exercises.json') }}</button>
      <button class="btn small quiet icon" :aria-label="t('common.delete')" @click="emit('remove')"><Trash2 :size="13" /></button>
    </footer>
  </article>
</template>

<style scoped lang="scss">
.card {
  display: grid;
  gap: 10px;
  padding: 18px 20px;
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--surface);

  &.done {
    background: var(--bg);
  }

  header {
    display: flex;
    justify-content: space-between;
    gap: 12px;
  }

  h3 {
    font-size: 18px;
    font-weight: 600;
  }
}

.facts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 24px;
  margin: 0;

  dt {
    color: var(--text-2);
    font-size: 11px;
  }

  dd {
    margin: 0;
  }
}

.layers {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.steps {
  margin: 0;
  padding-left: 20px;

  li {
    margin: 2px 0;
  }
}

footer {
  display: flex;
  gap: 6px;
}
</style>
