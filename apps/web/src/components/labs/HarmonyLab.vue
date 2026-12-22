<script setup lang="ts">
/** Harmonic Atlas: the chord path with common tones, the pitch-class wheel and the candidate scales. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { fitSquare } from '@/utils/fit'
import { prettyChord } from '@/utils/music'

interface HarmonyData {
  key: { global: { label: string; ambiguous: boolean; candidates: { label: string; score: number }[] } }
  pitchClasses: Record<string, number>
  scales: { label: string; tonic: string; coverage: number; score: number; outside: string[] }[]
  commonTones: { from: string; to: string; time: number; common: string[]; share: number }[]
  pedals: { pitchClass: string; start: number; end: number }[]
  rhythm: { meanSeconds: number; meanBeats: number; changes: number; longest: number }
  ambiguous: { id: string; label: string; alternative: string }[]
  chords: { id: string; start: number; end: number; label: string; score: number | null }[]
}

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)

const harmony = useAnalysis<HarmonyData>('harmony', lab.regionParams)
const mode = computed(() => props.pane.mode ?? 'chords')
const x = computed(() => timeScale(lab.region.value, Math.max(width.value, 10)))
const chords = computed(() => (harmony.data.value?.chords ?? []).filter((chord) => chord.label !== 'N'))
const ambiguousIds = computed(() => new Set((harmony.data.value?.ambiguous ?? []).map((item) => item.id)))
const showAlternatives = computed(() => props.pane.params?.showAlternatives !== false)
/** The same reading (e.g. Dm → Dm7) usually repeats: list each pair once, with how many chords it concerns. */
const alternatives = computed(() => {
  const counts = new Map<string, { label: string; alternative: string; count: number }>()
  for (const item of harmony.data.value?.ambiguous ?? []) {
    const key = `${item.label}|${item.alternative}`
    const entry = counts.get(key) ?? { label: item.label, alternative: item.alternative, count: 0 }
    entry.count++
    counts.set(key, entry)
  }
  return [...counts.values()]
})
/** The 12 pitch classes on a circle of fifths, with their weight in the region. */
const wheel = computed(() => {
  const order = ['C', 'G', 'D', 'A', 'E', 'B', 'F#', 'Db', 'Ab', 'Eb', 'Bb', 'F']
  const weights = harmony.data.value?.pitchClasses ?? {}
  const max = Math.max(0.001, ...Object.values(weights))
  return order.map((name, i) => {
    const angle = (i / 12) * Math.PI * 2 - Math.PI / 2
    return { name, weight: (weights[name] ?? 0) / max, x: 110 + Math.cos(angle) * 82, y: 110 + Math.sin(angle) * 82 }
  })
})

/** The chord strip (authored at 96 px) grows with the free height; the notes under it keep their room. */
const stripScale = computed(() => lab.fit(96, 2.2, 100 + (showAlternatives.value ? alternatives.value.length * 22 : 0)))
const wheelSize = computed(() => fitSquare(220, width.value, lab.paneSize.value.height - 120))

function u(value: number): number {
  return value * stripScale.value
}

function pickChord(chord: HarmonyData['chords'][number]): void {
  lab.workspace.selectedChordId = chord.id
  lab.selectRange({ start: chord.start, end: chord.end })
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="harmony.loading.value" :error="harmony.error.value"
    :findings="harmony.findings.value" :limitations="harmony.limitations.value" @retry="harmony.reload"
  >
    <div v-if="harmony.data.value" ref="host" class="atlas">
      <p class="summary">
        <span class="kind inference">{{ t('studio.kinds.inference') }}</span>
        {{ t('studio.harmony.key', { key: harmony.data.value.key.global.label }) }}
        <span v-if="harmony.data.value.key.global.ambiguous" class="meta">· {{ t('studio.harmony.ambiguousKey') }}</span>
        <span class="meta num">· {{ t('studio.harmony.rhythm', { n: harmony.data.value.rhythm.changes, s: harmony.data.value.rhythm.meanSeconds.toFixed(1) }) }}</span>
      </p>

      <svg v-if="mode === 'chords' && width" :width="width" :height="u(96)" role="img" :aria-label="t('studio.harmony.aria')">
        <g v-for="(chord, i) in chords" :key="chord.id" class="hit" @click="pickChord(chord)">
          <rect
            :x="x(chord.start)" :y="u(30)" :width="Math.max(2, x(chord.end) - x(chord.start) - 2)" :height="u(30)" rx="3"
            class="chord" :class="{ ambiguous: ambiguousIds.has(chord.id), selected: lab.workspace.selectedChordId === chord.id }"
          />
          <text v-if="x(chord.end) - x(chord.start) > 22" :x="x(chord.start) + 4" :y="u(45)" class="chord-label">{{ prettyChord(chord.label) }}</text>
          <path v-if="i > 0 && harmony.data.value.commonTones[i - 1]" :d="`M${x(chord.start) - 8},${u(28)} Q${x(chord.start)},${u(28) - u(20) * harmony.data.value.commonTones[i - 1]!.share} ${x(chord.start) + 8},${u(28)}`" class="link">
            <title>{{ t('studio.harmony.common', { notes: harmony.data.value.commonTones[i - 1]!.common.join(' ') }) }}</title>
          </path>
        </g>
        <g v-for="pedal in harmony.data.value.pedals" :key="`${pedal.pitchClass}-${pedal.start}`">
          <rect :x="x(pedal.start)" :y="u(70)" :width="x(pedal.end) - x(pedal.start)" :height="u(8)" class="pedal" />
          <text :x="x(pedal.start)" :y="u(92)" class="meta-text">{{ t('studio.harmony.pedal', { note: pedal.pitchClass }) }}</text>
        </g>
      </svg>

      <svg v-else-if="mode === 'voicings'" :width="wheelSize" :height="wheelSize" viewBox="0 0 220 220" role="img" :aria-label="t('studio.harmony.wheel')">
        <circle cx="110" cy="110" r="82" class="ring" />
        <g v-for="item in wheel" :key="item.name">
          <circle :cx="item.x" :cy="item.y" :r="6 + item.weight * 14" class="pc" :fill-opacity="0.15 + item.weight * 0.8" />
          <text :x="item.x" :y="item.y + 4" text-anchor="middle" class="pc-label">{{ prettyChord(item.name) }}</text>
        </g>
      </svg>

      <table v-else class="data-table">
        <thead><tr><th>{{ t('studio.harmony.scale') }}</th><th>{{ t('studio.harmony.coverage') }}</th><th>{{ t('studio.harmony.outside') }}</th></tr></thead>
        <tbody>
          <tr v-for="scale in harmony.data.value.scales" :key="scale.label">
            <td>{{ scale.label }}</td>
            <td><span class="bar" :style="{ width: `${scale.coverage * 80}px` }" /> <span class="num">{{ Math.round(scale.coverage * 100) }} %</span></td>
            <td class="mono">{{ scale.outside.map(prettyChord).join(' ') || '—' }}</td>
          </tr>
        </tbody>
      </table>

      <ul v-if="showAlternatives && alternatives.length" class="alts meta">
        <li v-for="item in alternatives" :key="`${item.label}-${item.alternative}`">
          <span class="kind hypothesis">{{ t('studio.kinds.inference') }}</span>
          {{ t('studio.harmony.alternative', { label: prettyChord(item.label), alt: prettyChord(item.alternative) }) }}
          <span v-if="item.count > 1" class="num">×{{ item.count }}</span>
        </li>
      </ul>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.atlas { display: grid; gap: var(--space-3); }
.summary { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.chord { fill: var(--panel-2); stroke: var(--family-harmony); &.ambiguous { stroke-dasharray: 3 2; } &.selected { fill: var(--accent-soft); } }
.chord-label { fill: var(--text); font: 600 calc(11px * var(--lab-scale, 1)) var(--font-mono); pointer-events: none; }
.link { fill: none; stroke: var(--family-harmony); stroke-width: 1.5; }
.pedal { fill: var(--family-bass); opacity: 0.6; }
.meta-text { fill: var(--text-2); font-size: calc(10px * var(--lab-scale, 1)); }
.ring { fill: none; stroke: var(--grid-strong); }
.pc { fill: var(--family-harmony); }
.pc-label { fill: var(--text); font: 600 10.5px var(--font-mono); pointer-events: none; }
.bar { display: inline-block; height: 6px; border-radius: 2px; background: var(--family-harmony); vertical-align: middle; }
.alts { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.hit { cursor: pointer; }
</style>
