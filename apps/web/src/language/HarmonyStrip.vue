<script setup lang="ts">
/** Harmony blocks along the span. Unknown stretches (N) stay visible and empty: they are never filled in. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { HarmonyBlock, Span } from '@/composition/types'
import PlaybackActions from '@/composition/PlaybackActions.vue'
import { prettyChord } from '@/utils/music'
import { formatRange } from '@/utils/time'

const props = defineProps<{ blocks: HarmonyBlock[]; span: Span }>()

const { t } = useI18n()

const picked = ref<number | null>(null)

const length = computed(() => Math.max(props.span.end - props.span.start, 1e-6))
const items = computed(() => props.blocks.map((block, index) => ({
  ...block, index,
  left: ((Math.max(block.start, props.span.start) - props.span.start) / length.value) * 100,
  width: ((Math.min(block.end, props.span.end) - Math.max(block.start, props.span.start)) / length.value) * 100,
  label: block.unknown ? t('language.unknownChord') : prettyChord(block.label),
})))
const unknownShare = computed(() => props.blocks.filter((b) => b.unknown).reduce((sum, b) => sum + b.end - b.start, 0) / length.value)
const selected = computed(() => (picked.value === null ? null : items.value[picked.value] ?? null))
</script>

<template>
  <div class="harmony">
    <div class="strip" role="list" :aria-label="t('language.harmonyTitle')">
      <button
        v-for="item in items" :key="item.index" role="listitem" class="block" :class="{ unknown: item.unknown, picked: picked === item.index }"
        :style="{ left: `${item.left}%`, width: `${item.width}%` }" :title="`${item.label} · ${formatRange(item)}`"
        :aria-label="`${item.label} ${formatRange(item)}`" @click="picked = item.index"
      >
        <span v-if="item.width > 3">{{ item.label }}</span>
      </button>
    </div>
    <p class="meta">{{ t('language.harmonySummary', { blocks: blocks.filter((b) => !b.unknown).length, unknown: Math.round(unknownShare * 100) }) }}</p>
    <div v-if="selected" class="picked-block">
      <strong>{{ selected.label }}</strong>
      <span v-if="selected.chords > 1" class="meta">{{ t('language.joined', { count: selected.chords }) }}</span>
      <PlaybackActions :span="selected" :label="selected.label" />
    </div>
  </div>
</template>

<style scoped lang="scss">
.harmony { display: grid; gap: var(--space-2); p { margin: 0; } }
.strip { position: relative; height: 34px; border-radius: var(--radius-m); background: var(--lane); overflow: hidden; }
.block { position: absolute; top: 3px; bottom: 3px; padding: 0 3px; overflow: hidden; border: 1px solid var(--border); border-radius: 3px;
  background: var(--panel-2); color: var(--text-2); font-size: var(--text-micro); white-space: nowrap; cursor: pointer;
  &.unknown { background: repeating-linear-gradient(45deg, transparent 0 4px, var(--unknown-hatch) 4px 6px); color: var(--text-3); border-style: dashed; }
  &.picked { border-color: var(--accent); color: var(--text); }
  &:focus-visible { outline: 2px solid var(--focus); } }
.picked-block { display: grid; gap: var(--space-1); }
</style>
