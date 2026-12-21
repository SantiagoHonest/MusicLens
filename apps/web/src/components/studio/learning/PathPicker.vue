<script setup lang="ts">
/**
 * Where guided learning starts: the complete tour and the 10-minute session first, then the thematic paths
 * (A–J, and N1–N10 for SynthMate projects) to go deeper into one subject. Unfinished sessions can be resumed.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { LearningPath, LearningSessionRecord } from '@/studio/types'

const props = defineProps<{ paths: LearningPath[]; sessions: LearningSessionRecord[]; native: boolean }>()
const emit = defineEmits<{ start: [pathId: string]; resume: [record: LearningSessionRecord] }>()
const { t } = useI18n()

const featured = computed(() => props.paths.filter((path) => path.kind === 'tour' || path.kind === 'short'))
const thematic = computed(() =>
  props.paths.filter((path) => (path.kind ?? 'path') === 'path' && (path.requires !== 'native' || props.native)),
)
const unfinished = computed(() => props.sessions.filter((item) => item.status === 'active'))
</script>

<template>
  <div class="picker">
    <div v-if="unfinished.length" class="resume">
      <span class="label">{{ t('studio.learning.resume') }}</span>
      <button v-for="item in unfinished" :key="item.id" class="btn quiet small" @click="emit('resume', item)">
        {{ item.title }} · {{ item.current + 1 }}/{{ item.steps.length }}
      </button>
    </div>

    <button v-for="path in featured" :key="path.id" class="featured" :data-path="path.id" @click="emit('start', path.id)">
      <span class="letter">{{ path.letter }}</span>
      <span class="text">
        <strong>{{ path.title }}</strong>
        <span class="meta">{{ path.objective }}</span>
        <span class="meta">{{ t('learning.stops', { n: path.steps.length, minutes: path.minutes ?? '—' }) }}</span>
      </span>
    </button>

    <span class="label">{{ t('learning.thematic') }}</span>
    <button v-for="path in thematic" :key="path.id" class="path" @click="emit('start', path.id)">
      <span class="letter small">{{ path.letter }}</span>
      <span class="text"><strong>{{ path.title }}</strong><span class="meta">{{ path.objective }}</span></span>
    </button>
  </div>
</template>

<style scoped lang="scss">
.picker { display: grid; gap: var(--space-2); }
.resume { display: grid; gap: 4px; justify-items: start; }
.featured, .path {
  display: flex; gap: var(--space-2); align-items: flex-start; padding: var(--space-2); border: 1px solid var(--border);
  border-radius: var(--radius-m); background: var(--panel-2); text-align: left; cursor: pointer;
  &:hover { border-color: var(--border-strong); }
}
.featured { border-color: var(--accent); }
.text { display: grid; gap: 2px; }
.letter {
  display: grid; place-items: center; min-width: 28px; height: 28px; flex: none; padding: 0 4px; border-radius: var(--radius-s);
  background: var(--accent-soft); color: var(--accent); font-weight: 700;
  &.small { min-width: 22px; height: 22px; }
}
</style>
