<script setup lang="ts">
/** Transition Microscope: before / core / after of a change, with the devices that make it (entries, breaks, chords…). */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import { formatTime } from '@/utils/time'

interface Transition {
  time: number
  label: string | null
  before: [number, number]
  core: [number, number]
  after: [number, number]
  entering: string[]
  exiting: string[]
  anticipations: string[]
  overlaps: string[]
  silence: { start: number; end: number } | null
  chordChange: boolean
  measures: { levelDb: (number | null)[]; centroidHz: (number | null)[]; onsetsPerSecond: number[]; layers: number[] }
  devices: string[]
}
interface TransitionData { transitions: Transition[] }

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()
const chosen = ref(0)

const params = computed(() => (props.pane.params?.time !== undefined ? { time: props.pane.params.time } : {}))
const transitions = useAnalysis<TransitionData>('transitions', params)
const list = computed(() => transitions.data.value?.transitions ?? [])
const current = computed(() => list.value[Math.min(chosen.value, list.value.length - 1)] ?? null)
const measureRows = computed(() => {
  const m = current.value?.measures
  if (!m) return []
  return [
    { id: 'levelDb', values: m.levelDb, unit: 'dB' },
    { id: 'centroidHz', values: m.centroidHz, unit: 'Hz' },
    { id: 'onsetsPerSecond', values: m.onsetsPerSecond, unit: '/s' },
    { id: 'layers', values: m.layers, unit: '' },
  ]
})

function listen(part: [number, number]): void {
  void lab.listen({ start: part[0], end: part[1] })
}

function format(value: number | null): string {
  if (value === null) return '—'
  return Number.isInteger(value) || Math.abs(value) >= 100 ? value.toFixed(0) : value.toFixed(1)
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="transitions.loading.value" :error="transitions.error.value" :findings="transitions.findings.value"
    :limitations="transitions.limitations.value" :empty="transitions.data.value && !list.length ? t('studio.transition.none') : null" @retry="transitions.reload"
  >
    <template #tools>
      <select v-if="list.length > 1" v-model.number="chosen" class="input" :aria-label="t('studio.transition.choose')">
        <option v-for="(item, i) in list" :key="item.time" :value="i">{{ item.label ?? '' }} {{ formatTime(item.time, 1) }}</option>
      </select>
    </template>
    <div v-if="current" class="micro">
      <div class="zones">
        <button class="zone" @click="listen(current.before)"><span class="label">{{ t('studio.transition.before') }}</span><span class="num meta">{{ formatTime(current.before[0], 1) }}</span></button>
        <button class="zone core" @click="listen(current.core)"><span class="label">{{ t('studio.transition.core') }}</span><span class="num meta">{{ formatTime(current.time, 1) }}</span></button>
        <button class="zone" @click="listen(current.after)"><span class="label">{{ t('studio.transition.after') }}</span><span class="num meta">{{ formatTime(current.after[1], 1) }}</span></button>
      </div>
      <table class="data-table">
        <thead><tr><th /><th>{{ t('studio.transition.before') }}</th><th>{{ t('studio.transition.after') }}</th></tr></thead>
        <tbody>
          <tr v-for="row in measureRows" :key="row.id">
            <th>{{ t(`studio.transition.m.${row.id}`) }}</th>
            <td class="num">{{ format(row.values[0] ?? null) }} {{ row.unit }}</td>
            <td class="num">{{ format(row.values[1] ?? null) }} {{ row.unit }}</td>
          </tr>
        </tbody>
      </table>
      <ul class="devices">
        <li v-for="device in current.devices" :key="device"><span class="kind detection">{{ t('studio.kinds.detection') }}</span> {{ device }}</li>
      </ul>
      <div class="layers">
        <button v-for="key in current.entering" :key="`in-${key}`" class="chip in" @click="lab.selectTracks([key])">+ {{ lab.label(key) }}</button>
        <button v-for="key in current.exiting" :key="`out-${key}`" class="chip out" @click="lab.selectTracks([key])">− {{ lab.label(key) }}</button>
      </div>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.micro { display: grid; gap: var(--space-3); }
.zones { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 4px; }
.zone { display: grid; gap: 2px; padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); background: var(--panel-2); text-align: left; cursor: pointer; &.core { border-color: var(--accent); background: var(--accent-soft); } &:hover { border-color: var(--border-strong); } }
.devices { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.layers { display: flex; flex-wrap: wrap; gap: 4px; .chip { background: none; cursor: pointer; } .in { color: var(--success); } .out { color: var(--danger); } }
</style>
