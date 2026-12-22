<script setup lang="ts">
/** Twelve pitch classes under one weighting at a time: what is frequent is not always what is important. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { PitchClassViews, Weighting } from '@/composition/types'

const props = defineProps<{ views: PitchClassViews }>()

const { t } = useI18n()

const WEIGHTINGS: Weighting[] = ['count', 'duration', 'accent', 'phraseEnd']
const weighting = ref<Weighting>('duration')

const values = computed(() => props.views[weighting.value])
const max = computed(() => Math.max(...values.value, 0.001))
const ranked = computed(() => props.views.names.map((name, index) => ({ name, value: values.value[index] ?? 0 }))
  .sort((a, b) => b.value - a.value).slice(0, 3).map((item) => item.name))
const help = computed(() => (weighting.value === 'accent' ? t(`language.accentBasis.${props.views.accentBasis}`) : t(`language.weightingHelp.${weighting.value}`)))
</script>

<template>
  <div class="territory">
    <div class="segmented" role="radiogroup" :aria-label="t('language.weighting')">
      <button v-for="w in WEIGHTINGS" :key="w" role="radio" :aria-checked="weighting === w" @click="weighting = w">{{ t(`language.weightings.${w}`) }}</button>
    </div>
    <p class="meta">{{ help }}</p>
    <div class="bars" role="list">
      <div v-for="(name, index) in views.names" :key="name" class="bar-col" role="listitem" :aria-label="`${name}: ${Math.round((values[index] ?? 0) * 100)} %`">
        <span class="bar" :style="{ height: `${((values[index] ?? 0) / max) * 100}%` }" />
        <span class="name">{{ name }}</span>
      </div>
    </div>
    <p>{{ t('language.top', { list: ranked.join(', ') }) }} <span class="meta">{{ t('language.basedOn', { notes: views.notes, phrases: views.phrases }) }}</span></p>
  </div>
</template>

<style scoped lang="scss">
.territory { display: grid; gap: var(--space-2); p { margin: 0; } }
.segmented { justify-self: start; }
.bars { display: grid; grid-template-columns: repeat(12, 1fr); gap: 4px; height: 120px; align-items: end; }
.bar-col { display: grid; grid-template-rows: 1fr auto; height: 100%; align-items: end; justify-items: center; gap: 2px; }
.bar { width: 100%; min-height: 1px; border-radius: var(--radius-s) var(--radius-s) 0 0; background: var(--accent); }
.name { color: var(--text-3); font-size: var(--text-micro); }
</style>
