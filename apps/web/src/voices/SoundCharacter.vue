<script setup lang="ts">
/**
 * Sound character of one source in two regions. The source is always named: the element's own track or stem when
 * it has one, otherwise the mix, and the result says when a span is too quiet to compare.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { SoundComparisonData } from '@/composition/types'
import { usePlaybackFocus } from '@/composables/usePlaybackFocus'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { useAnalysis } from '@/studio/useAnalysis'
import { formatRange } from '@/utils/time'
import { regionLetter } from '@/composition/labels'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const focus = usePlaybackFocus()
const { t } = useI18n()

const regionA = ref<string>('')
const regionB = ref<string>('')
const elementId = ref<string>('')

const regionLabel = (id: string) => {
  const r = composition.region(id)
  return r ? `${regionLetter(r)} ${formatRange(r)}`.trim() : ''
}
const a = computed(() => composition.region(regionA.value))
const b = computed(() => composition.region(regionB.value))
const element = computed(() => composition.element(elementId.value))
const params = computed(() => (a.value && b.value && a.value.id !== b.value.id
  ? { aStart: a.value.start, aEnd: a.value.end, bStart: b.value.start, bEnd: b.value.end, element: elementId.value || undefined }
  : {}))
const ready = computed(() => 'aStart' in params.value)
const { data, loading, error, limitations } = useAnalysis<SoundComparisonData>('composition-sound', params, ready)
const result = computed(() => (ready.value ? data.value : null))

function listen(): void {
  if (!a.value || !b.value) return
  void focus.compare(a.value, b.value, [regionLabel(a.value.id), regionLabel(b.value.id)], element.value ? [element.value] : [])
}

// Defaults follow the shared selection: compared regions, or the selected one and the first, and the selected element.
watch(() => [exploration.compare, exploration.regionId, exploration.elementId, composition.regions.length], () => {
  const regions = composition.regions
  if (exploration.compare) [regionA.value, regionB.value] = exploration.compare
  else if (!regionA.value && regions.length > 1) {
    regionA.value = regions[0]!.id
    regionB.value = exploration.regionId && exploration.regionId !== regions[0]!.id ? exploration.regionId : regions.at(-1)!.id
  }
  if (exploration.elementId) elementId.value = exploration.elementId
}, { immediate: true })
</script>

<template>
  <section class="sound" :aria-label="t('voices.soundTitle')">
    <div class="controls">
      <label>{{ t('voices.source') }}
        <select v-model="elementId" class="input small">
          <option value="">{{ t('voices.mix') }}</option>
          <option v-for="e in composition.visibleElements" :key="e.id" :value="e.id">{{ e.name }}</option>
        </select>
      </label>
      <label>A <select v-model="regionA" class="input small"><option v-for="r in composition.regions" :key="r.id" :value="r.id">{{ regionLabel(r.id) }}</option></select></label>
      <label>B <select v-model="regionB" class="input small"><option v-for="r in composition.regions" :key="r.id" :value="r.id">{{ regionLabel(r.id) }}</option></select></label>
      <button class="btn small" :disabled="!ready" @click="listen">{{ t('composition.listenAB') }}</button>
    </div>
    <p v-if="!ready" class="meta">{{ t('voices.pickTwo') }}</p>
    <p v-else-if="loading" class="meta">{{ t('common.loading') }}</p>
    <p v-else-if="error" class="notice error">{{ error }}</p>
    <template v-else-if="result">
      <p class="chip">{{ t(`voices.sources.${result.source}`) }}</p>
      <p :class="['verdict', result.status]">{{ result.verdict }}</p>
      <table class="table">
        <thead>
          <tr><th /><th>A</th><th>B</th></tr>
        </thead>
        <tbody>
          <tr v-for="key in ['centroidHz', 'rmsDb', 'sideToMidDb', 'flatness']" :key="key">
            <td>{{ t(`voices.descriptors.${key}`) }}</td>
            <td class="num">{{ result.measurements.a[key] ?? '—' }}</td><td class="num">{{ result.measurements.b[key] ?? '—' }}</td>
          </tr>
        </tbody>
      </table>
      <ul class="plain"><li v-for="item in limitations" :key="item" class="meta">{{ item }}</li></ul>
    </template>
  </section>
</template>

<style scoped lang="scss">
.sound { display: grid; gap: var(--space-2); }
.controls { display: flex; flex-wrap: wrap; align-items: end; gap: var(--space-2); label { display: grid; gap: 2px; color: var(--text-3); font-size: var(--text-small); } }
.verdict { margin: 0; &.undetermined { color: var(--warning); } }
.chip { justify-self: start; margin: 0; }
.table { border-collapse: collapse; td, th { padding: 3px 8px; border-bottom: 1px solid var(--border); text-align: left; } th { color: var(--text-3); font-weight: 500; } }
.plain { display: grid; gap: 2px; margin: 0; padding: 0; list-style: none; }
.meta { margin: 0; }
</style>
