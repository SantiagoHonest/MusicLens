<script setup lang="ts">
/** Guided learning: pick a path (A–J), follow its steps, answer, and close with a summary. No AI needed. */
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLearningStore } from '@/stores/learning'
import { useSongStore } from '@/stores/song'

const learning = useLearningStore()
const song = useSongStore()
const { t } = useI18n()
const answer = ref('')
const summary = ref('')

const step = computed(() => learning.step)
const unfinished = computed(() => learning.sessions.filter((item) => item.status === 'active'))

async function start(pathId: string): Promise<void> {
  if (song.id) await learning.startPath(song.id, pathId)
}

async function send(): Promise<void> {
  await learning.answer(answer.value)
  answer.value = ''
}

onMounted(async () => {
  await learning.loadPaths()
  if (song.id) await learning.loadSessions(song.id)
})
</script>

<template>
  <section class="learning">
    <template v-if="!learning.session">
      <div v-if="unfinished.length" class="resume">
        <span class="label">{{ t('studio.learning.resume') }}</span>
        <button v-for="item in unfinished" :key="item.id" class="btn quiet small" @click="learning.resume(item)">{{ item.title }} · {{ item.current + 1 }}/{{ item.steps.length }}</button>
      </div>
      <span class="label">{{ t('studio.learning.paths') }}</span>
      <button v-for="path in learning.paths" :key="path.id" class="path" @click="start(path.id)">
        <span class="letter">{{ path.letter }}</span>
        <span><strong>{{ path.title }}</strong><span class="meta">{{ path.objective }}</span></span>
      </button>
    </template>
    <template v-else>
      <header>
        <span class="label">{{ learning.session.title }} · {{ learning.progress.done }}/{{ learning.progress.total }}</span>
        <progress :value="learning.progress.done" :max="learning.progress.total" />
      </header>
      <article v-if="step" class="step">
        <span class="chip">{{ t(`studio.learning.phases.${step.phase}`) }}</span>
        <strong>{{ step.title }}</strong>
        <p>{{ step.prompt }}</p>
        <p v-if="step.answer" class="meta">{{ t('studio.learning.yourAnswer') }}: {{ step.answer }}</p>
        <template v-if="step.completion === 'answered'">
          <textarea v-model="answer" class="input" rows="3" :placeholder="t('studio.learning.answerHint')" />
          <button class="btn small" :disabled="!answer.trim()" @click="send">{{ t('studio.learning.saveAnswer') }}</button>
        </template>
      </article>
      <div class="row">
        <button class="btn quiet small" :disabled="learning.session.current === 0" @click="learning.previous()">{{ t('studio.learning.previous') }}</button>
        <button v-if="learning.session.current < learning.session.steps.length - 1" class="btn primary small" @click="learning.next()">{{ t('studio.learning.next') }}</button>
      </div>
      <details v-if="learning.session.status === 'active'">
        <summary class="meta">{{ t('studio.learning.finish') }}</summary>
        <textarea v-model="summary" class="input" rows="3" :placeholder="t('studio.learning.summaryHint')" />
        <button class="btn small" @click="learning.finish(summary)">{{ t('studio.learning.finish') }}</button>
      </details>
      <p v-else class="meta">{{ t('studio.learning.finished') }} {{ learning.session.summary }}</p>
      <button class="btn quiet small" @click="learning.close()">{{ t('studio.learning.back') }}</button>
      <p v-if="learning.error" class="notice error">{{ learning.error }}</p>
    </template>
  </section>
</template>

<style scoped lang="scss">
.learning { display: grid; gap: var(--space-2); padding: var(--space-3); }
.resume { display: grid; gap: 4px; justify-items: start; }
.path { display: flex; gap: var(--space-2); align-items: flex-start; padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); text-align: left; cursor: pointer; > span:last-child { display: grid; gap: 2px; } &:hover { border-color: var(--border-strong); } }
.letter { display: grid; place-items: center; width: 22px; height: 22px; flex: none; border-radius: var(--radius-s); background: var(--accent-soft); color: var(--accent); font-weight: 700; }
header { display: grid; gap: 4px; progress { width: 100%; accent-color: var(--accent); } }
.step { display: grid; gap: 6px; padding: var(--space-2); border-left: 2px solid var(--accent); }
.row { display: flex; gap: 4px; }
</style>
