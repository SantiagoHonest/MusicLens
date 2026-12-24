<script setup lang="ts">
/** Element-by-element result of comparing two regions, grouped by what happens to each element. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CompareStatus, CompositionalRegion, MusicalElement, RegionComparisonData } from './types'
import { useAnalysis } from '@/studio/useAnalysis'

const props = defineProps<{ a: CompositionalRegion; b: CompositionalRegion; elementsOf: (ids: string[]) => MusicalElement[] }>()

const { t } = useI18n()

const ORDER: CompareStatus[] = ['stays', 'transforms', 'appears', 'returns', 'disappears', 'undetermined']

const params = computed(() => ({ aStart: props.a.start, aEnd: props.a.end, bStart: props.b.start, bEnd: props.b.end }))
const { data, loading, error, limitations } = useAnalysis<RegionComparisonData>('composition-compare', params)

const groups = computed(() => ORDER.map((status) => ({
  status,
  rows: (data.value?.elements ?? []).filter((row) => row.status === status)
    .map((row) => ({ ...row, element: props.elementsOf([row.element])[0] }))
    .filter((row) => row.element),
})).filter((group) => group.rows.length))

const energyText = computed(() => {
  const energy = data.value?.energy
  if (!energy || energy.a === null || energy.b === null) return null
  const delta = Math.round((energy.b - energy.a) * 100)
  return t('composition.compare.energy', { delta: `${delta > 0 ? '+' : ''}${delta}` })
})
</script>

<template>
  <div class="comparison" aria-live="polite">
    <p v-if="loading" class="meta">{{ t('common.loading') }}</p>
    <p v-else-if="error" class="notice error">{{ error }}</p>
    <template v-else-if="data">
      <div v-for="group in groups" :key="group.status" class="group">
        <h4 class="label">{{ t(`composition.compare.${group.status}`) }}</h4>
        <ul>
          <li v-for="row in group.rows" :key="row.element!.id">
            <span class="swatch" :style="{ background: `var(--element-${row.element!.colorIndex})` }" />
            <span>{{ row.element!.name }}</span>
            <span v-if="row.changes.length" class="meta">{{ row.changes.map((c) => c.text).join(' · ') }}</span>
            <span v-else-if="row.reason" class="meta">{{ row.reason }}</span>
            <span v-else-if="row.status === 'stays'" class="meta">{{ t('composition.compare.staysDetail') }}</span>
          </li>
        </ul>
      </div>
      <p v-if="!groups.length" class="meta">{{ t('composition.compare.nothing') }}</p>
      <p v-if="energyText" class="meta">{{ energyText }}</p>
      <details v-if="limitations.length" class="limits">
        <summary>{{ t('composition.compare.limits') }}</summary>
        <ul><li v-for="item in limitations" :key="item" class="meta">{{ item }}</li></ul>
      </details>
    </template>
  </div>
</template>

<style scoped lang="scss">
.comparison { display: grid; gap: var(--space-2); }
.group ul, .limits ul { display: grid; gap: var(--space-1); margin: 0; padding: 0; list-style: none; }
.group li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; }
.label { margin: 0 0 var(--space-1); color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.swatch { width: 9px; height: 9px; border-radius: 2px; }
.meta { margin: 0; }
.limits summary { cursor: pointer; color: var(--text-3); }
</style>
