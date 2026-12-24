<script setup lang="ts">
/** «Voces»: how the elements coexist in the chosen span. Same inspector and selection as the composition map. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MusicalElement, VerticalData, VerticalPair } from '@/composition/types'
import MusicalInspector from '@/composition/MusicalInspector.vue'
import RegisterChart from './RegisterChart.vue'
import SoundCharacter from './SoundCharacter.vue'
import SpanPicker from './SpanPicker.vue'
import { usePlaybackFocus } from '@/composables/usePlaybackFocus'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { useAnalysis } from '@/studio/useAnalysis'
import { formatRange } from '@/utils/time'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const focus = usePlaybackFocus()
const { t } = useI18n()

const region = computed(() => composition.region(exploration.regionId))
const params = computed(() => (region.value ? { start: region.value.start, end: region.value.end } : {}))
const { data, loading, error, limitations } = useAnalysis<VerticalData>('composition-vertical', params)

const elementOf = (id: string): MusicalElement | null => composition.element(id)
const pairs = computed(() => (data.value?.pairs ?? [])
  .filter((p) => !exploration.elementId || p.elements.includes(exploration.elementId)))
const figure = computed(() => data.value?.figure ?? null)
const spanLabel = computed(() => (data.value ? formatRange(data.value) : ''))

function motionText(pair: VerticalPair): string {
  if (!pair.motion) return ''
  return Object.values(pair.motion.motion).filter((m) => m.share >= 0.1)
    .sort((a, b) => b.share - a.share).map((m) => `${m.label} ${Math.round(m.share * 100)} %`).join(' · ')
}

function listenPair(pair: VerticalPair): void {
  const elements = pair.elements.map(elementOf).filter((e): e is MusicalElement => Boolean(e))
  const span = region.value ?? { start: 0, end: composition.map?.duration ?? 0 }
  void focus.listen(span, { elements, label: elements.map((e) => e.name).join(' + ') })
}
</script>

<template>
  <div class="voices-view">
    <div class="main">
      <header class="head">
        <SpanPicker />
        <span class="meta num">{{ spanLabel }}</span>
      </header>
      <p v-if="loading && !data" class="meta pad">{{ t('common.loading') }}</p>
      <p v-else-if="error" class="notice error pad" role="alert">{{ error }}</p>
      <template v-else-if="data">
        <section class="block">
          <h3 class="title">{{ t('voices.registerTitle') }}</h3>
          <RegisterChart :rows="data.elements" :element-of="elementOf" />
          <ul class="activity">
            <li v-for="row in data.elements.filter((r) => elementOf(r.element))" :key="row.element">
              <span class="swatch" :style="{ background: `var(--element-${elementOf(row.element)!.colorIndex})` }" />
              {{ elementOf(row.element)!.name }}
              <span class="meta num">{{ t('voices.activity', { share: Math.round(row.activeShare * 100) }) }}<template v-if="row.density"> · {{ t('voices.density', { value: row.density }) }}</template><template v-if="row.polyphony && row.polyphony >= 1.6"> · {{ t('voices.chords') }}</template></span>
            </li>
          </ul>
        </section>

        <section v-if="figure" class="block">
          <h3 class="title">{{ t('voices.figureTitle') }} <span class="chip">{{ t('voices.interpretation') }}</span></h3>
          <p>
            <strong v-if="figure.element && elementOf(figure.element)">{{ elementOf(figure.element)!.name }}. </strong>{{ figure.text }}
          </p>
        </section>

        <section class="block">
          <h3 class="title">{{ t('voices.pairsTitle') }}</h3>
          <p v-if="!pairs.length" class="meta">{{ t('voices.noPairs') }}</p>
          <ul class="pairs">
            <li v-for="pair in pairs" :key="pair.elements.join()">
              <div class="pair-head">
                <span v-for="id in pair.elements" :key="id" class="who">
                  <span class="swatch" :style="{ background: `var(--element-${elementOf(id)?.colorIndex ?? 7})` }" />{{ elementOf(id)?.name }}
                </span>
                <button class="btn quiet small" @click="listenPair(pair)">{{ t('voices.listenPair') }}</button>
              </div>
              <p class="sentence">{{ pair.sentence }}</p>
              <p v-if="pair.motion" class="meta">{{ t('voices.motion', { list: motionText(pair), samples: pair.motion.samples }) }}</p>
            </li>
          </ul>
        </section>

        <section class="block">
          <h3 class="title">{{ t('voices.soundTitle') }}</h3>
          <SoundCharacter />
        </section>

        <details v-if="limitations.length" class="block limits">
          <summary>{{ t('composition.compare.limits') }}</summary>
          <ul><li v-for="item in limitations" :key="item" class="meta">{{ item }}</li></ul>
        </details>
      </template>
    </div>
    <MusicalInspector class="inspector" />
  </div>
</template>

<style scoped lang="scss">
.voices-view { display: grid; grid-template-columns: minmax(0, 1fr) minmax(280px, 340px); flex: 1; min-height: 0; background: var(--ws); }
.main { display: flex; flex-direction: column; gap: var(--space-3); padding: var(--space-3); min-width: 0; overflow: auto; }
.head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3); }
.block { flex: none; display: grid; gap: var(--space-2); padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-l); background: var(--panel); p { margin: 0; } }
.title { display: flex; align-items: center; gap: var(--space-2); margin: 0; font-size: var(--text-panel); }
.activity, .pairs, .limits ul { display: grid; gap: var(--space-1); margin: 0; padding: 0; list-style: none; }
.activity li { display: flex; align-items: center; gap: 6px; }
.pairs li { display: grid; gap: 2px; padding: var(--space-2) 0; border-top: 1px solid var(--border); &:first-child { border-top: none; } }
.pair-head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3); }
.who { display: inline-flex; align-items: center; gap: 6px; }
.swatch { width: 9px; height: 9px; border-radius: 2px; }
.pad { padding: var(--space-3); }
.limits { padding-block: var(--space-2); }
.limits summary { color: var(--text-3); }
.inspector { border-left: 1px solid var(--border); background: var(--panel); }
@media (width <= 1100px) { .voices-view { grid-template-columns: 1fr; } }
</style>
