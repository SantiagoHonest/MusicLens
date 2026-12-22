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

import { useSongStore } from '@/stores/song'

const song = useSongStore()
const HEIGHT = 84

const props = defineProps<{ cues: ListeningCue[]; duration: number; position: number; activeId: string | null; browsingId: string | null; spoilers: boolean }>()
const emit = defineEmits<{ browse: [cue: ListeningCue]; jump: [cue: ListeningCue] }>()
const { t } = useI18n()
const host = ref<HTMLElement>()
const width = useWidth(host)

const scale = computed(() => (time: number) => (time / Math.max(props.duration, 1)) * width.value)

// Aggregate the original recording's min/max pairs. No waveform for MIDI-only songs.
const waveform = computed(() => {
  const count = Math.floor(width.value / 6)
  const audio = song.peaks.get('original')
  if (!audio || !count) return ''
  const level = audio.levels.filter(l => l.data.length >= count * 2).at(-1) ?? audio.levels[0]
  if (!level) return ''
  const step = props.duration * audio.sampleRate / level.samplesPerPeak / count
  return Array.from({ length: count }, (_, i) => {
    let peak = 0
    for (let j = Math.floor(i * step); j < Math.ceil((i + 1) * step); j++) {
      peak = Math.max(peak, Math.abs(level.data[2*j] ?? 0), Math.abs(level.data[2*j+1] ?? 0))
    }
    const half = peak / 127 * 30
    return peak ? `M${i * 6 + 3} ${36 - half}v${2 * half}` : ''
  }).join(' ')
})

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
      <svg v-if="waveform" :width="width" height="72" class="wave">
        <path :d="waveform" stroke="var(--text-3)" opacity=".55" />
        <svg :width="scale(position)" height="72" overflow="hidden">
          <path :d="waveform" stroke="var(--accent)" />
        </svg>
      </svg>
      <g v-for="cue in cues" :key="cue.id" class="cue" :class="[cue.kind, { active: cue.id === activeId, browsing: cue.id === browsingId, off: !cue.enabled }]" @click="emit('browse', cue)" @dblclick="emit('jump', cue)">
        <line :x1="scale(cue.perceive.start)" :x2="scale(cue.perceive.start)" y1="2" y2="72" stroke="var(--accent)" stroke-dasharray="3 3" />
        <circle :cx="scale(cue.perceive.start)" cy="71" r="5" fill="var(--accent)" />
        <title>{{ label(cue) }}</title>
        <rect v-if="cue.anticipate" :x="span(cue.anticipate).x" y="68" :width="span(cue.anticipate).w" height="10" class="prep" />
        <rect :x="span(cue.phenomenon).x" y="66" :width="span(cue.phenomenon).w" height="14" rx="3" class="body" />
      </g>
      <line :x1="scale(position)" :x2="scale(position)" y1="0" :y2="HEIGHT" class="playhead" />
    </svg>
  </div>
</template>

<style scoped lang="scss">
.lane { width: 100%; }
.wave { stroke-width: 4; stroke-linecap: round; pointer-events: none; }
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
