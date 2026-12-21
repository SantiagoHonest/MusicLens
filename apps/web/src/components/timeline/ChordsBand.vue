<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Chord } from '@/api/types'
import { useWorkspaceStore } from '@/stores/workspace'
import { prettyChord } from '@/utils/music'
import { formatRange } from '@/utils/time'

const props = defineProps<{ chords: Chord[] }>()
const emit = defineEmits<{ pick: [chord: Chord] }>()
const workspace = useWorkspaceStore()
const { t } = useI18n()

// Only the chords in view become DOM nodes.
const visible = computed(() =>
  props.chords
    .filter((chord) => chord.end > workspace.viewStart && chord.start < workspace.viewEnd)
    .map((chord) => {
      const left = workspace.timeToX(chord.start)
      return { chord, left, width: workspace.timeToX(chord.end) - left, label: prettyChord(chord.label) }
    }),
)
</script>

<template>
  <div class="band" role="list" :aria-label="t('workspace.chords')">
    <button
      v-for="item in visible" :key="item.chord.id" role="listitem" class="chord"
      data-help="control.chords" :data-ctx-start="item.chord.start" :data-ctx-end="item.chord.end" :data-ctx-label="item.label"
      :class="{ none: item.chord.label === 'N', selected: workspace.selectedChordId === item.chord.id, corrected: item.chord.corrected }"
      :style="{ transform: `translateX(${item.left}px)`, width: `${Math.max(item.width - 1, 1)}px` }"
      :title="`${item.label} · ${formatRange(item.chord)}${item.chord.score != null ? ` · ${t('harmony.score', { score: item.chord.score.toFixed(2) })}` : ''}`"
      :aria-label="`${t('harmony.current')} ${item.label}, ${formatRange(item.chord)}`"
      @click="emit('pick', item.chord)"
    >
      <span v-if="item.width > item.label.length * 9 + 14">{{ item.label }}</span>
    </button>
  </div>
</template>

<style scoped lang="scss">
.band {
  position: relative;
  height: 26px;
  overflow: hidden;
  border-bottom: 1px solid var(--border);
}

.chord {
  position: absolute;
  top: 0;
  left: 0;
  height: 25px;
  padding: 0 5px;
  overflow: hidden;
  border: 0;
  border-left: 1px solid var(--grid-strong);
  background: transparent;
  color: var(--text);
  font: 600 13px var(--font-music);
  text-align: left;
  white-space: nowrap;
  cursor: pointer;

  &:hover {
    background: var(--panel);
  }

  &.none {
    color: var(--text-2);
    font-weight: 400;
  }

  &.selected {
    background: var(--accent-soft);
    color: var(--accent);
  }

  &.corrected span::after {
    color: var(--accent);
    content: ' •';
  }
}
</style>
