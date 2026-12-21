<script setup lang="ts">
/** Composition X-Ray: synchronized lanes (sections, harmony, layer activity, density, energy, novelty, events). */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { timeScale, useLab, useWidth } from '@/studio/useLab'
import { prettyChord } from '@/utils/music'
import { shorten } from '@/utils/text'

interface LayersData {
  windows: [number, number][]
  layers: { key: string; label: string; family: string; activity: number[] }[]
  density: number[]
}
interface EnergyData {
  windows: [number, number][]
  factors: { id: string; label: string; normalised: number[] }[]
  composite: { values: number[] }
}

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

const host = ref<HTMLElement>()
const width = useWidth(host)
const LANE = 18
const ALL_LANES = ['sections', 'harmony', 'activity', 'density', 'energy', 'novelty', 'events']

const layers = useAnalysis<LayersData>('layers', lab.regionParams)
const energy = useAnalysis<EnergyData>('energy', lab.regionParams)

const lanes = computed(() => {
  const chosen = props.pane.params?.lanes as string[] | undefined
  return chosen?.length ? ALL_LANES.filter((lane) => chosen.includes(lane)) : ALL_LANES
})
const x = computed(() => timeScale(lab.region.value, Math.max(width.value - 120, 10)))
const sections = computed(() => lab.song.sections.filter((s) => s.end > lab.region.value.start && s.start < lab.region.value.end))
const chords = computed(() => lab.song.chords.filter((c) => c.end > lab.region.value.start && c.start < lab.region.value.end && c.label !== 'N'))
const events = computed(() => lab.song.events.filter((e) => e.time >= lab.region.value.start && e.time <= lab.region.value.end))
const maxDensity = computed(() => Math.max(1, ...(layers.data.value?.density ?? [1])))
const novelty = computed(() => energy.data.value?.factors.find((f) => f.id === 'novelty')?.normalised ?? [])
const findings = computed(() => [...layers.findings.value, ...energy.findings.value])
const limitations = computed(() => [...layers.limitations.value, ...energy.limitations.value])

function windowRect(window: [number, number]): { x: number; w: number } {
  const left = x.value(window[0])
  return { x: left, w: Math.max(1, x.value(window[1]) - left - 1) }
}

function curve(values: number[], windows: [number, number][], height: number, max = 1): string {
  return values.map((value, i) => {
    const window = windows[i]!
    const px = x.value((window[0] + window[1]) / 2)
    return `${i ? 'L' : 'M'}${px.toFixed(1)},${(height - (value / max) * (height - 2)).toFixed(1)}`
  }).join(' ')
}

function laneTop(name: string): number {
  const fixed = lanes.value.indexOf(name)
  const activityIndex = lanes.value.indexOf('activity')
  const layerRows = layers.data.value?.layers.length ?? 0
  return fixed * (LANE + 6) + (activityIndex >= 0 && fixed > activityIndex ? (layerRows - 1) * (LANE - 4) : 0)
}

function reload(): void {
  void layers.reload()
  void energy.reload()
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="layers.loading.value || energy.loading.value"
    :error="layers.error.value ?? energy.error.value" :findings="findings" :limitations="limitations" @retry="reload"
  >
    <div ref="host" class="xray">
      <svg v-if="width" :width="width" :height="laneTop('events') + LANE * 2 + 8" role="img" :aria-label="t('studio.xray.aria')">
        <g transform="translate(120 0)">
          <template v-if="lanes.includes('sections')">
            <g :transform="`translate(0 ${laneTop('sections')})`">
              <g v-for="section in sections" :key="section.id" class="hit" @click="lab.selectRange(section)">
                <rect :x="x(section.start)" :width="Math.max(2, x(section.end) - x(section.start) - 2)" :height="LANE" rx="3" class="section" />
                <text :x="x(section.start) + 6" :y="13" class="label-text">{{ section.label }}</text>
              </g>
            </g>
          </template>
          <template v-if="lanes.includes('harmony')">
            <g :transform="`translate(0 ${laneTop('harmony')})`">
              <g v-for="chord in chords" :key="chord.id">
                <rect :x="x(chord.start)" :width="Math.max(1, x(chord.end) - x(chord.start) - 1)" :height="LANE" class="chord" />
                <text v-if="x(chord.end) - x(chord.start) > 26" :x="x(chord.start) + 3" :y="13" class="label-text mono">{{ prettyChord(chord.label) }}</text>
              </g>
            </g>
          </template>
          <template v-if="lanes.includes('activity') && layers.data.value">
            <g
              v-for="(layer, row) in layers.data.value.layers" :key="layer.key" :transform="`translate(0 ${laneTop('activity') + row * (LANE - 4)})`"
              class="hit" :opacity="lab.faded(layer.key) ? 0.25 : 1" @click="lab.selectTracks([layer.key])"
            >
              <rect
                v-for="(value, i) in layer.activity" :key="i" :x="windowRect(layers.data.value.windows[i]!).x" :width="windowRect(layers.data.value.windows[i]!).w"
                :height="LANE - 6" rx="2" :fill="lab.color(layer.key, layer.family)" :fill-opacity="0.08 + value * 0.85"
              />
              <rect v-if="lab.emphasised(layer.key)" x="-4" :width="x(lab.region.value.end) + 8" :height="LANE - 5" class="emph" />
            </g>
          </template>
          <g v-if="lanes.includes('density') && layers.data.value" :transform="`translate(0 ${laneTop('density')})`">
            <path :d="curve(layers.data.value.density, layers.data.value.windows, LANE, maxDensity)" class="line density" />
          </g>
          <g v-if="lanes.includes('energy') && energy.data.value" :transform="`translate(0 ${laneTop('energy')})`">
            <path :d="curve(energy.data.value.composite.values, energy.data.value.windows, LANE)" class="line energy" />
          </g>
          <g v-if="lanes.includes('novelty') && energy.data.value" :transform="`translate(0 ${laneTop('novelty')})`">
            <path :d="curve(novelty, energy.data.value.windows, LANE)" class="line novelty" />
          </g>
          <g v-if="lanes.includes('events')" :transform="`translate(0 ${laneTop('events')})`">
            <g v-for="event in events" :key="event.id" class="hit" @click="lab.player.seek(event.time)">
              <title>{{ event.description }}</title>
              <line :x1="x(event.time)" :x2="x(event.time)" y1="0" :y2="LANE" class="event" :class="event.type" />
            </g>
          </g>
          <g v-for="item in lab.studio.highlights" :key="`${item.start}-${item.label}`">
            <rect :x="x(item.start)" :width="Math.max(2, x(item.end) - x(item.start))" y="0" :height="laneTop('events') + LANE" class="highlight" />
          </g>
          <line :x1="x(lab.player.position)" :x2="x(lab.player.position)" y1="0" :y2="laneTop('events') + LANE" class="playhead" />
        </g>
        <g class="names">
          <text v-if="lanes.includes('sections')" x="0" :y="laneTop('sections') + 13">{{ t('studio.xray.sections') }}</text>
          <text v-if="lanes.includes('harmony')" x="0" :y="laneTop('harmony') + 13">{{ t('studio.xray.harmony') }}</text>
          <template v-if="lanes.includes('activity') && layers.data.value">
            <text v-for="(layer, row) in layers.data.value.layers" :key="layer.key" x="0" :y="laneTop('activity') + row * (LANE - 4) + 10"><title>{{ lab.label(layer.key) }}</title>{{ shorten(lab.label(layer.key), 16) }}</text>
          </template>
          <text v-if="lanes.includes('density')" x="0" :y="laneTop('density') + 13">{{ t('studio.xray.density') }}</text>
          <text v-if="lanes.includes('energy')" x="0" :y="laneTop('energy') + 13">{{ t('studio.xray.energy') }}</text>
          <text v-if="lanes.includes('novelty')" x="0" :y="laneTop('novelty') + 13">{{ t('studio.xray.novelty') }}</text>
          <text v-if="lanes.includes('events')" x="0" :y="laneTop('events') + 13">{{ t('studio.xray.events') }}</text>
        </g>
      </svg>
    </div>
  </LabFrame>
</template>

<style scoped lang="scss">
.xray { width: 100%; }
.names text, .label-text { fill: var(--text-2); font-size: 10.5px; }
.label-text { fill: var(--text); pointer-events: none; }
.section { fill: var(--raised); stroke: var(--border); }
.chord { fill: var(--panel-2); stroke: var(--grid-strong); }
.line { fill: none; stroke-width: 1.5; }
.density { stroke: var(--family-pulse); }
.energy { stroke: var(--accent); }
.novelty { stroke: var(--family-counterpoint); }
.event { stroke: var(--text-3); stroke-width: 2; &.entry { stroke: var(--success); } &.exit { stroke: var(--danger); } }
.highlight { fill: var(--highlight); pointer-events: none; }
.emph { fill: none; stroke: var(--accent); stroke-width: 1; pointer-events: none; }
.playhead { stroke: var(--playhead); stroke-width: 1; pointer-events: none; }
.hit { cursor: pointer; }
</style>
