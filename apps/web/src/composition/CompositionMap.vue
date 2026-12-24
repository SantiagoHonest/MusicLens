<script setup lang="ts">
/**
 * The composition map (level 1–2): regions on top, one lane per musical element, appearances as flat blocks and
 * optional layers that only draw what the data supports. SVG/DOM, not canvas: few nodes, real focus and labels.
 *
 * Signs (see the legend): solid block = detected presence; dashed translucent block = hypothesis; empty lane =
 * no activity detected (not a confirmed silence); vertical band = silence measured in the audio.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CompositionMap, MusicalElement, Span } from './types'
import { clipSpan, densitySteps, makeScale, registerSegments, ticks, zoomView } from './geometry'
import MapPlayhead from './MapPlayhead.vue'
import { useExplorationStore } from '@/stores/exploration'
import { useSongStore } from '@/stores/song'
import { formatRange } from '@/utils/time'
import { regionLetter } from './labels'
import { prettyChord } from '@/utils/music'

const props = withDefaults(defineProps<{
  map: CompositionMap
  elements: MusicalElement[]
  width: number
  /** Elements that stay bright; the rest is dimmed (scenes, selection). */
  emphasis?: string[] | null
  transitionTime?: number
  /** A region framed by a scene or a cue. */
  frame?: Span | null
  /** Cue marks of the listening companion. */
  cues?: { time: number; active: boolean; selected: boolean }[]
}>(), { emphasis: null, frame: null, cues: () => [] })

const emit = defineEmits<{
  selectElement: [id: string, appearance: number | null]
  selectRegion: [id: string]
  selectEvent: [id: string]
  seek: [time: number]
}>()

const exploration = useExplorationStore()
const song = useSongStore()
const { t } = useI18n()

const LABEL_W = 178
const LABEL_CHARS = 21
const RIGHT = 12
const RULER_H = 22
const REGION_H = 36
const IDEA_H = 18

const view = computed<Span>(() => exploration.view ?? { start: 0, end: props.map.duration })
const plotWidth = computed(() => Math.max(100, props.width - LABEL_W - RIGHT))
const scale = computed(() => makeScale(view.value, LABEL_W, plotWidth.value))
// Lanes keep room for the subtitle (it tells apart elements with the same register name); only crowded maps compact.
const laneH = computed(() => (props.elements.length > 9 ? 38 : props.elements.length > 6 ? 48 : 58))
const has = (layer: string) => exploration.layers.has(layer as never)
const regionTop = RULER_H + 4
const energyTop = computed(() => regionTop + (has('structure') ? REGION_H + 6 : 0))
const harmonyTop = computed(() => energyTop.value + (has('energy') && props.map.energy ? laneH.value : 0))
const lanesTop = computed(() => harmonyTop.value + (has('harmony') ? 26 : 0) + (has('ideas') && props.map.ideas.length ? IDEA_H : 0))
const height = computed(() => lanesTop.value + props.elements.length * laneH.value + 8)

const tickList = computed(() => ticks(view.value, plotWidth.value, props.map.axis === 'bars' ? props.map.downbeats : []))

const regions = computed(() => props.map.regions.flatMap((region) => {
  const span = clipSpan(region, view.value)
  if (!span) return []
  const x = scale.value.x(span.start)
  const w = scale.value.x(span.end) - x
  const letter = regionLetter(region)
  return [{ region, x, w, letter, showName: w > 122 && region.name, showLetter: w > 12 }]
}))

const chords = computed(() => song.chords.flatMap((chord) => {
  if (chord.label === 'N') return []
  const span = clipSpan(chord, view.value)
  if (!span) return []
  const x = scale.value.x(span.start)
  return [{ id: chord.id, x, w: scale.value.x(span.end) - x, label: prettyChord(chord.label) }]
}))

const silences = computed(() => props.map.events.filter((e) => e.type === 'silence' && e.end).flatMap((e) => {
  const span = clipSpan({ start: e.time, end: e.end! }, view.value)
  return span ? [{ id: e.id, x: scale.value.x(span.start), w: Math.max(2, scale.value.x(span.end) - scale.value.x(span.start)) }] : []
}))

const markedEvents = computed(() => has('events')
  ? props.map.events.filter((e) => e.type !== 'silence' && e.time >= view.value.start && e.time <= view.value.end)
    .map((e) => ({ event: e, x: scale.value.x(e.time) }))
  : [])

interface Lane {
  element: MusicalElement
  title: string
  subtitle: string
  y: number
  dim: boolean
  selected: boolean
  blocks: { index: number; x: number; w: number; label: string; selected: boolean }[]
  density: { x: number; w: number; level: number }[]
  contour: string
  register: string[]
  ideas: { x: number; label: string; kind: string }[]
}

const pitchBounds = computed(() => {
  const registers = props.elements.map((e) => e.register).filter(Boolean)
  return { low: Math.min(...registers.map((r) => r!.min), 36), high: Math.max(...registers.map((r) => r!.max), 84) }
})

const lanes = computed<Lane[]>(() => props.elements.map((element, row) => {
  const y = lanesTop.value + row * laneH.value
  const selected = exploration.elementId === element.id
  const focus = props.emphasis ?? (exploration.elementId ? [exploration.elementId] : null)
  const blocks = element.appearances.flatMap((appearance, index) => {
    const span = clipSpan(appearance, view.value)
    if (!span) return []
    const x = scale.value.x(span.start)
    return [{ index, x, w: Math.max(3, scale.value.x(span.end) - x), label: `${element.name}, ${t('composition.appearance')} ${index + 1}, ${formatRange(appearance)}`,
              selected: selected && exploration.appearance === index }]
  })
  const max = Math.max(...element.profile.density, 0)
  const density = has('density') ? element.appearances.flatMap((appearance) => {
    const span = clipSpan(appearance, view.value)
    return span ? densitySteps(span, props.map.windows, element.profile.density, max).map((step) => ({
      x: scale.value.x(step.start), w: Math.max(1, scale.value.x(step.end) - scale.value.x(step.start)), level: step.level,
    })) : []
  }) : []
  const segments = has('register') ? registerSegments(props.map.windows, element.profile.medianPitch, pitchBounds.value.low, pitchBounds.value.high)
    .map((segment) => segment.filter((p) => p.time >= view.value.start && p.time <= view.value.end)).filter((segment) => segment.length > 1) : []
  const ideas = has('ideas') ? props.map.ideas.flatMap((idea) => idea.appearances
    .filter((a) => a.element === element.id && a.start >= view.value.start && a.start <= view.value.end)
    .map((a) => ({ x: scale.value.x(a.start), label: idea.label.replace(/\D+/g, ''), kind: a.kind }))) : []
  const [head = element.name, ...rest] = element.name.split(' · ')
  const status = element.provisional ? 'provisional' : hypothesis(element) ? t('composition.hypothesis') : ''
  const name = element.nameSource === 'neutral' ? head.replace('Figura de registro ', 'Registro ').replace('Acordes de registro medio','Acordes medios') : head
  // Sparse ticks describe medians, never individual inferred notes. Keep gaps and avoid false continuity.
  const contour: string[] = []
  if (element.register && !element.isDrum && !has('register') && !has('density') && !has('ideas')) {
    const { p10, p90 } = element.register
    let last = -Infinity
    props.map.windows.forEach(([a,b],i) => {
      const pitch = element.profile.medianPitch[i]
      const x = scale.value.x((a+b)/2)
      if (pitch == null || x-last < 10) return
      const block = blocks.find(r => x >= r.x+5 && x <= r.x+r.w-5)
      if (!block) return
      const level = p90 === p10 ? .5 : Math.min(1,Math.max(0,(pitch-p10)/(p90-p10)))
      const top = y+laneH.value/2+(.5-level)*(laneH.value-30)
      contour.push(`M${(x-3.5).toFixed(1)} ${top.toFixed(1)}h7`)
      last = x
    })
  }
  return {
    element, y, selected, blocks, density, ideas,
    contour: contour.join(' '),
    title: compactTitle(name),
    subtitle: rest.join(' · ') || status,
    dim: Boolean(focus && !focus.includes(element.id)),
    register: segments.map((segment) => segment.map((p) => `${scale.value.x(p.time).toFixed(1)},${(y + 6 + p.y * (laneH.value - 12)).toFixed(1)}`).join(' ')),
  }
}))

const energy = computed(() => {
  const data = props.map.energy
  if (!data || !has('energy')) return null
  const top = energyTop.value + 6
  const h = laneH.value - 12
  const points = data.windows.map(([a, b], index) => ({ time: (a + b) / 2, value: data.values[index] ?? 0 }))
    .filter((p) => p.time >= view.value.start && p.time <= view.value.end)
  if (points.length < 2) return null
  const line = points.map((p) => `${scale.value.x(p.time).toFixed(1)},${(top + h - p.value * h).toFixed(1)}`)
  return { line: line.join(' '), polygon: `${scale.value.x(points[0]!.time)},${top + h} ${line.join(' ')} ${scale.value.x(points.at(-1)!.time)},${top + h}` }
})

const frameRect = computed(() => {
  const span = props.frame && clipSpan(props.frame, view.value)
  return span ? { x: scale.value.x(span.start), w: scale.value.x(span.end) - scale.value.x(span.start) } : null
})

const hovered = ref<string | null>(null)
const selectedRegion = computed(() => exploration.compare ?? (exploration.regionId ? [exploration.regionId] : []))

// --- Interaction -----------------------------------------------------------------------------------

const svg = ref<SVGSVGElement>()

function onWheel(event: WheelEvent): void {
  if (!(event.ctrlKey || event.metaKey)) return
  event.preventDefault()
  const rect = svg.value!.getBoundingClientRect()
  const anchor = scale.value.time(((event.clientX - rect.left) / rect.width) * props.width)
  exploration.view = zoomView(view.value, event.deltaY < 0 ? 1.25 : 0.8, anchor, props.map.duration)
}

function onRulerClick(event: MouseEvent): void {
  const rect = svg.value!.getBoundingClientRect()
  const time = scale.value.time(((event.clientX - rect.left) / rect.width) * props.width)
  if (time >= 0 && time <= props.map.duration) emit('seek', time)
}

/** Arrow keys walk the appearances of the focused lane. */
function onLaneKey(event: KeyboardEvent, lane: Lane): void {
  const count = lane.element.appearances.length
  const current = exploration.elementId === lane.element.id ? exploration.appearance ?? -1 : -1
  if (event.key === 'Enter' || event.key === ' ') emit('selectElement', lane.element.id, null)
  else if (!count) return
  else if (event.key === 'ArrowRight') emit('selectElement', lane.element.id, Math.min(count - 1, current + 1))
  else if (event.key === 'ArrowLeft') emit('selectElement', lane.element.id, Math.max(0, current - 1))
  else return
  event.preventDefault()
}

/** Without a subtitle line, the distinguishing tail («posible piano 2») goes first so it is never cut. */
function compactTitle(name: string): string {
  if (name.length <= LABEL_CHARS) return name
  const parts = name.split(' · ')
  const text = parts.length > 1 ? `${parts.slice(1).join(' · ')} · ${parts[0]}` : name
  return `${text.slice(0, LABEL_CHARS - 1)}…`
}

const colour = (element: MusicalElement) => `var(--element-${element.colorIndex})`
const hypothesis = (element: MusicalElement) => element.certainty === 'hypothesis'
</script>

<template>
  <div class="map" :style="{ height: `${height}px` }">
    <svg
      ref="svg" :viewBox="`0 0 ${width} ${height}`" :width="width" :height="height" role="group"
      :aria-label="t('composition.mapLabel', { count: elements.length })" @wheel="onWheel"
    >
      <defs>
        <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="2" height="6" fill="var(--unknown-hatch)" />
        </pattern>
      </defs>

      <!-- Time axis: bars only with a stable metre -->
      <g class="ruler" @click="onRulerClick">
        <rect :x="LABEL_W" y="0" :width="plotWidth" :height="RULER_H" fill="transparent" />
        <text v-if="map.axis === 'bars'" x="0" :y="RULER_H - 7" class="axis-name">{{ t('composition.bars') }}</text>
        <template v-for="tick in tickList" :key="tick.time">
          <line :x1="scale.x(tick.time)" :x2="scale.x(tick.time)" :y1="RULER_H - 5" :y2="height" class="grid" :class="{ major: tick.major }" />
          <text v-if="tick.label && scale.x(tick.time) < width-30" :x="scale.x(tick.time) + 3" :y="RULER_H - 8" class="tick num">{{ tick.label }}</text>
        </template>
      </g>

      <!-- Silences measured in the audio cross every lane -->
      <rect v-for="s in silences" :key="s.id" :x="s.x" :y="lanesTop" :width="s.w" :height="height - lanesTop" class="silence">
        <title>{{ t('composition.silence') }}</title>
      </rect>

      <!-- Regions: letter = identity of the idea, italic name = interpretation -->
      <text v-if="has('structure')" x="24" :y="regionTop+23" class="lane-name strong">{{ t('composition.overview.partsLane') }}</text>
      <g v-if="has('structure')" role="list" :aria-label="t('composition.regions')">
        <g
          v-for="r in regions" :key="r.region.id" role="listitem" class="region" tabindex="0"
          :aria-label="`${r.letter} ${r.region.name ?? ''} ${formatRange(r.region)}`" :aria-pressed="selectedRegion.includes(r.region.id)"
          @mouseenter="hovered = r.region.id" @mouseleave="hovered = null"
          @focus="hovered = r.region.id" @blur="hovered = null"
          @click="emit('selectRegion', r.region.id)" @keydown.enter.prevent="emit('selectRegion', r.region.id)"
        >
          <title>{{ [r.letter, r.region.name, formatRange(r.region)].filter(Boolean).join(' · ') }}</title>
          <rect :x="r.x + 1" :y="regionTop" :width="Math.max(1, r.w - 2)" :height="REGION_H" rx="6" class="region-box" :class="{ selected: selectedRegion.includes(r.region.id) }" />
          <text v-if="r.showLetter" :x="r.x + (r.showName ? 10 : r.w/2)" :text-anchor="r.showName ? 'start' : 'middle'" :y="regionTop + 23" class="region-letter">{{ r.w < 26 ? r.region.letter : r.letter }}</text>
          <text v-if="r.showName" :x="r.x + 9 + r.letter.length * 9 + 8" :y="regionTop + 22" class="region-name">{{ r.region.name }}</text>
          <text v-if="!r.letter && r.region.long && r.w > 200" :x="r.x + r.w - 8" :y="regionTop + 22" text-anchor="end" class="region-note">{{ t('composition.longRegion') }}</text>
        </g>
      </g>

      <path v-if="transitionTime != null && transitionTime >= view.start && transitionTime < view.end" :transform="`translate(${scale.x(transitionTime)},${regionTop-2})`" d="M-5 -6H5L0 0Z" fill="var(--accent)" pointer-events="none" />

      <!-- Harmony: candidate chords, gaps without detection stay empty -->
      <g v-if="has('harmony')" class="harmony">
        <text x="24" :y="harmonyTop + 14" class="lane-sub">{{ t('composition.layers.harmony') }}</text>
        <template v-for="c in chords" :key="c.id">
          <rect :x="c.x + 0.5" :y="harmonyTop" :width="Math.max(1, c.w - 1)" height="20" rx="3" class="chord" />
          <text v-if="c.w > 26" :x="c.x + 4" :y="harmonyTop + 14" class="chord-label">{{ c.label }}</text>
        </template>
      </g>

      <g v-if="has('structure')" pointer-events="none">
        <template v-for="r in regions" :key="r.region.id">
          <rect v-if="selectedRegion.includes(r.region.id) || hovered === r.region.id" :x="r.x" :y="regionTop + REGION_H" :width="r.w" :height="height - regionTop - REGION_H" fill="var(--accent-soft)" />
          <line v-if="r.x > LABEL_W" :x1="r.x" :x2="r.x" :y1="regionTop + REGION_H" :y2="height-8" class="boundary" />
        </template>
      </g>

      <!-- Element lanes -->
      <g role="list" :aria-label="t('composition.elements')">
        <g v-for="lane in lanes" :key="lane.element.id" role="listitem" :opacity="lane.dim ? 0.25 : 1" class="lane">
          <rect :x="LABEL_W" :y="lane.y + 4" :width="plotWidth" :height="laneH - 8" rx="6" class="lane-bg" />
          <g
            class="lane-label" tabindex="0" :aria-label="`${lane.element.name}. ${t('composition.laneHelp')}`"
            :aria-pressed="lane.selected" @click="emit('selectElement', lane.element.id, null)" @keydown="onLaneKey($event, lane)"
          >
            <rect x="0" :y="lane.y + 4" :width="LABEL_W - 12" :height="laneH - 8" rx="6" class="label-hit" :class="{ selected: lane.selected }" />
            <rect x="6" :y="lane.y + laneH / 2 - 5" width="10" height="10" rx="3" :fill="colour(lane.element)" :fill-opacity="hypothesis(lane.element) ? 0.5 : 1" />
            <title>{{ lane.element.name }}</title>
            <text x="24" :y="lane.y + laneH / 2 + (lane.subtitle ? -2 : 5)" class="lane-name" :class="{ strong: lane.selected }">{{ lane.title }}</text>
            <text v-if="lane.subtitle" x="24" :y="lane.y + laneH / 2 + 13" class="lane-sub">{{ lane.subtitle.length > 26 ? `${lane.subtitle.slice(0, 25)}…` : lane.subtitle }}</text>
          </g>
          <rect
            v-for="block in lane.blocks" :key="block.index" class="block" :class="{ hypothesis: hypothesis(lane.element), selected: block.selected }"
            :x="block.x" :y="lane.y + 8" :width="block.w" :height="laneH - 16" rx="5"
            :fill="colour(lane.element)" :stroke="colour(lane.element)"
            @click="emit('selectElement', lane.element.id, block.index)"
          ><title>{{ block.label }}</title></rect>
          <path v-if="lane.contour" :d="lane.contour" class="contour" />
          <rect v-for="(step, index) in lane.density" :key="`d${index}`" :x="step.x" :y="lane.y + 8" :width="step.w" :height="laneH - 16" class="density" :opacity="0.55 * (1 - step.level)" />
          <polyline v-for="(points, index) in lane.register" :key="`r${index}`" :points="points" class="register" />
          <g v-for="(idea, index) in lane.ideas" :key="`i${index}`" class="idea-mark">
            <rect :x="idea.x - 7" :y="lane.y + 1" width="14" height="12" rx="3" :class="idea.kind" />
            <text :x="idea.x" :y="lane.y + 10.5" text-anchor="middle">{{ idea.label }}</text>
          </g>
        </g>
      </g>

      <!-- Energy: composite estimate, never a measure of emotion -->
      <g v-if="energy" class="energy">
        <title>{{ t('composition.layerHelp.energy') }}</title>
        <text x="24" :y="energyTop + laneH / 2 + 5" class="lane-name">{{ t('composition.energy') }}</text>
        <polygon :points="energy.polygon" class="energy-area" />
        <polyline :points="energy.line" fill="none" stroke="var(--element-5)" stroke-width="1.5" />
        <rect :x="LABEL_W" :y="energyTop" :width="plotWidth" :height="laneH" fill="transparent" cursor="pointer" @click="onRulerClick">
          <title>{{ t('composition.overview.goToMoment') }}</title>
        </rect>
      </g>

      <line
        v-if="transitionTime != null && transitionTime >= view.start && transitionTime < view.end"
        :x1="scale.x(transitionTime)" :x2="scale.x(transitionTime)" :y1="regionTop" :y2="height-8"
        stroke="var(--accent)" stroke-dasharray="3 3" pointer-events="none"
      />

      <!-- Significant events -->
      <g v-for="item in markedEvents" :key="item.event.id" class="event" :class="item.event.significance" tabindex="-1" @click="emit('selectEvent', item.event.id)">
        <line :x1="item.x" :x2="item.x" :y1="lanesTop - 4" :y2="height - 8" />
        <circle :cx="item.x" :cy="lanesTop - 5" r="3.5" />
        <title>{{ item.event.title }}</title>
      </g>

      <rect v-if="frameRect" :x="frameRect.x" :y="regionTop - 2" :width="frameRect.w" :height="height - regionTop - 4" rx="8" class="frame" />
      <g v-for="(cue, index) in cues" :key="`c${index}`">
        <rect v-if="cue.time >= view.start && cue.time <= view.end" :x="scale.x(cue.time) - 2" :y="height - 7" width="4" height="7" rx="1" :class="['cue', { active: cue.active, selected: cue.selected }]" />
      </g>
    </svg>
    <MapPlayhead :scale="scale" :top="RULER_H" :height="height - RULER_H" />
  </div>
</template>

<style scoped lang="scss">
.map { position: relative; user-select: none; }
svg { display: block; overflow: visible; }
text { fill: var(--text-2); font-size: var(--text-small); }
.tick { fill: var(--text-3); font-size: var(--text-micro); }
.axis-name { fill: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.ruler { cursor: pointer; }
.grid { stroke: var(--grid); stroke-width: 1; opacity: .4; pointer-events: none; }
.boundary { stroke: var(--text-3); stroke-opacity: .45; stroke-dasharray: 4 5; pointer-events: none; }
.contour { stroke: white; stroke-width: 3; opacity: .85; pointer-events: none; }
.region { cursor: pointer; outline: none; }
.region-box { fill: color-mix(in srgb,var(--text) 7%,var(--ws)); stroke: none; transition: fill var(--motion-fast); &.selected { fill: var(--region-band-selected); stroke: var(--accent); } }
.region:hover .region-box { stroke: var(--border-strong); }
.region:focus-visible .region-box { stroke: var(--focus); stroke-width: 2; }
.region-letter { fill: var(--text); font-weight: 600; font-size: var(--text-panel); }
.region-name { fill: var(--text-2); font-style: italic; }
.region-note { fill: var(--text-3); font-size: var(--text-micro); }
.chord { fill: var(--panel-2); stroke: var(--border); }
.chord-label { fill: var(--text-2); font-size: var(--text-micro); }
.lane-bg { fill: var(--lane); }
.lane-label { cursor: pointer; outline: none; }
.label-hit { fill: transparent; &.selected { fill: var(--accent-soft); } }
.lane-label:hover .label-hit { fill: var(--raised); }
.lane-label:focus-visible .label-hit { stroke: var(--focus); stroke-width: 2; }
.lane-name { fill: var(--text); font-size: 14px; font-weight: 500; &.strong { font-weight: 600; } }
.lane-sub { fill: var(--text-3); font-size: var(--text-micro); }
.block { fill-opacity: 0.9; stroke-width: 1; cursor: pointer; transition: fill-opacity var(--motion-fast);
  &:hover { fill-opacity: 1; }
  &.hypothesis { fill-opacity: 0.55; stroke-dasharray: 4 3; }
  &.selected { stroke: var(--text); stroke-width: 2; }
}
.density { fill: var(--ws); pointer-events: none; }
.register { fill: none; stroke: var(--text); stroke-width: 1.5; stroke-opacity: 0.75; pointer-events: none; }
.idea-mark { pointer-events: none;
  rect { fill: var(--raised); stroke: var(--border-strong); &.variant, &.rhythmic-variant, &.transposition { stroke-dasharray: 2 2; } }
  text { fill: var(--text); font-size: 9px; font-weight: 600; }
}
.energy-area { fill: var(--element-5); fill-opacity: 0.45; }
.silence { fill: var(--text); fill-opacity: 0.06; }
.event { cursor: pointer;
  line { stroke: var(--text-3); stroke-dasharray: 2 3; }
  circle { fill: var(--text-2); }
  &.minor circle { fill: var(--text-3); }
}
.frame { fill: none; stroke: var(--accent); stroke-width: 2; pointer-events: none; }
.cue { fill: var(--text-3); &.active { fill: var(--accent); } &.selected { fill: var(--text); } }
</style>
