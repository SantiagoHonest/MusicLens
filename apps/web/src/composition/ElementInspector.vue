<script setup lang="ts">
/**
 * Inspector of one musical element: what it is (and how sure), where it appears, how to hear it and how to correct
 * it. Every correction is a reversible overlay entry (⌘Z), so the original analysis is never touched.
 */
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MusicalElement } from './types'
import PlaybackActions from './PlaybackActions.vue'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { formatRange } from '@/utils/time'
import { pitchName } from '@/utils/music'

const props = defineProps<{ element: MusicalElement }>()

const composition = useCompositionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const renaming = ref(false)
const draftName = ref('')

const appearance = computed(() => (exploration.appearance === null ? null : props.element.appearances[exploration.appearance] ?? null))
const span = computed(() => appearance.value ?? {
  start: props.element.appearances[0]?.start ?? 0,
  end: props.element.appearances.at(-1)?.end ?? 0,
})
const presence = computed(() => props.element.appearances.reduce((sum, a) => sum + (a.end - a.start), 0))
const register = computed(() => props.element.register && `${pitchName(props.element.register.p10)} – ${pitchName(props.element.register.p90)}`)
const certaintyText = computed(() => props.element.provisional ? t('composition.provisionalHelp') : t(`composition.certaintyHelp.${props.element.certainty}`))
const relations = computed(() => (composition.map?.relations ?? [])
  .filter((r) => r.elements.includes(props.element.id))
  .map((r) => {
    const other = composition.element(r.elements.find((id) => id !== props.element.id))
    // Containment has a direction: this element is either inside the mixed source or the mixed source itself.
    const type = r.type === 'contained-in-mixed' && r.container === props.element.id ? 'contains' : r.type
    return { ...r, other, type }
  }))
const suggestions = computed(() => (composition.map?.suggestions ?? []).filter((s) => s.elements.includes(props.element.id)))
const canSplit = computed(() => props.element.representations.length > 1)

function startRename(): void {
  draftName.value = props.element.name
  renaming.value = true
}

async function run(action: () => Promise<void>, done: string): Promise<void> {
  try {
    await action()
    Notify.create({ message: done, caption: t('composition.undoHint'), timeout: 2200 })
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function saveName(): void {
  const name = draftName.value.trim()
  renaming.value = false
  if (name && name !== props.element.name) void run(() => composition.rename(props.element, name), t('composition.corrections.renamed'))
}

function toggleVisibility(): void {
  const next = props.element.visibility === 'main' ? 'secondary' : 'main'
  void run(() => composition.setVisibility(props.element, next), t(`composition.corrections.${next}`))
}

function confirm(identity: 'confirmed' | 'rejected'): void {
  void run(() => composition.confirmIdentity(props.element, identity), t(`composition.corrections.${identity}`))
}

function split(key: string): void {
  void run(() => composition.split(key), t('composition.corrections.split'))
}

function join(ids: string[]): void {
  const elements = ids.map((id) => composition.element(id)).filter((e): e is MusicalElement => Boolean(e))
  void run(() => composition.group(elements), t('composition.corrections.grouped'))
}

function pickAppearance(index: number): void {
  exploration.selectElement(props.element.id, index)
}

watch(() => props.element.id, () => (renaming.value = false))
</script>

<template>
  <section class="inspector" :aria-label="element.name">
    <header class="head">
      <span class="swatch" :style="{ background: `var(--element-${element.colorIndex})` }" />
      <form v-if="renaming" class="rename" @submit.prevent="saveName">
        <input v-model="draftName" class="input small" :aria-label="t('composition.rename')" maxlength="80" @keydown.esc="renaming = false" />
        <button class="btn small" type="submit">{{ t('common.save') }}</button>
      </form>
      <h3 v-else class="name">{{ element.name }}</h3>
      <button v-if="!renaming" class="btn quiet small" @click="startRename">{{ t('composition.rename') }}</button>
    </header>
    <h4 class="label">{{ t('composition.listen') }}</h4>
    <PlaybackActions :span="span" :elements="[element]" :label="appearance ? `${element.name} · ${t('composition.appearance')} ${exploration.appearance! + 1}` : element.name" />

    <h4 class="label">{{ t('composition.depth') }}</h4>
    <div class="row">
      <button class="btn quiet small" :disabled="!element.notesKey" @click="exploration.goDepth(4)">{{ t('composition.toNotes') }}</button>
      <button class="btn quiet small" @click="exploration.goDepth(5)">{{ t('composition.toEvidence') }}</button>
    </div>

    <details class="corrections">
      <summary>{{ t('composition.elementProfile') }}</summary>
      <p class="meta">{{ certaintyText }}</p>
      <p v-if="element.nameSource === 'neutral'" class="meta">{{ t('composition.neutralName') }}</p>

      <dl class="facts">
        <dt>{{ t('composition.presence') }}</dt>
        <dd class="num">{{ t('composition.presenceValue', { count: element.appearances.length, seconds: Math.round(presence) }) }}</dd>
        <template v-if="register">
          <dt>{{ t('composition.register') }}</dt><dd class="num">{{ register }}</dd>
        </template>
        <template v-if="element.functions.length">
          <dt>{{ t('composition.functions') }}</dt>
          <dd>{{ element.functions.map((f) => t(`functions.${f.id}`)).join(' · ') }}</dd>
        </template>
        <template v-if="element.instrumentCandidates.length">
          <dt>{{ t('composition.instrument') }}</dt>
          <dd>
            {{ element.instrumentConfirmed ?? element.instrumentCandidates.map((c) => c.name).join(' / ') }}
            <span v-if="!element.instrumentConfirmed" class="meta">({{ t('composition.candidate') }})</span>
          </dd>
        </template>
      </dl>
    </details>
    <details class="corrections">
      <summary>Apariciones y relaciones ({{ element.appearances.length }})</summary>
      <h4 class="label">{{ t('composition.appearances') }}</h4>
      <ol class="appearances">
        <li v-for="(a, index) in element.appearances" :key="index">
          <button class="link num" :aria-pressed="exploration.appearance === index" @click="pickAppearance(index)">
            {{ formatRange(a) }}<span v-if="a.punctual" class="meta"> · {{ t('composition.punctual') }}</span>
          </button>
        </li>
      </ol>

      <template v-if="relations.length">
        <h4 class="label">{{ t('composition.relations') }}</h4>
        <ul class="plain">
          <li v-for="r in relations" :key="r.type + r.other?.id">
            {{ t(`composition.relationTypes.${r.type}`, { other: r.other?.name ?? '—' }) }}
            <span class="meta">{{ r.reasons[0] }}</span>
          </li>
        </ul>
      </template>

      <template v-if="suggestions.length">
        <h4 class="label">{{ t('composition.suggestions') }}</h4>
        <div v-for="(s, index) in suggestions" :key="index" class="suggestion">
          <p class="meta">{{ s.reasons[0] }}</p>
          <button class="btn quiet small" @click="join(s.elements)">{{ t('composition.joinSuggested') }}</button>
        </div>
      </template>
    </details>
    <details class="corrections">
      <summary>{{ t('composition.correct') }}</summary>
      <div class="row">
        <button class="btn quiet small" @click="toggleVisibility">
          {{ element.visibility === 'main' ? t('composition.markSecondary') : t('composition.markMain') }}
        </button>
        <button class="btn quiet small" :aria-pressed="element.identity === 'confirmed'" @click="confirm('confirmed')">{{ t('composition.confirmGroup') }}</button>
        <button class="btn quiet small" :aria-pressed="element.identity === 'rejected'" @click="confirm('rejected')">{{ t('composition.rejectGroup') }}</button>
      </div>
      <template v-if="canSplit">
        <p class="meta">{{ t('composition.splitHelp') }}</p>
        <ul class="plain">
          <li v-for="rep in element.representations" :key="rep.key" class="rep-row">
            <span>{{ rep.label }}</span>
            <button class="btn quiet small" @click="split(rep.key)">{{ t('composition.split') }}</button>
          </li>
        </ul>
      </template>
    </details>
  </section>
</template>

<style scoped lang="scss">
.inspector { display: grid; gap: var(--space-2); }
.head { display: flex; align-items: center; gap: var(--space-2); }
.swatch { flex: none; width: 12px; height: 12px; border-radius: var(--radius-s); }
.name { flex: 1; margin: 0; font-size: var(--text-panel); }
.rename { display: flex; flex: 1; gap: var(--space-1); input { flex: 1; } }
.meta { margin: 0; }
.facts { display: grid; grid-template-columns: auto 1fr; gap: var(--space-1) var(--space-3); margin: 0;
  dt { color: var(--text-3); } dd { margin: 0; } }
.label { margin: var(--space-2) 0 0; color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.appearances { display: flex; flex-wrap: wrap; gap: var(--space-1) var(--space-2); margin: 0; padding: 0; list-style: none; }
.link { padding: 2px 6px; border: 1px solid var(--border); border-radius: var(--radius-s); background: none; color: var(--text-2); cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); color: var(--text); } }
.plain { display: grid; gap: var(--space-1); margin: 0; padding: 0; list-style: none; }
.row { display: flex; flex-wrap: wrap; gap: var(--space-1); }
.rep-row { display: flex; align-items: center; justify-content: space-between; gap: var(--space-2); }
.corrections summary { cursor: pointer; color: var(--text-2); }
.corrections { display: grid; gap: var(--space-2); }
.suggestion { display: grid; gap: var(--space-1); }
</style>
