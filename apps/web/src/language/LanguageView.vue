<script setup lang="ts">
/** «Lenguaje musical»: the material of the piece — pitches, keys, harmony and ideas — in the chosen span. */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { LanguageData, MusicalElement } from '@/composition/types'
import MusicalInspector from '@/composition/MusicalInspector.vue'
import PlaybackActions from '@/composition/PlaybackActions.vue'
import HarmonyStrip from './HarmonyStrip.vue'
import IdeaContours from './IdeaContours.vue'
import TonalTerritory from './TonalTerritory.vue'
import SpanPicker from '@/voices/SpanPicker.vue'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { useAnalysis } from '@/studio/useAnalysis'
import { formatRange } from '@/utils/time'
import { regionLetter } from '@/composition/labels'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const picked = ref(0)

const region = computed(() => composition.region(exploration.regionId))
const params = computed(() => ({
  ...(region.value ? { start: region.value.start, end: region.value.end } : {}),
  element: exploration.elementId ?? undefined,
}))
const { data, loading, error, limitations } = useAnalysis<LanguageData>('composition-language', params)

const keyText = computed(() => {
  const key = data.value?.key
  if (!key?.label) return t('composition.summary.noKey')
  return key.ambiguous ? t('composition.summary.keyAmbiguous', { key: key.label, others: key.candidates.slice(1, 3).map((c) => c.label).join(', ') })
    : t('composition.summary.key', { key: key.label })
})
const regionKeys = computed(() => (data.value?.regionKeys ?? []).map((k) => ({ ...k, region: composition.region(k.region) })).filter((k) => k.region))
const idea = computed(() => data.value?.ideas.find((i) => i.id === exploration.ideaId) ?? data.value?.ideas[0] ?? null)
const appearance = computed(() => idea.value?.appearances[picked.value] ?? null)
const owner = (id: string): MusicalElement[] => {
  const element = composition.element(id)
  return element ? [element] : []
}

watch(() => idea.value?.id, () => (picked.value = 0))
</script>

<template>
  <div class="language-view">
    <div class="main">
      <header class="head">
        <SpanPicker />
        <span v-if="exploration.elementId" class="chip">
          {{ composition.element(exploration.elementId)?.name }}
          <button class="btn quiet small" :aria-label="t('language.allElements')" @click="exploration.selectElement(null)">×</button>
        </span>
        <span v-if="data" class="meta num">{{ formatRange(data) }}</span>
      </header>
      <p v-if="loading && !data" class="meta pad">{{ t('common.loading') }}</p>
      <p v-else-if="error" class="notice error pad" role="alert">{{ error }}</p>
      <template v-else-if="data">
        <section class="block">
          <h3 class="title">{{ t('language.territoryTitle') }}</h3>
          <p>{{ keyText }}</p>
          <TonalTerritory v-if="data.territory" :views="data.territory" />
          <p v-else class="meta">{{ t('voices.noRegister') }}</p>
          <details v-if="regionKeys.length">
            <summary>{{ t('language.regionKeys') }}</summary>
            <ul class="keys">
              <li v-for="k in regionKeys" :key="k.region!.id">
                <button class="key" :aria-pressed="exploration.regionId === k.region!.id" @click="exploration.selectRegion(k.region!.id)">
                  <strong>{{ regionLetter(k.region!) }}</strong>
                  <span>{{ k.label ?? '—' }}</span>
                  <span v-if="k.ambiguous" class="meta">{{ t('language.ambiguous') }}</span>
                </button>
              </li>
            </ul>
          </details>
        </section>

        <section class="block">
          <h3 class="title">{{ t('language.harmonyTitle') }}</h3>
          <HarmonyStrip :blocks="data.harmony" :span="data" />
        </section>

        <section class="block">
          <h3 class="title">{{ t('language.ideasTitle') }}</h3>
          <div class="idea-tabs" role="tablist">
            <button v-for="i in data.ideas" :key="i.id" role="tab" class="toggle" :aria-selected="idea?.id === i.id" @click="exploration.selectIdea(i.id)">{{ i.label }}</button>
          </div>
          <template v-if="idea">
            <IdeaContours :idea="idea" :picked="picked" @pick="(index) => (picked = index)" />
            <ol class="appearances">
              <li v-for="(a, index) in idea.appearances" :key="index">
                <button class="row" :aria-pressed="picked === index" @click="picked = index">
                  <span class="num">{{ formatRange(a) }}</span>
                  <span>{{ composition.element(a.element)?.name }}</span>
                  <span class="meta">{{ t(`composition.ideaKinds.${a.kind}`) }} · {{ a.keepsShape ? t('language.keepsShape') : t('language.changesShape') }}</span>
                </button>
              </li>
            </ol>
            <PlaybackActions v-if="appearance" :span="appearance" :elements="owner(appearance.element)" :label="`${idea.label} · ${picked + 1}`" />
          </template>
          <p v-else class="meta">{{ t('language.noIdeas') }}</p>
        </section>

        <details v-if="limitations.length" class="block limits">
          <summary>{{ t('composition.compare.limits') }}</summary>
          <ul><li v-for="item in limitations" :key="item" class="meta">{{ item }}</li></ul>
        </details>
      </template>
    </div>
    <MusicalInspector v-if="exploration.elementId || exploration.ideaId || exploration.regionId" class="inspector" />
  </div>
</template>

<style scoped lang="scss">
.language-view:not(:has(.inspector)) { grid-template-columns: minmax(0, 1fr); }
summary { cursor: pointer; color: var(--text-2); padding: 7px 0; }
.language-view { display: grid; grid-template-columns: minmax(0, 1fr) minmax(280px, 340px); flex: 1; min-height: 0; background: var(--ws); }
.main { display: flex; flex-direction: column; gap: var(--space-3); padding: var(--space-3); min-width: 0; overflow: auto; }
.head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3); }
.block { flex: none; grid-template-columns: minmax(0, 1fr); display: grid; gap: var(--space-2); padding: clamp(12px, 2vw, 26px); border: 1px solid var(--border); border-radius: var(--radius-l); background: var(--panel); p { margin: 0; } }
.title { margin: 0; font-size: 18px; }
.label { margin: var(--space-2) 0 0; color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.keys, .appearances, .limits ul { display: flex; flex-wrap: wrap; gap: var(--space-1); margin: 0; padding: 0; list-style: none; }
.appearances { display: grid; gap: 2px; }
.key, .row { display: inline-flex; gap: 6px; align-items: baseline; padding: 3px 8px; border: 1px solid var(--border); border-radius: var(--radius-m); background: none; color: var(--text-2); cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); color: var(--text); } }
.row { width: 100%; border-color: transparent; }
.idea-tabs { display: flex; flex-wrap: wrap; gap: var(--space-1); }
.toggle { padding: 3px 10px; border: 1px solid var(--border); border-radius: 999px; background: none; color: var(--text-3); cursor: pointer;
  &[aria-selected='true'] { border-color: var(--accent); background: var(--accent-soft); color: var(--text); } }
.pad { padding: var(--space-3); }
.limits { padding-block: var(--space-2); }
.limits summary { color: var(--text-3); }
.limits ul { display: grid; }
.inspector { border-left: 1px solid var(--border); background: var(--panel); }
@media (width <= 1100px) { .language-view { grid-template-columns: 1fr; } }
</style>
