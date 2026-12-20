<script setup lang="ts">
/** A compact line chart over time. Gaps (null) break the line instead of inventing values. */
import { computed } from 'vue'
import { formatTime } from '@/utils/time'

const props = defineProps<{ label: string; unit: string; values: (number | null)[]; start: number; step: number; color?: string; height?: number }>()

const WIDTH = 600
const chartHeight = computed(() => props.height ?? 64)
const finite = computed(() => props.values.filter((value): value is number => value != null))
const low = computed(() => (finite.value.length ? Math.min(...finite.value) : 0))
const high = computed(() => (finite.value.length ? Math.max(...finite.value) : 1))
const path = computed(() => {
  const span = high.value - low.value || 1
  const stepX = WIDTH / Math.max(1, props.values.length - 1)
  let drawing = false
  return props.values.map((value, index) => {
    if (value == null) {
      drawing = false
      return ''
    }
    const command = drawing ? 'L' : 'M'
    drawing = true
    const y = 4 + (chartHeight.value - 8) * (1 - (value - low.value) / span)
    return `${command}${(index * stepX).toFixed(1)},${y.toFixed(1)}`
  }).join('')
})
const end = computed(() => props.start + props.values.length * props.step)
const format = (value: number) => (Math.abs(value) >= 100 ? Math.round(value).toString() : value.toFixed(1))
</script>

<template>
  <figure class="chart">
    <figcaption>
      <span>{{ label }}</span>
      <span class="meta num">{{ finite.length ? `${format(low)}–${format(high)} ${unit}` : '—' }}</span>
    </figcaption>
    <svg :viewBox="`0 0 ${WIDTH} ${chartHeight}`" preserveAspectRatio="none" :height="chartHeight" role="img" :aria-label="`${label}, ${formatTime(start)}–${formatTime(end)}`">
      <line x1="0" :y1="chartHeight - 0.5" :x2="WIDTH" :y2="chartHeight - 0.5" class="axis" />
      <path :d="path" :style="{ stroke: color ?? 'var(--accent)' }" vector-effect="non-scaling-stroke" />
    </svg>
  </figure>
</template>

<style scoped lang="scss">
.chart {
  margin: 0;
}

figcaption {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
}

svg {
  display: block;
  width: 100%;
  overflow: visible;
}

path {
  fill: none;
  stroke-width: 1.5;
  stroke-linejoin: round;
}

.axis {
  stroke: var(--border);
  vector-effect: non-scaling-stroke;
}
</style>
