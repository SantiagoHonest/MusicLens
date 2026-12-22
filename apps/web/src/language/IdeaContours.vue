<script setup lang="ts">
/**
 * Contours of every appearance of one idea, drawn from the notes actually transcribed there, aligned at their start.
 * The reference is solid; appearances that keep the exact shape are solid too, variants are dashed.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { LanguageData } from '@/composition/types'
import { useWidth } from '@/studio/useLab'
import { pitchName } from '@/utils/music'

const props = defineProps<{ idea: LanguageData['ideas'][number]; picked: number }>()
const emit = defineEmits<{ pick: [index: number] }>()

const { t } = useI18n()

const H = 160
const LEFT = 34

const host = ref<HTMLElement>()
const width = useWidth(host)

const withNotes = computed(() => props.idea.appearances.map((a, index) => ({ ...a, index })).filter((a) => a.notes.length > 1))
const longest = computed(() => Math.max(...withNotes.value.map((a) => a.notes.at(-1)!.end - a.notes[0]!.start), 0.5))
const low = computed(() => Math.min(...withNotes.value.flatMap((a) => a.notes.map((n) => n.pitch)), 60) - 1)
const high = computed(() => Math.max(...withNotes.value.flatMap((a) => a.notes.map((n) => n.pitch)), 72) + 1)
const x = (seconds: number) => LEFT + (seconds / longest.value) * (width.value - LEFT - 8)
const y = (pitch: number) => 6 + ((high.value - pitch) / (high.value - low.value)) * (H - 12)
const lines = computed(() => withNotes.value.map((a) => ({
  index: a.index, keeps: a.keepsShape || a.kind === 'reference',
  points: a.notes.map((n) => `${x(n.start - a.notes[0]!.start).toFixed(1)},${y(n.pitch).toFixed(1)}`).join(' '),
})))
</script>

<template>
  <div ref="host" class="contours">
    <svg v-if="lines.length && width" :width="width" :height="H" role="img" :aria-label="t('language.contoursLabel', { count: lines.length })">
      <text x="0" :y="y(high - 1) + 4" class="axis">{{ pitchName(high - 1) }}</text>
      <text x="0" :y="y(low + 1) + 4" class="axis">{{ pitchName(low + 1) }}</text>
      <polyline
        v-for="line in lines" :key="line.index" :points="line.points" class="line"
        :class="{ variant: !line.keeps, picked: line.index === picked }" @click="emit('pick', line.index)"
      />
    </svg>
    <p v-else class="meta">{{ t('language.noContours') }}</p>
  </div>
</template>

<style scoped lang="scss">
.contours { min-width: 0; }
.axis { fill: var(--text-3); font-size: var(--text-micro); }
.line { fill: none; stroke: var(--text-3); stroke-width: 1.5; cursor: pointer;
  &.variant { stroke-dasharray: 4 3; }
  &.picked { stroke: var(--accent); stroke-width: 3; } }
</style>
