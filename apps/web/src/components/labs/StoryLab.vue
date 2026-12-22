<script setup lang="ts">
/**
 * Composition Story: the piece told as events on three scales (macro: sections; meso: entries, exits, peaks;
 * micro: silences, motif returns), plus a per-section map of what stays, appears, leaves or changes.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { StoryData, StoryEvent } from '@/studio/pedagogy'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { formatRange, formatTime } from '@/utils/time'

const SCALES = ['macro', 'meso', 'micro'] as const
const BASE_ROW = 22
const LABEL_WIDTH = 70

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)
const selected = ref<StoryEvent | null>(null)

const story = useAnalysis<StoryData>('story')
const wholeSong = computed(() => ({ start: 0, end: Math.max(story.data.value?.duration ?? lab.song.duration, 1) }))
const x = computed(() => timeScale(wholeSong.value, Math.max(width.value - LABEL_WIDTH, 10)))
const scaleFilter = computed(() => (props.pane.params?.scale as string | undefined) ?? 'all')
const visibleScales = computed(() => SCALES.filter((scale) => scaleFilter.value === 'all' || scale === scaleFilter.value))
const rows = computed(() =>
  visibleScales.value.map((scale) => ({ scale, events: (story.data.value?.events ?? []).filter((e) => e.scale === scale) })),
)
const answers = computed(() => story.data.value?.answers ?? null)
/** Lanes grow a little with the free height; the answers and the event list below keep their room. */
const ROW = computed(() => BASE_ROW * lab.fit(rows.value.length * (BASE_ROW + 6), 1.6, 380))

function eventWidth(event: StoryEvent): number {
  return event.end === null ? 0 : Math.max(2, x.value(event.end) - x.value(event.time))
}

function choose(event: StoryEvent): void {
  selected.value = event
  lab.selectRange({ start: event.time, end: event.end ?? event.time + 4 })
}

function listenTo(event: StoryEvent): void {
  const start = Math.max(0, event.time - 2)
  void lab.listen({ start, end: event.end ?? event.time + 4 }, [])
}

function list(items: string[]): string {
  return items.length ? items.join(', ') : '—'
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="story.loading.value" :error="story.error.value" :findings="story.findings.value"
    :limitations="story.limitations.value" @retry="story.reload"
  >
    <div v-if="story.data.value" ref="host" class="story">
      <dl v-if="answers" class="answers">
        <div><dt>{{ t('story.stays') }}</dt><dd>{{ list(answers.stays) }}</dd></div>
        <div><dt>{{ t('story.appears') }}</dt><dd>{{ list(answers.appears) }}</dd></div>
        <div><dt>{{ t('story.leaves') }}</dt><dd>{{ list(answers.leaves) }}</dd></div>
        <div><dt>{{ t('story.form') }}</dt><dd>{{ t('story.formValue', { returns: answers.sectionReturns, fresh: answers.newSections }) }}</dd></div>
      </dl>

      <template v-if="pane.mode !== 'sections'">
        <svg v-if="width" :width="width" :height="rows.length * (ROW + 6)" role="img" :aria-label="t('story.aria')">
          <g v-for="(row, r) in rows" :key="row.scale" :transform="`translate(0 ${r * (ROW + 6)})`">
            <text x="0" :y="ROW / 2" class="name">{{ t(`story.scales.${row.scale}`) }}</text>
            <g :transform="`translate(${LABEL_WIDTH} 0)`">
              <rect x="0" y="0" :width="x(wholeSong.end)" :height="ROW" class="lane" />
              <g v-for="event in row.events" :key="event.id" class="hit" @click="choose(event)">
                <title>{{ formatTime(event.time) }} · {{ event.title }}</title>
                <rect
                  v-if="event.end !== null && eventWidth(event) > 3" :x="x(event.time)" y="2" :width="eventWidth(event)" :height="ROW - 4" rx="3"
                  class="span" :class="[event.type, { active: selected?.id === event.id }]"
                />
                <circle v-else :cx="x(event.time)" :cy="ROW / 2" r="4" class="point" :class="[event.type, { active: selected?.id === event.id }]" />
              </g>
            </g>
          </g>
        </svg>
        <div v-if="selected" class="selected">
          <p><span class="num meta">{{ formatTime(selected.time) }}</span> <strong>{{ selected.title }}</strong></p>
          <p class="meta">{{ t(`insights.provenance.${selected.provenance}`) }} · {{ t(`story.change.${selected.change}`) }}</p>
          <div class="actions">
            <button class="btn small primary" @click="listenTo(selected)">{{ t('insights.listen') }}</button>
          </div>
        </div>
        <ol class="events">
          <li v-for="event in rows.flatMap((row) => row.events).sort((a, b) => a.time - b.time)" :key="`l${event.id}`">
            <button class="event" :aria-pressed="selected?.id === event.id" @click="choose(event)">
              <span class="num meta">{{ formatTime(event.time) }}</span>
              <span class="chip">{{ t(`story.scales.${event.scale}`) }}</span>
              <span>{{ event.title }}</span>
            </button>
          </li>
        </ol>
      </template>

      <table v-else class="data-table">
        <thead>
          <tr>
            <th>{{ t('story.section') }}</th><th>{{ t('story.layers') }}</th><th>{{ t('story.entered') }}</th>
            <th>{{ t('story.left') }}</th><th>{{ t('story.chords') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="section in story.data.value.sections" :key="section.id" class="hit" @click="lab.selectRange(section)">
            <td>
              <strong>{{ section.label }}</strong>
              <span class="num meta"> {{ formatRange(section) }}</span>
              <span v-if="section.returnsTo.length" class="chip">{{ t('story.returns') }}</span>
            </td>
            <td>{{ list(section.layerLabels) }}</td>
            <td>{{ list(section.changes.added) }}</td>
            <td>{{ list(section.changes.removed) }}</td>
            <td>{{ list(section.chords) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.story { display: grid; gap: var(--space-3); }
.answers { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--space-2); margin: 0; }
.answers dt { color: var(--text-3); font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; }
.answers dd { margin: 0; }
.name { fill: var(--text-2); font-size: calc(10.5px * var(--lab-scale, 1)); dominant-baseline: central; }
.lane { fill: var(--panel-2); }
.span { fill: var(--accent-soft); stroke: var(--accent); stroke-width: 0.5; }
.span.silence { fill: var(--ws); stroke: var(--text-3); stroke-dasharray: 2 2; }
.point { fill: var(--accent); }
.point.silence { fill: var(--text-3); }
.active { stroke: var(--text); stroke-width: 2; }
.hit { cursor: pointer; }
.selected { padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); }
.selected p { margin: 0 0 var(--space-1); }
.actions { display: flex; gap: var(--space-1); }
.events { display: grid; gap: 2px; margin: 0; padding: 0; list-style: none; }
.event {
  display: flex; align-items: center; gap: var(--space-2); width: 100%; padding: 3px 6px; border: 0;
  border-radius: var(--radius-s); background: none; text-align: left; cursor: pointer;
  &:hover, &[aria-pressed='true'] { background: var(--raised); }
}
</style>
