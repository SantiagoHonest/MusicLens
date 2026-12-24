<script setup lang="ts">
/** Which span the view reads: the whole piece or one region. It is the shared region selection, not a local one. */
import { useI18n } from 'vue-i18n'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { regionLetter } from '@/composition/labels'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()
</script>

<template>
  <div class="span-picker" role="radiogroup" :aria-label="t('voices.span')">
    <button role="radio" :aria-checked="!exploration.regionId" class="toggle" @click="exploration.selectRegion(null)">{{ t('composition.crumbs.piece') }}</button>
    <button
      v-for="r in composition.regions" :key="r.id" role="radio" class="toggle" :aria-checked="exploration.regionId === r.id"
      :title="r.name ?? undefined" @click="exploration.selectRegion(r.id)"
    >
      {{ regionLetter(r) || '·' }}
    </button>
  </div>
</template>

<style scoped lang="scss">
.span-picker { display: flex; flex-wrap: wrap; gap: var(--space-1); }
.toggle { padding: 3px 10px; border: 1px solid var(--border); border-radius: 999px; background: none; color: var(--text-3); font-size: var(--text-small); cursor: pointer;
  &[aria-checked='true'] { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
  &:focus-visible { outline: 2px solid var(--focus); outline-offset: 1px; } }
</style>
