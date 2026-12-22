<script setup lang="ts">
/** Rhythm Microscope: per-layer step grid (or circle) of how often each subdivision sounds, its accent and timing. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import { fitSquare } from '@/utils/fit'

interface Pattern {
  beatsPerBar: number
  subdivisions: number
  bars: number
  strength: number[]
  accent: (number | null)[]
  microtimingMs: (number | null)[]
  patternRepetition: number
  variations: number
  possibleDetectionErrors: unknown[]
  syncopation: { steps: number[]; perBar: number; accentChecked: boolean; accentedShare: number | null; method: string }
}
interface RhythmLayer { key: string; label: string; family: string; onsetCount: number; onsetsPerSecond: number; pattern: Pattern | null; polyrhythm: { ratio: string } | null }
interface RhythmData { hasBars: boolean; beatSeconds: number; layers: RhythmLayer[]; pulse: { clear: boolean; reason: string | null } }

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

const params = computed(() => ({ ...lab.regionParams.value, trackKeys: props.pane.params?.trackKeys }))
const rhythm = useAnalysis<RhythmData>('rhythm', params)
const layers = computed(() => (rhythm.data.value?.layers ?? []).filter((layer) => layer.pattern))
const showTiming = computed(() => props.pane.params?.showMicrotiming !== false)
const subdivisionKinds = computed(() => [...new Set(layers.value.map((layer) => layer.pattern!.subdivisions))])
const legend = computed(() => {
  const kinds = subdivisionKinds.value.map((n) => t(n === 3 ? 'studio.rhythm.ternary' : 'studio.rhythm.binary'))
  return t('studio.rhythm.legend', { kind: kinds.join(' / ') || t('studio.rhythm.binary') })
})

const BASE_STEP = 18
/** Step cells grow with the free height (capped); the legend and the notice keep their room. */
const stepHeight = computed(() => BASE_STEP * lab.fit(layers.value.length * (BASE_STEP + 6), 3, 90))
const circleSize = computed(() => fitSquare(240, lab.paneSize.value.width, lab.paneSize.value.height - 70))

function stepStyle(layer: RhythmLayer, step: number): Record<string, string> {
  const strength = layer.pattern!.strength[step] ?? 0
  return { background: lab.color(layer.key, layer.family), opacity: String(0.08 + strength * 0.92) }
}

function stepTitle(layer: RhythmLayer, step: number): string {
  const p = layer.pattern!
  const timing = p.microtimingMs[step]
  return t('studio.rhythm.step', {
    step: step + 1, share: Math.round((p.strength[step] ?? 0) * 100), accent: p.accent[step] ?? '—', timing: timing ?? '—',
  })
}

/** Circular mode: steps around a circle; the radius of each dot is how often that step sounds. */
function circleDots(layer: RhythmLayer, ring: number): { x: number; y: number; r: number; on: number }[] {
  const steps = layer.pattern!.strength.length
  return layer.pattern!.strength.map((strength, i) => {
    const angle = (i / steps) * Math.PI * 2 - Math.PI / 2
    const radius = 30 + ring * 18
    return { x: 120 + Math.cos(angle) * radius, y: 120 + Math.sin(angle) * radius, r: 1.5 + strength * 5, on: strength }
  })
}

function isSyncopated(layer: RhythmLayer, step: number): boolean {
  return layer.pattern!.syncopation.steps.includes(step)
}

function syncopationTitle(layer: RhythmLayer): string {
  const synco = layer.pattern!.syncopation
  const accent = synco.accentChecked && synco.accentedShare !== null
    ? t('studio.rhythm.accented', { n: Math.round(synco.accentedShare * 100) })
    : t('studio.rhythm.noAccent')
  return `${synco.method} ${accent}`
}

function timingOffset(ms: number | null): string {
  return ms === null ? '0' : `${Math.max(-12, Math.min(12, ms / 4))}px`
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="rhythm.loading.value" :error="rhythm.error.value" :findings="rhythm.findings.value"
    :limitations="rhythm.limitations.value" :empty="rhythm.data.value && !rhythm.data.value.hasBars ? t('studio.rhythm.noBars') : null" @retry="rhythm.reload"
  >
    <template v-if="rhythm.data.value">
      <p v-if="!rhythm.data.value.pulse.clear && rhythm.data.value.pulse.reason" class="notice warning">{{ rhythm.data.value.pulse.reason }}</p>
      <div v-if="pane.mode !== 'circular'" class="grid">
        <div v-for="layer in layers" :key="layer.key" class="row" :class="{ faded: lab.faded(layer.key), emph: lab.emphasised(layer.key) }">
          <button class="name" @click="lab.selectTracks([layer.key])">
            <span class="family-dot" :style="{ background: lab.color(layer.key, layer.family) }" />{{ layer.label }}
          </button>
          <div class="steps" :style="{ gridTemplateColumns: `repeat(${layer.pattern!.strength.length}, 1fr)` }">
            <span
              v-for="(_, step) in layer.pattern!.strength" :key="step" class="step" :style="{ height: `${stepHeight}px` }" :class="{ beat: step % layer.pattern!.subdivisions === 0, synco: isSyncopated(layer, step) }"
              :title="stepTitle(layer, step)"
            >
              <i :style="{ ...stepStyle(layer, step), translate: showTiming ? `${timingOffset(layer.pattern!.microtimingMs[step] ?? null)} 0` : '0' }" />
            </span>
          </div>
          <span class="meta num stats">
            {{ t('studio.rhythm.repetition', { n: Math.round(layer.pattern!.patternRepetition * 100) }) }} · {{ layer.onsetsPerSecond.toFixed(1) }}/s
            <span v-if="layer.pattern!.syncopation.perBar > 0" class="kind detection" :title="syncopationTitle(layer)">
              {{ t('studio.rhythm.syncopation', { n: layer.pattern!.syncopation.perBar }) }}
            </span>
            <span v-if="layer.polyrhythm" class="kind hypothesis">{{ layer.polyrhythm.ratio }}</span>
            <span v-if="layer.pattern!.possibleDetectionErrors.length" class="kind hypothesis" :title="t('studio.rhythm.detectionErrors')">{{ layer.pattern!.possibleDetectionErrors.length }} ?</span>
          </span>
        </div>
      </div>
      <svg v-else :width="circleSize" :height="circleSize" viewBox="0 0 240 240" role="img" :aria-label="t('studio.rhythm.circle')">
        <g v-for="(layer, ring) in layers.slice(0, 5)" :key="layer.key" :opacity="lab.faded(layer.key) ? 0.25 : 1">
          <circle v-for="(dot, i) in circleDots(layer, ring)" :key="i" :cx="dot.x" :cy="dot.y" :r="dot.r" :fill="lab.color(layer.key, layer.family)" :fill-opacity="0.2 + dot.on * 0.8" />
        </g>
      </svg>
      <p class="meta">{{ legend }}</p>
    </template>
  </LabFrame>
</template>

<style scoped lang="scss">
.grid { display: grid; gap: 6px; }
.row { display: grid; grid-template-columns: 140px 1fr auto; gap: var(--space-2); align-items: center; &.faded { opacity: 0.3; } &.emph .name { color: var(--accent); } }
.name { font-size: calc(var(--text-body) * var(--lab-scale, 1)); display: flex; align-items: center; gap: 6px; overflow: hidden; padding: 0; border: 0; background: none; text-align: left; white-space: nowrap; cursor: pointer; }
.steps { display: grid; gap: 2px; }
.step { position: relative; border-radius: 2px; background: var(--panel-2); &.beat { box-shadow: inset 1px 0 0 var(--border-strong); } i { position: absolute; inset: 3px; border-radius: 2px; } &.synco { outline: 1px dashed var(--accent); outline-offset: -1px; } }
.stats { display: flex; gap: 6px; align-items: center; }
</style>
