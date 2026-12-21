<script setup lang="ts">
/**
 * The one main comment of the moment. Its text follows the phase: a short instruction before the phenomenon,
 * a minimal marker while it sounds, the explanation after enough listening (or a question and «Revelar» in
 * ear training). Every action is voluntary: nothing here pauses or changes the audio by itself.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CuePhase, ListeningCue } from '@/studio/attention'

const props = defineProps<{
  cue: ListeningCue
  phase: CuePhase
  quiet: boolean
  explain: boolean
  pinned: boolean
  consulted?: boolean
  canIsolate: boolean
}>()
const emit = defineEmits<{
  repeat: []; isolate: []; compare: []; investigate: []; pin: []; hide: []; reveal: []; save: []; jump: []
}>()
const { t } = useI18n()

const expanded = ref(false)

const text = computed(() => {
  if (props.consulted) return props.explain ? props.cue.short : props.cue.question
  if (props.phase === 'anticipate') return props.cue.anticipateText
  if (props.phase === 'perceive') return props.cue.perceiveText
  return props.explain ? props.cue.short : props.cue.question
})
</script>

<template>
  <article
    class="card" :class="[phase, { quiet, consulted }]" aria-live="polite" :aria-label="t('companion.comment')" data-help="guide.companion"
    :data-ctx-start="cue.phenomenon.start" :data-ctx-end="cue.phenomenon.end" :data-ctx-label="cue.title" :data-ctx-insight="cue.insightId ?? undefined"
  >
    <header class="top">
      <span class="chip">{{ consulted ? t('companion.consulting') : t(`companion.phases.${phase}`) }}</span>
      <span class="meta">{{ t(`insights.provenance.${cue.provenance}`, cue.provenance) }} · {{ cue.confidence }}</span>
    </header>
    <h3 v-if="explain" class="title">{{ cue.title }}</h3>
    <p v-if="text" class="text">{{ text }}</p>
    <p v-if="expanded && explain && cue.long" class="meta long">{{ cue.long }}</p>
    <div class="actions">
      <button v-if="!explain && phase === 'understand'" class="btn small primary" @click="emit('reveal')">{{ t('companion.reveal') }}</button>
      <button v-if="explain && cue.long" class="btn small quiet" :aria-expanded="expanded" @click="expanded = !expanded">{{ expanded ? t('insights.less') : t('companion.more') }}</button>
      <button v-if="consulted" class="btn small" @click="emit('jump')">{{ t('companion.goThere') }}</button>
      <button class="btn small" @click="emit('repeat')">{{ t('companion.repeat') }}</button>
      <button v-if="canIsolate" class="btn small" @click="emit('isolate')">{{ t('companion.isolate') }}</button>
      <button v-if="cue.listen.length > 1" class="btn small" @click="emit('compare')">{{ t('companion.compare') }}</button>
      <button class="btn small" @click="emit('investigate')">{{ t('companion.investigate') }}</button>
      <span class="spacer" />
      <button class="btn small quiet" :aria-pressed="pinned" @click="emit('pin')">{{ pinned ? t('companion.unpin') : t('companion.pin') }}</button>
      <button v-if="cue.insightId" class="btn small quiet" @click="emit('save')">{{ t('insights.save') }}</button>
      <button class="btn small quiet" @click="emit('hide')">{{ t('companion.hide') }}</button>
    </div>
  </article>
</template>

<style scoped lang="scss">
.card {
  display: grid; gap: var(--space-1); padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-l);
  background: var(--panel-2); transition: border-color var(--motion-fast), opacity var(--motion-fast);
  &.perceive { border-color: var(--accent); }
  &.quiet { opacity: 0.7; }
  &.consulted { border-style: dashed; }
}
.top { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); }
.title { margin: 0; font-size: 15px; font-weight: 600; }
.text { margin: 0; font-size: 15px; }
.long { margin: 0; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.spacer { flex: 1; }
@media (prefers-reduced-motion: reduce) { .card { transition: none; } }
</style>
