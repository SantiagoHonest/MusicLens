<script setup lang="ts">
/**
 * Listening actions for whatever is selected: in context, isolated (only with real audio) or reconstructed, once or
 * in a loop. Sources that do not exist are shown disabled with the reason, never replaced by something else.
 */
import { Headphones, Repeat } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MusicalElement, Span } from './types'
import { usePlaybackFocus, type FocusSource } from '@/composables/usePlaybackFocus'
import { formatRange } from '@/utils/time'

const props = withDefaults(defineProps<{ span: Span; label: string; elements?: MusicalElement[] }>(), { elements: () => [] })

const { t } = useI18n()
const focus = usePlaybackFocus()

const choice = ref<FocusSource | null>(null)

const sources = computed(() => (props.elements.length ? focus.options(props.elements) : focus.options([]).slice(0, 1)))
const source = computed<FocusSource>(() => {
  const picked = sources.value.find((option) => option.source === choice.value && option.available)
  return picked?.source ?? (props.elements.length ? focus.bestSource(props.elements) : 'context')
})
const detail = computed(() => sources.value.find((option) => option.source === source.value)?.detail ?? '')

function play(loop: boolean): void {
  void focus.listen(props.span, { elements: props.elements, source: source.value, loop, label: props.label })
}
</script>

<template>
  <div class="playback" role="group" :aria-label="t('focus.title')">
    <div v-if="sources.length > 1" class="segmented" role="radiogroup" :aria-label="t('focus.source')">
      <button
        v-for="option in sources" :key="option.source" role="radio" :aria-checked="source === option.source"
        :disabled="!option.available" :title="option.detail" @click="choice = option.source"
      >
        {{ t(`focus.sources.${option.source}`) }}
      </button>
    </div>
    <div class="row">
      <button class="btn small" data-testid="listen-once" @click="play(false)"><Headphones :size="14" /> {{ t('focus.once') }}</button>
      <button class="btn quiet small" @click="play(true)"><Repeat :size="14" /> {{ t('focus.loop') }}</button>
      <span class="meta num">{{ formatRange(span) }}</span>
    </div>
    <p class="meta detail">{{ detail }}</p>
  </div>
</template>

<style scoped lang="scss">
.playback { display: grid; gap: var(--space-2); }
.row { display: flex; align-items: center; gap: var(--space-2); flex-wrap: wrap; }
.detail { margin: 0; }
</style>
