<script setup lang="ts">
/** Register of each element in the span: p10–p90 bar, median tick, faint full range. Rows select the element. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MusicalElement, VerticalElement } from '@/composition/types'
import { useExplorationStore } from '@/stores/exploration'
import { useWidth } from '@/studio/useLab'
import { pitchName } from '@/utils/music'

const props = defineProps<{ rows: VerticalElement[]; elementOf: (id: string) => MusicalElement | null }>()

const exploration = useExplorationStore()
const { t } = useI18n()

const LABEL_W = 280
const ROW_H = 30

const host = ref<HTMLElement>()
const width = useWidth(host)

const measured = computed(() => props.rows.filter((r) => r.register && props.elementOf(r.element)))
const low = computed(() => Math.min(...measured.value.map((r) => r.register!.min), 48) - 2)
const high = computed(() => Math.max(...measured.value.map((r) => r.register!.max), 72) + 2)
const plot = computed(() => Math.max(120, width.value - LABEL_W - 12))
const x = (pitch: number) => LABEL_W + ((pitch - low.value) / (high.value - low.value)) * plot.value
const octaves = computed(() => {
  const list: number[] = []
  for (let p = Math.ceil(low.value / 12) * 12; p <= high.value; p += 12) list.push(p)
  return list
})
const height = computed(() => measured.value.length * ROW_H + 24)
</script>

<template>
  <div ref="host" class="register-chart">
    <svg v-if="measured.length && width" :width="width" :height="height" role="list" :aria-label="t('voices.registerTitle')">
      <g v-for="p in octaves" :key="p">
        <line :x1="x(p)" :x2="x(p)" y1="0" :y2="height - 18" class="octave" />
        <text :x="x(p)" :y="height - 4" text-anchor="middle" class="axis">{{ pitchName(p) }}</text>
      </g>
      <g
        v-for="(row, index) in measured" :key="row.element" role="listitem" tabindex="0" class="row"
        :aria-label="`${elementOf(row.element)!.name}: ${pitchName(row.register!.low)}–${pitchName(row.register!.high)}`"
        :opacity="exploration.elementId && exploration.elementId !== row.element ? 0.35 : 1"
        @click="exploration.selectElement(row.element)" @keydown.enter="exploration.selectElement(row.element)"
      >
        <text x="0" :y="index * ROW_H + 19" class="name">{{ elementOf(row.element)!.name }}</text>
        <line :x1="x(row.register!.min)" :x2="x(row.register!.max)" :y1="index * ROW_H + 15" :y2="index * ROW_H + 15" class="range" :stroke="`var(--element-${elementOf(row.element)!.colorIndex})`" />
        <rect
          :x="x(row.register!.low)" :y="index * ROW_H + 7" :width="Math.max(3, x(row.register!.high) - x(row.register!.low))" height="16" rx="4"
          :fill="`var(--element-${elementOf(row.element)!.colorIndex})`" class="bar"
        />
        <line :x1="x(row.register!.median)" :x2="x(row.register!.median)" :y1="index * ROW_H + 4" :y2="index * ROW_H + 26" class="median" />
      </g>
    </svg>
    <p v-else class="meta">{{ t('voices.noRegister') }}</p>
  </div>
</template>

<style scoped lang="scss">
.register-chart { min-width: 0; }
.octave { stroke: var(--grid); }
.axis { fill: var(--text-3); font-size: var(--text-micro); }
.name { fill: var(--text); font-size: var(--text-small); }
.row { cursor: pointer; outline: none; &:focus-visible .bar { stroke: var(--focus); stroke-width: 2; } }
.range { stroke-width: 2; stroke-opacity: 0.45; }
.bar { fill-opacity: 0.85; }
.median { stroke: var(--text); stroke-width: 2; }
</style>
