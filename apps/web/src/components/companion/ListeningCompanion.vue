<script setup lang="ts">
/**
 * Listening Companion: listen to the whole piece with brief comments at musically useful moments (Flow), and
 * investigate one voluntarily (Focus) without losing the place: «Continuar escucha» brings the listening back.
 * The script is prepared before playing; the active comment is derived from the single playback clock.
 */
import { Notify } from 'quasar'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import CueCard from './CueCard.vue'
import LabHost from '@/components/studio/LabHost.vue'
import CueLane from './CueLane.vue'
import { useNarration } from '@/composables/useNarration'
import type { ListeningCue } from '@/studio/attention'
import { useCompanionStore, type ReturnOption } from '@/stores/companion'
import { useInsightsStore } from '@/stores/insights'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'

const PRESETS = ['enjoy', 'layers', 'development', 'ear'] as const
const RETURN_OPTIONS: ReturnOption[] = ['interrupt', 'current', 'after', 'repeat', 'start']

const companion = useCompanionStore()
const insights = useInsightsStore()
const player = usePlayerStore()
const song = useSongStore()
const studio = useStudioStore()
const narration = useNarration()
const { t } = useI18n()

const returnOption = ref<ReturnOption>('interrupt')

const direction = computed(() => companion.direction)
const spoilers = computed(() => companion.script?.style !== 'entrenamiento')
/** A cue read outside the playback flow: browsed in the list, or the one being investigated in Focus. */
const consulted = computed(() => companion.browsed ?? (companion.mode === 'focus' ? companion.focusCue : null))
const shown = computed(() => consulted.value ?? direction.value.cue)
/** A consulted cue is shown as if understood; its explanation still respects ear training. */
const shownPhase = computed(() => (consulted.value ? 'understand' : direction.value.phase ?? 'understand'))
const shownQuiet = computed(() => !consulted.value && direction.value.quiet)
const shownExplain = computed(() => {
  if (!consulted.value) return direction.value.explain
  return spoilers.value || companion.revealed.has(consulted.value.id)
})
const focusTitle = computed(() => {
  const cue = companion.focusCue
  if (!cue) return ''
  return spoilers.value || companion.revealed.has(cue.id) ? cue.title : t('companion.hiddenTitle')
})
const sourceNote = computed(() => (player.listening === 'midi' ? t('companion.midiSource') : null))

function canIsolate(cue: ListeningCue): boolean {
  return cue.listen.some((step) => step.solo?.length)
}

async function isolate(cue: ListeningCue): Promise<void> {
  if (!(await companion.isolate(cue))) Notify.create({ message: t('companion.cannotIsolate') })
}

async function save(cue: ListeningCue): Promise<void> {
  if (!cue.insightId) return
  try {
    await insights.save(cue.insightId)
    Notify.create({ message: t('insights.saved') })
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

/** Narrate only new comments: not quiet repeats, not in Focus, not when the text would be empty. */
function narrate(): void {
  const { cue, phase, quiet, explain } = direction.value
  if (!companion.narration || !cue || !phase || quiet) return
  const text = phase === 'anticipate' ? cue.anticipateText : phase === 'perceive' ? cue.perceiveText : explain ? cue.short : cue.question
  narration.speak(text)
}

onMounted(async () => {
  if (!song.id) return
  await companion.load(song.id)
  insights.load(song.id, `${song.loadedRun ?? ''}:${song.history.active}`).catch((error: Error) => console.warn(error.message))
})

// Mark a cue as seen once its explanation has been on screen, so later loop passes stay quiet.
watch(() => [direction.value.cue?.id, direction.value.phase, direction.value.explain], () => {
  const { cue, phase, explain } = direction.value
  if (cue && phase === 'understand' && explain) companion.markSeen(cue.id)
  narrate()
})
watch(() => companion.mode, (mode) => mode === 'focus' && narration.stop())
</script>

<template>
  <section class="companion" :aria-label="t('studio.workspaces.listen')">
    <template v-if="!companion.script">
      <header>
        <h2 class="panel-title">{{ t('companion.title') }}</h2>
        <p class="meta">{{ t('companion.intro') }}</p>
      </header>
      <div class="presets">
        <button v-for="preset in PRESETS" :key="preset" class="preset" :disabled="companion.busy" :data-preset="preset" @click="companion.create({ preset })">
          <strong>{{ t(`companion.presets.${preset}.title`) }}</strong>
          <span class="meta">{{ t(`companion.presets.${preset}.body`) }}</span>
        </button>
      </div>
      <div v-if="companion.scripts.length" class="saved">
        <span class="label">{{ t('companion.saved') }}</span>
        <div v-for="item in companion.scripts" :key="item.id" class="saved-row">
          <button class="btn quiet small" @click="companion.select(item)">{{ item.title }} · {{ t('companion.cueCount', { n: item.cues.length }) }}</button>
          <span v-if="item.stale" class="chip">{{ t('companion.stale') }}</span>
          <button class="btn quiet small icon" :aria-label="t('common.delete')" @click="companion.remove(item.id)">×</button>
        </div>
      </div>
    </template>

    <template v-else>
      <header class="bar">
        <strong>{{ companion.script.title }}</strong>
        <span class="chip">{{ t(`companion.styles.${companion.script.style}`) }}</span>
        <span class="chip" :class="companion.mode">{{ t(`companion.modes.${companion.mode}`) }}</span>
        <span class="spacer" />
        <label class="meta toggle"><input v-model="companion.anticipation" type="checkbox"> {{ t('companion.anticipation') }}</label>
        <label v-if="narration.supported" class="meta toggle"><input v-model="companion.narration" type="checkbox"> {{ t('companion.narration') }}</label>
        <button class="btn quiet small" @click="companion.script = null">{{ t('companion.change') }}</button>
      </header>
      <p v-if="companion.script.stale" class="notice">
        {{ t('companion.staleNotice') }}
        <button class="btn small" :disabled="companion.busy" @click="companion.regenerate()">{{ t('companion.regenerate') }}</button>
      </p>
      <p v-if="sourceNote" class="meta">{{ sourceNote }}</p>

      <CueLane
        :cues="companion.cues" :duration="song.duration" :position="player.position" :active-id="direction.cue?.id ?? null"
        :browsing-id="companion.browsing" :spoilers="spoilers" @browse="companion.browsing = $event.id" @jump="companion.jumpTo($event)"
      />
      <div class="nav">
        <button class="btn quiet small" @click="companion.browse(-1)">{{ t('companion.previousCue') }}</button>
        <button class="btn quiet small" @click="companion.browse(1)">{{ t('companion.nextCue') }}</button>
        <button v-if="companion.browsing" class="btn quiet small" @click="companion.browsing = null">{{ t('companion.backToNow') }}</button>
      </div>

      <div v-if="companion.mode === 'focus'" class="focus" role="region" :aria-label="t('companion.modes.focus')">
        <p>{{ t('companion.focusing', { title: focusTitle }) }}</p>
        <div class="row">
          <button class="btn primary" data-testid="continue-listening" @click="companion.continueListening(returnOption)">{{ t('companion.continue') }}</button>
          <select v-model="returnOption" class="input small" :aria-label="t('companion.returnOptions')">
            <option v-for="option in RETURN_OPTIONS" :key="option" :value="option">{{ t(`companion.return.${option}`) }}</option>
          </select>
        </div>
      </div>
      <!-- Focus widens the view that explains the moment; Flow never changes labs by itself. -->
      <div v-if="companion.mode === 'focus' && studio.panes.length" class="focus-lab"><LabHost /></div>

      <CueCard
        v-if="shown" :key="shown.id" :cue="shown" :phase="shownPhase" :quiet="shownQuiet" :explain="shownExplain"
        :pinned="companion.pinned === shown.id" :consulted="Boolean(consulted)" :can-isolate="canIsolate(shown)"
        @repeat="companion.repeat(shown)" @isolate="isolate(shown)" @compare="companion.compare(shown)" @investigate="companion.investigate(shown)"
        @pin="companion.togglePin(shown.id)" @hide="companion.hide(shown.id)" @reveal="companion.reveal(shown.id)" @save="save(shown)" @jump="companion.jumpTo(shown)"
      />
      <p v-else-if="companion.mode === 'flow'" class="calm meta">{{ companion.cues.length ? t('companion.listening') : t('companion.empty') }}</p>

      <details class="limits">
        <summary class="meta">{{ t('studio.lab.limitations', { n: companion.script.limitations.length }) }}</summary>
        <p v-for="(item, i) in companion.script.limitations" :key="i" class="meta">⚠ {{ item }}</p>
      </details>
    </template>
    <p v-if="companion.error" class="notice error" role="alert">{{ companion.error }}</p>
  </section>
</template>

<style scoped lang="scss">
.companion { display: grid; align-content: start; gap: var(--space-3); height: 100%; padding: var(--space-3); overflow-y: auto; background: var(--ws); }
.focus-lab { display: flex; min-height: 420px; }
.presets { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--space-2); }
.preset {
  display: grid; gap: 4px; padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-l);
  background: var(--panel-1); text-align: left; cursor: pointer; &:hover { border-color: var(--accent); }
}
.saved { display: grid; gap: 4px; }
.saved-row { display: flex; align-items: center; gap: 4px; }
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); }
.spacer { flex: 1; }
.toggle { display: inline-flex; align-items: center; gap: 4px; }
.nav, .row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.focus { display: grid; gap: var(--space-1); padding: var(--space-2) var(--space-3); border: 1px solid var(--accent); border-radius: var(--radius-m); background: var(--accent-soft); p { margin: 0; } }
.calm { padding: var(--space-4) 0; text-align: center; }
.limits p { margin: 2px 0; }
</style>
