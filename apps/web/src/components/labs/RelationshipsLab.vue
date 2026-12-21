<script setup lang="ts">
/**
 * Composition Relationships: how two or more layers live together — when they sound (together, one, the other),
 * where they sit in register, how many attacks they share and what function each plays. Descriptions, not verdicts.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { RelationshipPair, RelationshipsData } from '@/studio/pedagogy'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab, useWidth } from '@/studio/useLab'
import { pitchName } from '@/utils/music'

const MAX_TRACKS = 6
const STRIP = 14

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)
const chosen = ref<string[]>((props.pane.params?.trackKeys as string[] | undefined) ?? [])

const candidates = computed(() => lab.song.tracks.filter((track) => track.key !== 'original' && !track.isDrum))
const params = computed(() => ({ ...lab.regionParams.value, ...(chosen.value.length >= 2 ? { trackKeys: chosen.value } : {}) }))
const relationships = useAnalysis<RelationshipsData>('relationships', params)
const data = computed(() => relationships.data.value)

function toggle(key: string): void {
  if (chosen.value.includes(key)) chosen.value = chosen.value.filter((item) => item !== key)
  else if (chosen.value.length < MAX_TRACKS) chosen.value = [...chosen.value, key]
}

function cellWidth(pair: RelationshipPair): number {
  return pair.timeline.length ? Math.max(1, (width.value - 4) / pair.timeline.length) : 0
}

function pairTitle(pair: RelationshipPair): string {
  return `${lab.label(pair.tracks[0])} ↔ ${lab.label(pair.tracks[1])}`
}

function register(pair: RelationshipPair, side: 'a' | 'b'): string {
  const value = pair.register?.[side]
  return value ? `${pitchName(value.low)}–${pitchName(value.high)}` : '—'
}

function percent(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : `${Math.round(value * 100)} %`
}

function listenExample(pair: RelationshipPair, example: RelationshipPair['examples'][number]): void {
  void lab.listen({ start: example.start, end: example.end }, [...pair.tracks])
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="relationships.loading.value" :error="relationships.error.value"
    :findings="relationships.findings.value" :limitations="data ? [...relationships.limitations.value] : []" @retry="relationships.reload"
  >
    <div ref="host" class="relationships">
      <fieldset class="pick">
        <legend class="meta">{{ t('relationships.pick', { n: MAX_TRACKS }) }}</legend>
        <label v-for="track in candidates" :key="track.key" class="option">
          <input type="checkbox" :checked="chosen.includes(track.key)" @change="toggle(track.key)">
          <span class="swatch" :style="{ background: lab.color(track.key) }" />{{ track.label }}
        </label>
      </fieldset>
      <p v-if="chosen.length === 1" class="meta">{{ t('relationships.needTwo') }}</p>

      <article v-for="pair in data?.pairs ?? []" :key="pair.tracks.join('|')" class="pair">
        <h3 class="title">{{ pairTitle(pair) }}</h3>
        <ul class="sentences">
          <li v-for="(sentence, i) in pair.sentences" :key="i">{{ sentence }}</li>
          <li v-if="!pair.sentences.length" class="meta">{{ t('relationships.neutral') }}</li>
        </ul>
        <svg v-if="width && pair.timeline.length" :width="width" :height="STRIP" role="img" :aria-label="t('relationships.stripAria')">
          <rect
            v-for="(code, i) in pair.timeline" :key="i" :x="i * cellWidth(pair)" y="0" :width="Math.max(cellWidth(pair) - 1, 1)" :height="STRIP"
            class="cell" :class="`code-${code === '·' ? 'none' : code}`"
          />
        </svg>
        <p class="legend meta">
          <span class="key code-J" /> {{ t('relationships.together') }}
          <span class="key code-A" /> {{ lab.label(pair.tracks[0]) }}
          <span class="key code-B" /> {{ lab.label(pair.tracks[1]) }}
        </p>
        <dl class="facts">
          <div><dt>{{ t('relationships.overlap') }}</dt><dd class="num">{{ percent(pair.activity?.overlap) }}</dd></div>
          <div><dt>{{ t('relationships.alternation') }}</dt><dd class="num">{{ percent(pair.activity?.alternation) }}</dd></div>
          <div><dt>{{ t('relationships.attacks') }}</dt><dd class="num">{{ percent(pair.attacks?.coincidence) }}</dd></div>
          <div><dt>{{ t('relationships.registers') }}</dt><dd>{{ register(pair, 'a') }} · {{ register(pair, 'b') }}</dd></div>
          <div><dt>{{ t('relationships.functions') }}</dt><dd>{{ (pair.functions[pair.tracks[0]] ?? []).join(', ') || '—' }} · {{ (pair.functions[pair.tracks[1]] ?? []).join(', ') || '—' }}</dd></div>
        </dl>
        <div class="actions">
          <button v-for="example in pair.examples" :key="example.code" class="btn small" @click="listenExample(pair, example)">
            {{ t(`relationships.example.${example.code}`) }}
          </button>
        </div>
      </article>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.relationships { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--space-3); }
.pick { display: flex; flex-wrap: wrap; gap: var(--space-1) var(--space-3); margin: 0; padding: 0; border: 0; }
.pick legend { width: 100%; margin-bottom: var(--space-1); }
.option { display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
.swatch { display: inline-block; width: 8px; height: 8px; border-radius: 50%; }
.pair { display: grid; gap: var(--space-1); padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); }
.title { margin: 0; font-size: 14px; font-weight: 600; }
.sentences { display: grid; gap: 2px; margin: 0; padding-left: var(--space-3); }
.cell.code-J { fill: var(--accent); }
.cell.code-A { fill: var(--family-melody); }
.cell.code-B { fill: var(--family-bass); }
.cell.code-none { fill: var(--panel-1); }
.legend { display: flex; flex-wrap: wrap; align-items: center; gap: 4px var(--space-2); margin: 0; }
.key { display: inline-block; width: 10px; height: 10px; border-radius: 2px; }
.key.code-J { background: var(--accent); }
.key.code-A { background: var(--family-melody); }
.key.code-B { background: var(--family-bass); }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: var(--space-1) var(--space-2); margin: 0; }
.facts dt { color: var(--text-3); font-size: 11px; }
.facts dd { margin: 0; }
.actions { display: flex; flex-wrap: wrap; gap: var(--space-1); }
</style>
