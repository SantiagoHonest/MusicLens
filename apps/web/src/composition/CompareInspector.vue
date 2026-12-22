<script setup lang="ts">
/**
 * Comparison of two regions. Presence (stays / appears / disappears) comes from the element map; whether a staying
 * element changed is measured by the `composition-compare` analyzer (see RegionComparison).
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CompositionalRegion, MusicalElement } from './types'
import RegionComparison from './RegionComparison.vue'
import { usePlaybackFocus } from '@/composables/usePlaybackFocus'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { formatRange } from '@/utils/time'

const props = defineProps<{ a: CompositionalRegion; b: CompositionalRegion }>()

const composition = useCompositionStore()
const exploration = useExplorationStore()
const focus = usePlaybackFocus()
const { t } = useI18n()

const name = (r: CompositionalRegion) => [`${r.letter ?? ''}${r.variant ? `·${r.variant + 1}` : ''}`, r.name].filter(Boolean).join(' · ') || formatRange(r)
const labels = computed<[string, string]>(() => [name(props.a), name(props.b)])
const elementsOf = (ids: string[]) => ids.map((id) => composition.element(id)).filter((e): e is MusicalElement => Boolean(e))

function listenBoth(): void {
  void focus.compare(props.a, props.b, labels.value)
}
</script>

<template>
  <section class="inspector" :aria-label="t('composition.compareTitle')">
    <header class="head">
      <h3 class="name">{{ t('composition.compareTitle') }}</h3>
      <button class="btn quiet small" @click="exploration.applyNavigation({ compare: null })">{{ t('common.close') }}</button>
    </header>
    <div class="pair">
      <button class="side" @click="exploration.selectRegion(a.id)"><strong>A</strong> {{ labels[0] }} <span class="meta num">{{ formatRange(a) }}</span></button>
      <button class="side" @click="exploration.selectRegion(b.id)"><strong>B</strong> {{ labels[1] }} <span class="meta num">{{ formatRange(b) }}</span></button>
    </div>
    <div class="row">
      <button class="btn small" data-testid="listen-ab" @click="listenBoth">{{ t('composition.listenAB') }}</button>
      <button class="btn quiet small" @click="focus.listen(a, { label: labels[0] })">{{ t('composition.listenA') }}</button>
      <button class="btn quiet small" @click="focus.listen(b, { label: labels[1] })">{{ t('composition.listenB') }}</button>
    </div>
    <RegionComparison :a="a" :b="b" :elements-of="elementsOf" />
  </section>
</template>

<style scoped lang="scss">
.inspector { display: grid; gap: var(--space-2); }
.head { display: flex; align-items: center; justify-content: space-between; }
.name { margin: 0; font-size: var(--text-panel); }
.pair { display: grid; gap: var(--space-1); }
.side { display: flex; gap: var(--space-2); align-items: baseline; padding: 6px 8px; border: 1px solid var(--border); border-radius: var(--radius-m);
  background: var(--panel-2); color: var(--text); text-align: left; cursor: pointer; }
.row { display: flex; flex-wrap: wrap; gap: var(--space-1); }
</style>
