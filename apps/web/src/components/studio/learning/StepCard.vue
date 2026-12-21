<script setup lang="ts">
/**
 * The current step of a session: stop, question, what was adapted or skipped and why, the recognition exercise,
 * the control to reveal what the data say, listening without help, and the paths that go deeper.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import RecognitionExercise from './RecognitionExercise.vue'
import type { LearningPath, LearningStep } from '@/studio/types'

const props = defineProps<{ step: LearningStep; revealed: boolean; paths: LearningPath[] }>()
const emit = defineEmits<{
  reveal: []; relisten: []; answer: [text: string]; openPath: [pathId: string]; createExercise: [technique: ExerciseTechnique]
}>()
const { t } = useI18n()

const EXERCISE_TECHNIQUES = ['layering', 'motif', 'pulse', 'voice_leading'] as const
type ExerciseTechnique = (typeof EXERCISE_TECHNIQUES)[number]

const draft = ref('')
const technique = ref<ExerciseTechnique>('layering')

const relatedPaths = computed(() => props.paths.filter((path) => props.step.related?.includes(path.id)))
const hasHidden = computed(() => props.step.reveal && !props.revealed && (props.step.presentation.explanations?.length ?? 0) > 0)
const canRelisten = computed(() => (props.step.presentation.sequence?.length ?? 0) > 0)

function send(): void {
  emit('answer', draft.value.trim())
  draft.value = ''
}
</script>

<template>
  <article class="step" :class="{ skipped: step.skipped }">
    <span v-if="step.stop" class="meta stop">{{ t('learning.stop', { n: step.stop.number, label: step.stop.label }) }}</span>
    <span class="chip">{{ t(`studio.learning.phases.${step.phase}`) }}</span>
    <p class="prompt">{{ step.prompt }}</p>

    <p v-if="step.skipped" class="notice" role="status">{{ t('learning.skipped', { reason: step.skipped }) }}</p>
    <p v-for="(note, i) in step.adapted ?? []" :key="i" class="notice" role="status">{{ note }}</p>

    <template v-if="!step.skipped">
      <RecognitionExercise
        v-if="step.recognition" :key="`r${step.index}`" :recognition="step.recognition"
        @answered="emit('answer', $event)" @relisten="emit('relisten')"
      />
      <div class="row">
        <button v-if="hasHidden" class="btn small" @click="emit('reveal')">{{ t('learning.reveal') }}</button>
        <button v-if="canRelisten" class="btn quiet small" @click="emit('relisten')">{{ t('learning.relisten') }}</button>
      </div>
      <p v-if="step.answer" class="meta">{{ t('studio.learning.yourAnswer') }}: {{ step.answer }}</p>
      <template v-if="step.completion === 'answered'">
        <textarea v-model="draft" class="input" rows="3" :placeholder="t('studio.learning.answerHint')" />
        <button class="btn small" :disabled="!draft.trim()" @click="send">{{ t('studio.learning.saveAnswer') }}</button>
      </template>
    </template>

    <div v-if="step.phase === 'transfer' && !step.skipped" class="exercise">
      <p class="meta">{{ t('learning.exerciseHint') }}</p>
      <div class="row">
        <select v-model="technique" class="input small" :aria-label="t('exercises.technique')">
          <option v-for="name in EXERCISE_TECHNIQUES" :key="name" :value="name">{{ t(`exercises.techniques.${name}`) }}</option>
        </select>
        <button class="btn small" @click="emit('createExercise', technique)">{{ t('exercises.create') }}</button>
      </div>
    </div>

    <div v-if="relatedPaths.length" class="related">
      <span class="meta">{{ t('learning.deeper') }}</span>
      <button v-for="path in relatedPaths" :key="path.id" class="btn quiet small" @click="emit('openPath', path.id)">
        {{ path.letter }} · {{ path.title }}
      </button>
    </div>
  </article>
</template>

<style scoped lang="scss">
.step { display: grid; gap: 6px; padding: var(--space-2); border-left: 2px solid var(--accent); &.skipped { border-left-color: var(--border-strong); } }
.stop { text-transform: uppercase; letter-spacing: 0.04em; }
.chip { justify-self: start; }
.prompt { margin: 0; }
.exercise { display: grid; gap: 4px; p { margin: 0; } }
.row, .related { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
</style>
