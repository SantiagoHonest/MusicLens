<script setup lang="ts">
/**
 * The script over the whole song: each cue's phenomenon, its preparation (lighter) and the playhead. A click
 * consults a cue without moving the playhead; a double click places the playhead at its preparation.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ListeningCue } from '@/studio/attention'
import { useWidth } from '@/studio/useLab'
import { formatTime } from '@/utils/time'

const HEIGHT = 34

const props = defineProps<{ cues: ListeningCue[]; duration: number; position: number; activeId: string | null; browsingId: string | null; spoilers: boolean }>()
const emit = defineEmits<{ browse: [cue: ListeningCue]; jump: [cue: ListeningCue] }>()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)

const scale = computed(() => (time: number) => (time / Math.max(props.duration, 1)) * width.value)

function span(window: { start: number; end: number }): { x: number; w: number } {
  const x = scale.value(window.start)
  return { x, w: Math.max(3, scale.value(window.end) - x) }
}

function label(cue: ListeningCue): string {
  return props.spoilers ? `${formatTime(cue.perceive.start)} · ${cue.title}` : `${formatTime(cue.perceive.start)} · ${t('companion.hiddenTitle')}`
}
</script>

<template>
  <div ref="host" class="lane">
    <svg v-if="width" :width="width" :height="HEIGHT" role="img" :aria-label="t('companion.laneAria')">
      <rect x="0" y="0" :width="width" :height="HEIGHT" class="bg" />
      <g v-for="cue in cues" :key="cue.id" class="cue" :class="[cue.kind, { active: cue.id === activeId, browsing: cue.id === browsingId, off: !cue.enabled }]" @click="emit('browse', cue)" @dblclick="emit('jump', cue)">
        <title>{{ label(cue) }}</title>
        <rect v-if="cue.anticipate" :x="span(cue.anticipate).x" y="10" :width="span(cue.anticipate).w" :height="HEIGHT - 20" class="prep" />
        <rect :x="span(cue.phenomenon).x" y="6" :width="span(cue.phenomenon).w" :height="HEIGHT - 12" rx="3" class="body" />
      </g>
      <line :x1="scale(position)" :x2="scale(position)" y1="0" :y2="HEIGHT" class="playhead" />
    </svg>
  </div>
</template>

<style scoped lang="scss">
.lane { width: 100%; }
.bg { fill: var(--panel-2); }
.cue { cursor: pointer; }
.body { fill: var(--accent-soft); stroke: var(--accent); stroke-width: 0.75; }
.prep { fill: var(--accent-soft); opacity: 0.45; }
.cue.gradual .body, .cue.form .body { fill: var(--panel-1); stroke-dasharray: 3 2; }
.cue.active .body { fill: var(--accent); }
.cue.browsing .body { stroke: var(--text); stroke-width: 2; }
.cue.off { opacity: 0.3; }
.playhead { stroke: var(--text); stroke-width: 1.5; pointer-events: none; }
</style>
