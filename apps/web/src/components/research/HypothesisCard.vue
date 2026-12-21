<script setup lang="ts">
import { Headphones, Trash2 } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Hypothesis } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useResearchStore } from '@/stores/research'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange } from '@/utils/time'

const props = defineProps<{ hypothesis: Hypothesis }>()
const research = useResearchStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const note = ref('')

const region = computed(() => (props.hypothesis.start !== null && props.hypothesis.end !== null
  ? { start: props.hypothesis.start, end: props.hypothesis.end } : null))
const hasAssistedEvidence = computed(() => props.hypothesis.supporting.some((entry) => entry.assisted))
const openPending = computed(() => props.hypothesis.pending.filter((item) => !item.done))
const canReview = computed(() => props.hypothesis.observations.length > 0 && props.hypothesis.status !== 'user-reviewed')

/** The user asked to listen, so this one may start the sound; the mentor never can. */
async function listen(): Promise<void> {
  if (!region.value) return
  workspace.select(region.value)
  await player.setLoop(region.value)
  await player.play(region.value.start)
}

async function addNote(): Promise<void> {
  if (!note.value.trim()) return
  await research.observe(props.hypothesis.id, note.value.trim())
  note.value = ''
}

async function review(): Promise<void> {
  try {
    await research.review(props.hypothesis.id, '')
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}
</script>

<template>
  <article class="card" :data-status="hypothesis.status" data-testid="hypothesis">
    <header>
      <span class="status chip" :data-status="hypothesis.status">{{ hypothesis.statusLabel }}</span>
      <button class="btn quiet small icon" :aria-label="t('research.removeHypothesis')" @click="research.removeHypothesis(hypothesis.id)"><Trash2 :size="13" /></button>
    </header>
    <p class="claim music">{{ hypothesis.claim }}</p>
    <p class="meta">{{ hypothesis.question }}</p>

    <button v-if="region" class="btn small" @click="listen"><Headphones :size="14" />{{ t('research.listen') }} · <span class="num">{{ formatRange(region) }}</span></button>

    <p class="meta evidence">
      {{ t('research.inFavour') }} {{ hypothesis.supporting.length }} · {{ t('research.against') }} {{ hypothesis.contradicting.length }}
      <template v-if="hasAssistedEvidence"> · {{ t('research.assistedEvidence') }}</template>
    </p>
    <ul v-if="hypothesis.alternatives.length" class="list"><li v-for="alt in hypothesis.alternatives" :key="alt"><span class="meta">{{ t('research.alternatives') }}:</span> {{ alt }}</li></ul>
    <ul v-if="hypothesis.limitations.length" class="list"><li v-for="item in hypothesis.limitations" :key="item"><span class="meta">{{ t('research.limitations') }}:</span> {{ item }}</li></ul>
    <ul v-if="openPending.length" class="list"><li v-for="item in openPending" :key="String(item.id)"><span class="meta">{{ t('research.pending') }}:</span> {{ item.text }}</li></ul>

    <ul v-if="hypothesis.observations.length" class="list notes">
      <li v-for="item in hypothesis.observations" :key="String(item.id)">{{ item.text }}</li>
    </ul>
    <form class="observe" @submit.prevent="addNote">
      <input v-model="note" class="input" maxlength="1000" :placeholder="t('research.observationPlaceholder')" :aria-label="t('research.observations')" />
      <button class="btn small" type="submit" :disabled="!note.trim()">{{ t('research.addObservation') }}</button>
    </form>
    <button v-if="canReview" class="btn quiet small" @click="review">{{ t('research.review') }}</button>
  </article>
</template>

<style scoped lang="scss">
.card { display: grid; gap: 6px; padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); }
header { display: flex; justify-content: space-between; align-items: center; }
.claim { margin: 0; font-size: var(--text-panel); }
.status[data-status='supported'] { border-color: var(--ok); }
.status[data-status='contradicted'] { border-color: var(--warn); }
.list { margin: 0; padding-left: 16px; font-size: var(--text-small); }
.notes { color: var(--text); }
.observe { display: flex; gap: 6px; }
.observe .input { flex: 1; }
</style>
