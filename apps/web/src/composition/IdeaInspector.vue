<script setup lang="ts">
/** An idea (level 3): its appearances in every element, with kind, and listening to each or comparing two. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { IdeaAppearance, MusicalElement, MusicalIdea } from './types'
import PlaybackActions from './PlaybackActions.vue'
import { usePlaybackFocus } from '@/composables/usePlaybackFocus'
import { useCompositionStore } from '@/stores/composition'
import { formatRange } from '@/utils/time'

const props = defineProps<{ idea: MusicalIdea }>()

const composition = useCompositionStore()
const focus = usePlaybackFocus()
const { t } = useI18n()

const picked = ref(0)

const rows = computed(() => props.idea.appearances.map((a, index) => ({ ...a, index, owner: composition.element(a.element) })))
const current = computed(() => rows.value[picked.value] ?? rows.value[0]!)
const elementsOf = (a: IdeaAppearance): MusicalElement[] => {
  const owner = composition.element(a.element)
  return owner ? [owner] : []
}
const intervals = computed(() => props.idea.intervals.map((i) => (i > 0 ? `+${i}` : String(i))).join(' '))

function compareWithReference(): void {
  const reference = rows.value[0]!
  // One source for both steps: the element itself when both appearances are in it, otherwise the mix.
  const shared = reference.element === current.value.element ? elementsOf(current.value) : []
  void focus.compare(reference, current.value, [`${props.idea.label} · 1`, `${props.idea.label} · ${current.value.index + 1}`], shared)
}
</script>

<template>
  <section class="inspector" :aria-label="idea.label">
    <h3 class="name">{{ idea.label }}</h3>
    <p class="meta">{{ t('composition.ideaShape', { intervals }) }}</p>
    <h4 class="label">{{ t('composition.appearances') }}</h4>
    <ol class="plain">
      <li v-for="row in rows" :key="row.index">
        <button class="link" :aria-pressed="picked === row.index" @click="picked = row.index">
          <span class="num">{{ formatRange(row) }}</span>
          <span>{{ row.owner?.name ?? '—' }}</span>
          <span class="meta">{{ t(`composition.ideaKinds.${row.kind}`) }}<template v-if="row.transposition"> ({{ row.transposition > 0 ? '+' : '' }}{{ row.transposition }})</template></span>
        </button>
      </li>
    </ol>
    <PlaybackActions :span="current" :elements="elementsOf(current)" :label="`${idea.label} · ${current.index + 1}`" />
    <button v-if="current.index > 0" class="btn quiet small" @click="compareWithReference">{{ t('composition.compareWithFirst') }}</button>
    <p class="meta">{{ t('composition.ideaDetectedBy', { list: [...new Set(idea.appearances.flatMap((a) => a.detectedBy))].join(', ') }) }}</p>
  </section>
</template>

<style scoped lang="scss">
.inspector { display: grid; gap: var(--space-2); }
.name { margin: 0; font-size: var(--text-panel); }
.meta { margin: 0; }
.label { margin: var(--space-2) 0 0; color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.plain { display: grid; gap: 2px; margin: 0; padding: 0; list-style: none; }
.link { display: flex; gap: var(--space-2); width: 100%; padding: 3px 6px; border: 1px solid transparent; border-radius: var(--radius-s);
  background: none; color: var(--text-2); text-align: left; cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); color: var(--text); } &:hover { background: var(--raised); } }
</style>
