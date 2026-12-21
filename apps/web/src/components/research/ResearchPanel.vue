<script setup lang="ts">
/**
 * Research tab: what is being studied, why, what the mentor prepared, which hypotheses stand and what was consulted.
 * It is a view over the session, not a second application: listening and exploring stay in the workspace.
 */
import { Plus } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useResearchStore } from '@/stores/research'
import { useSongStore } from '@/stores/song'
import HypothesisCard from './HypothesisCard.vue'

const REFRESH_MS = 5000
const research = useResearchStore()
const song = useSongStore()
const { t } = useI18n()
const creating = ref(false)
const title = ref('')
const goal = ref('')
const note = ref('')
let timer: ReturnType<typeof setInterval> | null = null

const session = computed(() => research.current)
const sourceOf = (source: string) => t('research.contextSource', { source })

onMounted(() => {
  void research.load(song.id)
  // The mentor writes through MCP, so the panel looks again from time to time.
  timer = setInterval(() => void research.load(song.id), REFRESH_MS)
})
onBeforeUnmount(() => timer && clearInterval(timer))
watch(() => song.id, (id) => id && research.load(id))

async function create(): Promise<void> {
  if (!title.value.trim()) return
  await research.create(title.value.trim(), goal.value.trim())
  title.value = goal.value = ''
  creating.value = false
}

async function addNote(): Promise<void> {
  if (!note.value.trim()) return
  await research.observe(null, note.value.trim())
  note.value = ''
}
</script>

<template>
  <div class="research" data-testid="research-panel">
    <p v-if="!research.hasSessions && !creating" class="muted empty">{{ t('research.empty') }}</p>
    <header v-if="research.hasSessions" class="top">
      <select class="input" :value="research.currentId" :aria-label="t('research.session')" @change="research.select(($event.target as HTMLSelectElement).value)">
        <option v-for="item in research.sessions" :key="item.id" :value="item.id">{{ item.title }}</option>
      </select>
      <button class="btn small icon" :aria-label="t('research.start')" :title="t('research.start')" @click="creating = !creating"><Plus :size="14" /></button>
    </header>
    <button v-else-if="!creating" class="btn" @click="creating = true">{{ t('research.start') }}</button>

    <form v-if="creating" class="create" @submit.prevent="create">
      <input v-model="title" class="input" maxlength="200" :placeholder="t('research.titlePlaceholder')" :aria-label="t('research.titlePlaceholder')" data-testid="research-title" />
      <textarea v-model="goal" class="input" rows="2" maxlength="2000" :placeholder="t('research.goalPlaceholder')" :aria-label="t('research.goalPlaceholder')" />
      <button class="btn primary small" type="submit" :disabled="!title.trim()">{{ t('research.create') }}</button>
    </form>

    <template v-if="session">
      <section>
        <h3>{{ session.title }} <span class="chip">{{ t(`research.status.${session.status}`) }}</span></h3>
        <p v-if="session.learningGoal" class="meta"><strong>{{ t('research.goal') }}:</strong> {{ session.learningGoal }}</p>
        <p v-if="song.project?.analysisStatus && ['queued', 'running'].includes(song.project.analysisStatus)" class="meta">{{ t('research.analysing') }}</p>
      </section>

      <section v-if="session.questions.length">
        <h4>{{ t('research.questions') }}</h4>
        <ul class="list"><li v-for="question in session.questions" :key="String(question.id)">{{ question.text }}</li></ul>
      </section>

      <section v-if="session.context.length" class="context">
        <h4>{{ t('research.context') }}</h4>
        <p class="meta">{{ t('research.contextNote') }}</p>
        <ul class="list">
          <li v-for="item in session.context" :key="String(item.id)">
            {{ item.text }}
            <span v-if="item.source" class="meta"> · {{ sourceOf(String(item.source)) }}</span>
            <span v-if="item.limitations" class="meta"> · {{ t('research.contextLimits', { limits: item.limitations }) }}</span>
          </li>
        </ul>
      </section>

      <section>
        <h4>{{ t('research.hypotheses') }}</h4>
        <p v-if="!research.hypotheses.length" class="meta">{{ t('research.noHypotheses') }}</p>
        <div class="cards"><HypothesisCard v-for="item in research.hypotheses" :key="item.id" :hypothesis="item" /></div>
      </section>

      <section>
        <h4>{{ t('research.investigations') }}</h4>
        <p v-if="!research.investigations.length" class="meta">{{ t('research.noInvestigations') }}</p>
        <ul class="log">
          <li v-for="item in research.investigations" :key="item.id" :data-origin="item.origin">
            <span class="chip" :title="item.originLabel">{{ t(`research.origins.${item.origin}`) }}</span>
            <span>{{ item.purpose || item.analyzer }}</span>
            <span class="meta">{{ t(`research.jobState.${item.status}`) }}</span>
          </li>
        </ul>
      </section>

      <section v-if="session.conclusions.length">
        <h4>{{ t('research.conclusions') }}</h4>
        <ul class="list"><li v-for="item in session.conclusions" :key="String(item.id)">{{ item.text }}</li></ul>
      </section>

      <section v-if="session.checkpoints.length" data-testid="checkpoints">
        <h4>{{ t('research.checkpoints') }}</h4>
        <ul class="list">
          <li v-for="item in session.checkpoints" :key="String(item.id)">
            {{ item.summary }}
            <span v-if="item.nextStep" class="meta">{{ t('research.nextStep', { step: item.nextStep }) }}</span>
            <button class="btn quiet small" :aria-label="t('research.removeCheckpoint')" @click="research.removeCheckpoint(String(item.id))">{{ t('research.removeCheckpoint') }}</button>
          </li>
        </ul>
      </section>

      <section>
        <h4>{{ t('research.observations') }}</h4>
        <ul v-if="session.observations.length" class="list"><li v-for="item in session.observations" :key="String(item.id)">{{ item.text }}</li></ul>
        <form class="observe" @submit.prevent="addNote">
          <input v-model="note" class="input" maxlength="1000" :placeholder="t('research.observationPlaceholder')" :aria-label="t('research.observations')" />
          <button class="btn small" type="submit" :disabled="!note.trim()">{{ t('research.addObservation') }}</button>
        </form>
      </section>

      <footer>
        <button v-if="session.status !== 'finished'" class="btn quiet small" @click="research.finish()">{{ t('research.finish') }}</button>
        <button class="btn quiet small" @click="research.remove(session.id)">{{ t('research.remove') }}</button>
      </footer>
    </template>
  </div>
</template>

<style scoped lang="scss">
.research { display: grid; gap: var(--space-3); padding: var(--space-3); align-content: start; }
.top { display: flex; gap: 6px; }
.top .input { flex: 1; }
.create { display: grid; gap: 6px; }
h3 { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0; font-size: var(--text-panel); }
.chip { white-space: nowrap; }
h4 { margin: 0 0 4px; font-size: var(--text-small); color: var(--text-2); text-transform: uppercase; letter-spacing: 0.04em; }
.list { margin: 0; padding-left: 16px; font-size: var(--text-small); }
.context { padding: var(--space-2); border-left: 2px solid var(--border); }
.cards { display: grid; gap: var(--space-2); }
.log { display: grid; gap: 4px; margin: 0; padding: 0; list-style: none; font-size: var(--text-small); }
.log li { display: flex; gap: 6px; align-items: baseline; flex-wrap: wrap; }
.observe { display: flex; gap: 6px; margin-top: 4px; }
.observe .input { flex: 1; }
footer { display: flex; gap: 6px; justify-content: flex-end; }
</style>
