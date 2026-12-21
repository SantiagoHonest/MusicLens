<script setup lang="ts">
/**
 * One Composition Insight: what the data show, why it may matter, where to hear it and what to try.
 * Facts and hypotheses stay apart, each fact with its provenance; feedback never deletes anything.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Insight } from '@/studio/pedagogy'
import { formatRange } from '@/utils/time'

const props = defineProps<{ insight: Insight; trackLabel: (key: string) => string }>()
const emit = defineEmits<{
  listen: [insight: Insight]
  open: [insight: Insight]
  feedback: [insight: Insight, status: 'confirmed' | 'rejected' | 'unsure']
  save: [insight: Insight]
}>()
const { t } = useI18n()

const expanded = ref(false)

const range = computed(() => formatRange({ start: props.insight.start, end: props.insight.end }))
const tracks = computed(() => props.insight.elements.tracks.map(props.trackLabel).join(' · '))
const status = computed(() => props.insight.feedback?.status ?? null)
const canListen = computed(() => props.insight.listen.length > 0)
</script>

<template>
  <article
    class="card" :class="[insight.status, status]" :aria-label="insight.title" data-help="chart.insights"
    :data-ctx-insight="insight.id" :data-ctx-label="insight.title"
  >
    <header class="top">
      <span class="chip concept">{{ insight.concept }}</span>
      <span v-if="insight.status === 'question'" class="chip question" :title="t('insights.questionHint')">{{ t('insights.openQuestion') }}</span>
      <span v-if="status" class="chip state">{{ t(`insights.feedback.${status}`) }}</span>
      <span class="num meta when">{{ range }}</span>
    </header>
    <h3 class="title">{{ insight.title }}</h3>
    <p class="summary">{{ insight.summary }}</p>
    <p v-if="tracks" class="meta">{{ tracks }}</p>

    <div class="actions">
      <button class="btn small primary" :disabled="!canListen" @click="emit('listen', insight)">{{ t('insights.listen') }}</button>
      <button class="btn small" @click="emit('open', insight)">{{ t('insights.open') }}</button>
      <button class="btn small quiet" :aria-expanded="expanded" @click="expanded = !expanded">
        {{ expanded ? t('insights.less') : t('insights.why') }}
      </button>
    </div>

    <div v-if="expanded" class="detail">
      <p>{{ insight.explanation }}</p>
      <h4 class="meta label">{{ t('insights.facts') }}</h4>
      <ul class="facts">
        <li v-for="(fact, i) in insight.facts" :key="i">
          <span class="chip provenance" :title="t(`insights.provenanceHint.${fact.provenance}`)">{{ t(`insights.provenance.${fact.provenance}`) }}</span>
          {{ fact.text }}
        </li>
      </ul>
      <h4 class="meta label">{{ t('insights.hypotheses') }}</h4>
      <ul class="hypotheses">
        <li v-for="(text, i) in insight.hypotheses" :key="i">{{ text }}</li>
      </ul>
      <p class="ask"><strong>{{ t('insights.ask') }}</strong> {{ insight.question }}</p>
      <p class="meta"><strong>{{ t('insights.transfer') }}</strong> {{ insight.transfer }}</p>
      <p class="meta limitation">⚠ {{ insight.uncertainty }}</p>
      <p v-for="(limit, i) in insight.limits" :key="`l${i}`" class="meta limitation">⚠ {{ limit }}</p>
      <div class="feedback" role="group" :aria-label="t('insights.feedbackLabel')">
        <button class="btn small quiet" :aria-pressed="status === 'confirmed'" @click="emit('feedback', insight, 'confirmed')">{{ t('insights.confirm') }}</button>
        <button class="btn small quiet" :aria-pressed="status === 'unsure'" @click="emit('feedback', insight, 'unsure')">{{ t('insights.unsure') }}</button>
        <button class="btn small quiet" :aria-pressed="status === 'rejected'" @click="emit('feedback', insight, 'rejected')">{{ t('insights.reject') }}</button>
        <button class="btn small" @click="emit('save', insight)">{{ t('insights.save') }}</button>
      </div>
    </div>
  </article>
</template>

<style scoped lang="scss">
.card {
  display: grid;
  gap: var(--space-1);
  padding: var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--panel-2);

  &.question { border-style: dashed; }
  &.rejected { opacity: 0.55; }
}

.top { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-1); }
.when { margin-left: auto; }
.concept { border-color: var(--accent); color: var(--accent); }
.title { margin: 0; font-size: 14px; font-weight: 600; }
.summary { margin: 0; color: var(--text-2); }
.actions, .feedback { display: flex; flex-wrap: wrap; gap: var(--space-1); }
.detail { display: grid; gap: var(--space-1); padding-top: var(--space-2); border-top: 1px solid var(--border); }
.label { margin: var(--space-1) 0 0; text-transform: uppercase; letter-spacing: 0.04em; }
.facts, .hypotheses { display: grid; gap: 4px; margin: 0; padding-left: var(--space-3); }
.hypotheses li { font-style: italic; }
.provenance { margin-right: 4px; }
.ask { margin: var(--space-1) 0 0; }
.limitation { margin: 0; }
</style>
