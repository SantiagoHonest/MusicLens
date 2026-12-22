<script setup lang="ts">
/**
 * Level 5: why the reading says what it says. Technical sources, original labels, grouping reasons, model votes,
 * function reasons and limitations. Original analyzer labels only appear here.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MusicalElement } from './types'
import { useCompositionStore } from '@/stores/composition'
import { useStudioStore } from '@/stores/studio'

const props = defineProps<{ element: MusicalElement }>()

const composition = useCompositionStore()
const studio = useStudioStore()
const { t } = useI18n()

const relations = computed(() => (composition.map?.relations ?? []).filter((r) => r.elements.includes(props.element.id)))
const conflicts = computed(() => (composition.map?.conflicts ?? []).filter((c) => props.element.corrections?.includes(c.correctionId)))
</script>

<template>
  <section class="evidence" :aria-label="t('composition.evidenceTitle', { name: element.name })">
    <header class="head"><strong>{{ t('composition.evidenceTitle', { name: element.name }) }}</strong></header>

    <h4 class="label">{{ t('composition.evidence.representations') }}</h4>
    <table class="table">
      <thead>
        <tr>
          <th>{{ t('composition.evidence.source') }}</th><th>{{ t('composition.evidence.origin') }}</th>
          <th>{{ t('composition.evidence.role') }}</th><th class="num">{{ t('composition.evidence.notes') }}</th><th>{{ t('composition.evidence.audio') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="rep in element.representations" :key="rep.key">
          <td>{{ rep.label }} <code class="meta">{{ rep.key }}</code></td>
          <td>{{ t(`composition.origins.${rep.origin}`) }}<span v-if="rep.scope === 'mixed'" class="meta"> · {{ t('composition.evidence.mixed') }}</span></td>
          <td>{{ t(`composition.roles.${rep.role}`) }}</td>
          <td class="num">{{ rep.notes }}</td>
          <td>{{ rep.hasAudio ? t('common.yes') : t('common.no') }}</td>
        </tr>
      </tbody>
    </table>
    <ul v-if="element.representations.some((r) => r.warnings.length)" class="plain">
      <li v-for="rep in element.representations.filter((r) => r.warnings.length)" :key="rep.key" class="meta">{{ rep.label }}: {{ rep.warnings.join(' · ') }}</li>
    </ul>

    <template v-if="element.groupReasons.length">
      <h4 class="label">{{ t('composition.evidence.grouping') }}</h4>
      <ul class="plain"><li v-for="reason in element.groupReasons" :key="reason">{{ reason }}</li></ul>
    </template>

    <template v-if="element.instrumentCandidates.length">
      <h4 class="label">{{ t('composition.evidence.instrument') }}</h4>
      <ul class="plain">
        <li v-for="c in element.instrumentCandidates" :key="c.name">{{ c.name }} <span class="meta">· {{ c.models.join(', ') }} · {{ Math.round(c.agreement * 100) }} %</span></li>
      </ul>
    </template>

    <template v-if="element.functions.length">
      <h4 class="label">{{ t('composition.evidence.functions') }}</h4>
      <ul class="plain">
        <li v-for="f in element.functions" :key="f.id">
          {{ t(`functions.${f.id}`) }}<span v-if="f.confidence" class="meta"> · {{ t('composition.evidence.confidence', { level: f.confidence }) }}</span>
          <span v-if="f.reasons?.length" class="meta"> · {{ f.reasons.join('; ') }}</span>
        </li>
      </ul>
    </template>

    <template v-if="relations.length">
      <h4 class="label">{{ t('composition.relations') }}</h4>
      <ul class="plain"><li v-for="r in relations" :key="r.type + r.elements.join()">{{ r.representations.map((pair) => pair.join(' ↔ ')).join(', ') }}: {{ r.reasons.join('; ') }}</li></ul>
    </template>

    <template v-if="element.visibilityReason">
      <h4 class="label">{{ t('composition.evidence.visibility') }}</h4>
      <p class="meta">{{ element.visibilityReason }}</p>
    </template>

    <template v-if="conflicts.length">
      <h4 class="label">{{ t('composition.evidence.conflicts') }}</h4>
      <ul class="plain"><li v-for="c in conflicts" :key="c.correctionId" class="notice">{{ c.reason }}</li></ul>
    </template>

    <h4 class="label">{{ t('composition.evidence.limitations') }}</h4>
    <ul class="plain"><li v-for="item in composition.map?.limitations ?? []" :key="item" class="meta">{{ item }}</li></ul>

    <div class="row">
      <button class="btn quiet small" @click="studio.openWorkspace('layers')">{{ t('composition.evidence.openLayers') }}</button>
      <button class="btn quiet small" @click="studio.openWorkspace('notes')">{{ t('composition.evidence.openNotes') }}</button>
    </div>
  </section>
</template>

<style scoped lang="scss">
.evidence { display: grid; gap: var(--space-2); }
.label { margin: var(--space-2) 0 0; color: var(--text-3); font-size: var(--text-micro); text-transform: uppercase; letter-spacing: 0.06em; }
.table { width: 100%; border-collapse: collapse; th, td { padding: 4px 6px; border-bottom: 1px solid var(--border); text-align: left; } th { color: var(--text-3); font-weight: 500; } }
.plain { display: grid; gap: var(--space-1); margin: 0; padding: 0; list-style: none; }
.meta { margin: 0; }
.row { display: flex; gap: var(--space-1); }
code { font-size: var(--text-micro); }
</style>
