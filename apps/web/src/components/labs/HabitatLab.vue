<script setup lang="ts">
/** Frequency Habitat: where each layer lives, by played register (MIDI) or by spectral bands of its stem. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import { pitchName } from '@/utils/music'

interface RegisterData {
  pitch: {
    tracks: Record<string, { low: number; median: number; high: number; histogram: Record<string, number> }>
    overlaps: { tracks: [string, string]; share: number }[]
    separation: { lower: string; upper: string; semitones: number }[]
  }
  spectral: { bands: number[]; tracks: Record<string, number[]>; mix: number[]; masking: { tracks: [string, string]; labels: string[]; bands: number[] }[] }
}

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

const register = useAnalysis<RegisterData>('register', lab.regionParams)
const mode = computed(() => props.pane.mode ?? 'pitch')
const PITCH_LOW = 24
const PITCH_HIGH = 108
const pitchRows = computed(() => Object.entries(register.data.value?.pitch.tracks ?? {}))
const spectralRows = computed(() => Object.entries(register.data.value?.spectral.tracks ?? {}))
const bands = computed(() => register.data.value?.spectral.bands ?? [])
const showMasking = computed(() => props.pane.params?.showMasking !== false)
const maskedBands = computed(() => new Set((register.data.value?.spectral.masking ?? []).flatMap((item) => item.bands)))

/** Lane and cell heights grow with the free height (capped); the facts below keep their room. */
const rowScale = computed(() => {
  const rows = mode.value === 'pitch' ? pitchRows.value.length : spectralRows.value.length
  return lab.fit(rows * 22 + 30, 2.4, 110)
})
const rowStyle = computed(() => ({ '--lane-h': `${14 * rowScale.value}px`, '--cell-h': `${18 * rowScale.value}px` }))

function pitchLeft(pitch: number): string {
  return `${((pitch - PITCH_LOW) / (PITCH_HIGH - PITCH_LOW)) * 100}%`
}

function pitchWidth(low: number, high: number): string {
  return `${(Math.max(high - low, 1) / (PITCH_HIGH - PITCH_LOW)) * 100}%`
}

/** dB → 0..1 for the cell shading (−60 dB silent, 0 dB full). */
function level(db: number): number {
  return Number.isFinite(db) ? Math.max(0, Math.min(1, (db + 60) / 60)) : 0
}

function bandLabel(hz: number): string {
  return hz >= 1000 ? `${(hz / 1000).toFixed(hz >= 10000 ? 0 : 1)}k` : `${Math.round(hz)}`
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="register.loading.value" :error="register.error.value" :findings="register.findings.value"
    :limitations="register.limitations.value" @retry="register.reload"
  >
    <template v-if="register.data.value">
      <div v-if="mode === 'pitch'" class="pitch" :style="rowStyle">
        <div class="octaves meta num"><span v-for="pitch in [24, 36, 48, 60, 72, 84, 96]" :key="pitch" :style="{ left: pitchLeft(pitch) }">{{ pitchName(pitch) }}</span></div>
        <div v-for="[key, range] in pitchRows" :key="key" class="lane" :class="{ faded: lab.faded(key) }" @click="lab.selectTracks([key])">
          <span class="name">{{ lab.label(key) }}</span>
          <div class="track">
            <span class="range" :style="{ left: pitchLeft(range.low), width: pitchWidth(range.low, range.high), background: lab.color(key) }" />
            <span class="median" :style="{ left: pitchLeft(range.median) }" :title="pitchName(Math.round(range.median))" />
          </div>
        </div>
        <ul class="facts meta">
          <li v-for="item in register.data.value.pitch.overlaps" :key="item.tracks.join()">
            <span class="kind measurement">{{ t('studio.kinds.measurement') }}</span>
            {{ t('studio.habitat.overlap', { a: lab.label(item.tracks[0]), b: lab.label(item.tracks[1]), n: Math.round(item.share * 100) }) }}
          </li>
        </ul>
      </div>
      <div v-else class="spectral" :style="rowStyle">
        <div class="head meta num">
          <span />
          <span v-for="hz in bands" :key="hz" :class="{ masked: showMasking && maskedBands.has(hz) }">{{ bandLabel(hz) }}</span>
        </div>
        <div v-for="[key, values] in spectralRows" :key="key" class="row" :class="{ faded: lab.faded(key) }">
          <span class="name">{{ lab.label(key) }}</span>
          <span v-for="(db, i) in values" :key="i" class="cell" :style="{ background: lab.color(key), opacity: 0.08 + level(db) * 0.9 }" :title="`${bandLabel(bands[i] ?? 0)} Hz · ${Number.isFinite(db) ? db.toFixed(0) : '−∞'} dB`" />
        </div>
        <ul v-if="showMasking" class="facts meta">
          <li v-for="item in register.data.value.spectral.masking" :key="item.tracks.join()">
            <span class="kind hypothesis">{{ t('studio.kinds.inference') }}</span>
            {{ t('studio.habitat.masking', { a: item.labels[0], b: item.labels[1], bands: item.bands.map(bandLabel).join(', ') }) }}
          </li>
          <li v-if="!spectralRows.some(([key]) => key !== 'original')">{{ t('studio.habitat.noStems') }}</li>
        </ul>
      </div>
    </template>
  </LabFrame>
</template>

<style scoped lang="scss">
.pitch { position: relative; display: grid; gap: 6px; }
.octaves { position: relative; height: 14px; margin-left: 140px; span { position: absolute; translate: -50% 0; } }
.lane { display: grid; grid-template-columns: 132px 1fr; gap: 8px; align-items: center; cursor: pointer; &.faded { opacity: 0.3; } }
.name { font-size: calc(var(--text-body) * var(--lab-scale, 1)); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.track { position: relative; height: var(--lane-h, 14px); border-radius: 3px; background: var(--panel-2); }
.range { position: absolute; top: 2px; bottom: 2px; border-radius: 3px; opacity: 0.8; }
.median { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--text); }
.spectral { display: grid; gap: 3px; }
.head, .row { display: grid; grid-template-columns: 132px repeat(10, 1fr); gap: 3px; align-items: center; }
.head .masked { color: var(--warning); font-weight: 600; }
.row.faded { opacity: 0.3; }
.cell { height: var(--cell-h, 18px); border-radius: 2px; }
.facts { margin: var(--space-2) 0 0; padding: 0; list-style: none; display: grid; gap: 4px; }
</style>
