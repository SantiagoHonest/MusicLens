<script setup lang="ts">
/**
 * Level 4: the notes of one element in the focused span (appearance, region or first appearance). They come from
 * the element's primary representation; the label says which one, because a transcription is an estimate.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MusicalElement, Span } from './types'
import PlaybackActions from './PlaybackActions.vue'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWidth } from '@/studio/useLab'
import { pitchName } from '@/utils/music'
import { formatRange } from '@/utils/time'

const props = defineProps<{ element: MusicalElement; span: Span }>()

const song = useSongStore()
const player = usePlayerStore()
const { t } = useI18n()

const MAX_NOTES = 1500
/** Long spans are read through a window: notes stay legible and the user pages through them. */
const WINDOW = 30
const LEFT = 36
const ROW = 7

const host = ref<HTMLElement>()
const width = useWidth(host)
const windowStart = ref(props.span.start)

const view = computed(() => ({ start: windowStart.value, end: Math.min(props.span.end, windowStart.value + WINDOW) }))
const paged = computed(() => props.span.end - props.span.start > WINDOW)
const source = computed(() => props.element.representations.find((r) => r.key === props.element.notesKey) ?? null)
const notes = computed(() => (song.notes.get(props.element.notesKey ?? '') ?? [])
  .filter((n) => n.end > view.value.start && n.start < view.value.end).slice(0, MAX_NOTES))
const low = computed(() => Math.min(...notes.value.map((n) => n.pitch), 127) - 1)
const high = computed(() => Math.max(...notes.value.map((n) => n.pitch), 0) + 1)
const height = computed(() => Math.max(80, (high.value - low.value + 1) * ROW))
const plot = computed(() => Math.max(100, width.value - LEFT - 8))
const x = (time: number) => LEFT + ((time - view.value.start) / Math.max(view.value.end - view.value.start, 1e-6)) * plot.value
const y = (pitch: number) => (high.value - pitch) * ROW
const octaves = computed(() => {
  const result: number[] = []
  for (let pitch = Math.ceil(low.value / 12) * 12; pitch <= high.value; pitch += 12) result.push(pitch)
  return result
})
const rects = computed(() => notes.value.map((n, index) => ({
  id: index, x: x(Math.max(n.start, view.value.start)), y: y(n.pitch),
  w: Math.max(2, x(Math.min(n.end, view.value.end)) - x(Math.max(n.start, view.value.start))),
  label: `${pitchName(n.pitch)} ${n.start.toFixed(2)} s`,
})))

function page(direction: 1 | -1): void {
  const next = windowStart.value + direction * WINDOW
  windowStart.value = Math.max(props.span.start, Math.min(next, props.span.end - WINDOW))
}

watch(() => [props.span.start, props.span.end], () => (windowStart.value = props.span.start))
</script>

<template>
  <section ref="host" class="notes" :aria-label="t('composition.notesTitle', { name: element.name })">
    <header class="head">
      <strong>{{ t('composition.notesTitle', { name: element.name }) }}</strong>
      <span class="meta num">{{ formatRange(view) }}<template v-if="paged"> / {{ formatRange(span) }}</template></span>
      <span v-if="paged" class="pager">
        <button class="btn quiet small" :disabled="view.start <= span.start" :aria-label="t('composition.notesPrevious')" @click="page(-1)">←</button>
        <button class="btn quiet small" :disabled="view.end >= span.end" :aria-label="t('composition.notesNext')" @click="page(1)">→</button>
      </span>
      <span v-if="source" class="meta">{{ t('composition.notesSource', { source: source.label }) }}</span>
    </header>
    <p v-if="!notes.length" class="meta">{{ t('composition.noNotes') }}</p>
    <svg v-else :width="width" :height="height" role="img" :aria-label="t('composition.notesCount', { count: notes.length })">
      <g v-for="pitch in octaves" :key="pitch">
        <line :x1="LEFT" :x2="width" :y1="y(pitch) + ROW" :y2="y(pitch) + ROW" class="octave" />
        <text x="0" :y="y(pitch) + ROW" class="pitch">{{ pitchName(pitch) }}</text>
      </g>
      <rect
        v-for="r in rects" :key="r.id" :x="r.x" :y="r.y + 1" :width="r.w" :height="ROW - 2" rx="1.5"
        :fill="`var(--element-${element.colorIndex})`" class="note" @click="player.seek(notes[r.id]!.start)"
      ><title>{{ r.label }}</title></rect>
    </svg>
    <PlaybackActions :span="view" :elements="[element]" :label="`${element.name} · ${formatRange(view)}`" />
    <p v-if="notes.length === MAX_NOTES" class="meta">{{ t('composition.notesCapped', { count: MAX_NOTES }) }}</p>
  </section>
</template>

<style scoped lang="scss">
.notes { display: grid; gap: var(--space-2); min-width: 0; }
.head { display: flex; flex-wrap: wrap; align-items: baseline; gap: var(--space-2); }
.meta { margin: 0; }
.octave { stroke: var(--grid); }
.pitch { fill: var(--text-3); font-size: var(--text-micro); }
.note { cursor: pointer; fill-opacity: 0.9; &:hover { fill-opacity: 1; } }
</style>
