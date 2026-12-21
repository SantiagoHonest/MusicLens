<script setup lang="ts">
/**
 * Guided learning without AI: the complete tour, the 10-minute session and the thematic paths share one engine.
 * A session can be resumed, steps can be skipped or revisited, and every stop opens real views, regions and
 * listening inside the workspace.
 */
import { Notify } from 'quasar'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'
import PathPicker from './learning/PathPicker.vue'
import StepCard from './learning/StepCard.vue'
import { useLearningStore } from '@/stores/learning'
import { useSongStore } from '@/stores/song'

const learning = useLearningStore()
const song = useSongStore()
const router = useRouter()
const { t } = useI18n()
const summary = ref('')

const step = computed(() => learning.step)
const isNative = computed(() => song.project?.sourceType === 'synthmate')
const steps = computed(() => learning.session?.steps ?? [])

async function start(pathId: string): Promise<void> {
  if (song.id) await learning.startPath(song.id, pathId)
}

/** An original exercise with this technique (it never reuses the song's notes), over the step's region. */
async function createExercise(technique: string): Promise<void> {
  const region = step.value?.presentation.region ?? null
  try {
    await api.post('/exercises', { projectId: song.id, technique, start: region?.start ?? null, end: region?.end ?? null })
    Notify.create({ message: t('exercises.created'), actions: [{ label: t('app.exercises'), color: 'white', handler: () => void router.push('/exercises') }] })
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function stepLabel(index: number): string {
  const item = steps.value[index]
  return item?.stop ? `${item.stop.number}. ${item.stop.label}` : `${index + 1}. ${item?.title ?? ''}`
}

onMounted(async () => {
  await learning.loadPaths()
  if (song.id) await learning.loadSessions(song.id)
})
</script>

<template>
  <section class="learning">
    <PathPicker v-if="!learning.session" :paths="learning.paths" :sessions="learning.sessions" :native="isNative" @start="start" @resume="learning.resume" />
    <template v-else>
      <header>
        <span class="label">{{ learning.session.title }} · {{ learning.progress.done }}/{{ learning.progress.total }}</span>
        <progress :value="learning.progress.done" :max="learning.progress.total" />
        <nav class="dots" :aria-label="t('learning.steps')">
          <button
            v-for="(item, index) in steps" :key="index" class="dot" :class="{ done: item.done, skipped: item.skipped }"
            :aria-current="index === learning.session.current ? 'step' : undefined" :title="stepLabel(index)" :aria-label="stepLabel(index)"
            @click="learning.goTo(index)"
          />
        </nav>
      </header>
      <StepCard
        v-if="step" :key="`${learning.session.id}-${step.index}`" :step="step" :revealed="learning.isRevealed(step.index)" :paths="learning.paths"
        @reveal="learning.reveal()" @relisten="learning.relisten()" @answer="learning.answer($event)" @open-path="start" @create-exercise="createExercise"
      />
      <div class="row">
        <button class="btn quiet small" :disabled="learning.session.current === 0" @click="learning.previous()">{{ t('studio.learning.previous') }}</button>
        <button v-if="learning.session.current < steps.length - 1" class="btn primary small" @click="learning.next()">
          {{ step?.skipped ? t('learning.skip') : t('studio.learning.next') }}
        </button>
      </div>
      <details v-if="learning.session.status === 'active'">
        <summary class="meta">{{ t('studio.learning.finish') }}</summary>
        <textarea v-model="summary" class="input" rows="3" :placeholder="t('studio.learning.summaryHint')" />
        <button class="btn small" @click="learning.finish(summary)">{{ t('studio.learning.finish') }}</button>
      </details>
      <p v-else class="meta">{{ t('studio.learning.finished') }} {{ learning.session.summary }}</p>
      <button class="btn quiet small" @click="learning.close()">{{ t('learning.change') }}</button>
      <p v-if="learning.error" class="notice error">{{ learning.error }}</p>
    </template>
  </section>
</template>

<style scoped lang="scss">
.learning { display: grid; gap: var(--space-2); padding: var(--space-3); }
header { display: grid; gap: 4px; progress { width: 100%; accent-color: var(--accent); } }
.dots { display: flex; flex-wrap: wrap; gap: 4px; }
.dot {
  width: 12px; height: 12px; padding: 0; border: 1px solid var(--border-strong); border-radius: 50%; background: none; cursor: pointer;
  &.done { background: var(--accent); border-color: var(--accent); }
  &.skipped { border-style: dashed; }
  &[aria-current='step'] { outline: 2px solid var(--accent); outline-offset: 1px; }
}
.row { display: flex; gap: 4px; }
</style>
