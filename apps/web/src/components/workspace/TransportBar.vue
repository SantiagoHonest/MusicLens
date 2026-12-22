<script setup lang="ts">
import { Metronome, Pause, Undo2, Play, Repeat, SkipBack, SkipForward, Square, Volume2, ZoomIn, ZoomOut, Maximize2 } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RATES } from '@/audio/engine'
import { neighbour } from '@/studio/attention'
import { useCompanionStore } from '@/stores/companion'
import { useExplorationStore } from '@/stores/exploration'
import { usePlayerStore, type Listening } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { barPosition, formatTime } from '@/utils/time'

const player = usePlayerStore()
const song = useSongStore()
const workspace = useWorkspaceStore()
const companion = useCompanionStore()
const exploration = useExplorationStore()
const { t } = useI18n()

const expanded = ref(false)
const overview = computed(() => exploration.intent === 'composition' || exploration.intent === 'language')
const simple = computed(() => overview.value && !expanded.value)
const bar = computed(() => (song.hasBars ? barPosition(song.beats, player.position) : null))
const previousCue = computed(() => neighbour(companion.cues, player.position, -1))
const nextCue = computed(() => neighbour(companion.cues, player.position, 1))
/** In ear training the titles would give the answer away: only the generic label is shown. */
function cueTitle(cue: { title: string } | null, fallback: string): string {
  return cue && companion.script?.style !== 'entrenamiento' ? cue.title : t(fallback)
}
const modes = computed<{ value: Listening; label: string; enabled: boolean }[]>(() => [
  { value: 'original', label: t('transport.listenOriginal'), enabled: Boolean(song.original) },
  { value: 'stems', label: t('transport.listenStems'), enabled: player.canUseStems },
  { value: 'midi', label: t('transport.listenMidi'), enabled: player.canUseMidi },
])
</script>

<template>
  <div class="transport" role="toolbar" :aria-label="t('transport.play')">
    <div class="group" data-help="control.transport">
      <button class="btn primary icon play" :aria-label="player.playing ? t('transport.pause') : t('transport.play')" :title="`${player.playing ? t('transport.pause') : t('transport.play')} (Espacio)`" @click="player.toggle()">
        <Pause v-if="player.playing" :size="16" fill="currentColor" /><Play v-else :size="16" fill="currentColor" />
      </button>
      <button class="btn quiet icon" :aria-label="t('transport.stop')" :title="t('transport.stop')" @click="player.stop()"><Square :size="14" /></button>
      <template v-if="companion.script">
        <button class="btn quiet icon" data-help="control.cues" :disabled="!previousCue" :aria-label="t('companion.previousCue')" :title="cueTitle(previousCue, 'companion.previousCue')" @click="previousCue && companion.jumpTo(previousCue)">
          <SkipBack :size="14" />
        </button>
        <button class="btn quiet icon" data-help="control.cues" :disabled="!nextCue" :aria-label="t('companion.nextCue')" :title="cueTitle(nextCue, 'companion.nextCue')" @click="nextCue && companion.jumpTo(nextCue)">
          <SkipForward :size="14" />
        </button>
      </template>
    </div>

    <div v-if="exploration.temporary" class="group return" role="group" :aria-label="exploration.temporary.label">
      <button class="btn small" data-testid="return-context" :title="t('focus.returnHint', { label: exploration.temporary.label })" @click="exploration.restore()">
        <Undo2 :size="14" /> {{ t('focus.return') }}
      </button>
      <button class="btn quiet small" :title="t('focus.keepHint')" @click="exploration.keep()">{{ t('focus.keep') }}</button>
    </div>

    <output class="clock" :aria-label="t('transport.position')">
      <strong class="num">{{ formatTime(player.position, 1) }}</strong>
      <span class="num meta">{{ bar ? `${bar.bar}.${bar.beat}` : `/ ${formatTime(song.duration)}` }}</span>
    </output>

    <input v-if="simple" class="seek" type="range" min="0" :max="song.duration" step="0.1" :value="player.position" :aria-valuetext="formatTime(player.position)" aria-label="Posición en la canción" @change="player.seek(Number(($event.target as HTMLInputElement).value))">
    <div v-if="!simple || player.loop" class="group" data-help="control.loop">
      <button
        class="btn quiet small" :aria-pressed="player.loopEnabled" :disabled="!player.loop"
        :title="player.loop ? `${formatTime(player.loop.start, 1)}–${formatTime(player.loop.end, 1)} (L)` : t('transport.loopSet')"
        @click="player.toggleLoop()"
      >
        <Repeat :size="14" />
        <span class="num">{{ player.loop ? `${formatTime(player.loop.start, 1)}–${formatTime(player.loop.end, 1)}` : t('transport.loop') }}</span>
      </button>
    </div>

    <button v-if="overview" class="btn quiet small" :aria-expanded="expanded" @click="expanded = !expanded">
      {{ expanded ? 'Menos ajustes' : (song.isSynthetic && player.listening === 'original' ? 'Proyecto MIDI' : modes.find(m => m.value === player.listening)?.label) + ' · ' + player.rate + '×  ▾' }}
    </button>
    <div v-if="!simple" class="segmented" data-help="control.source" role="radiogroup" :aria-label="t('transport.listening')" :title="t('transport.listenHint')">
      <button
        v-for="mode in modes" :key="mode.value" role="radio" :aria-checked="player.listening === mode.value"
        :aria-pressed="player.listening === mode.value" :disabled="!mode.enabled" @click="player.listening = mode.value"
      >
        {{ mode.label }}
      </button>
    </div>

    <label v-if="!simple" class="speed" data-help="control.rate" :title="t('transport.speedHint')">
      <span class="meta">{{ t('transport.speed') }}</span>
      <select class="input small" :value="player.rate" :disabled="player.preparingRate" @change="player.setRate(Number(($event.target as HTMLSelectElement).value))">
        <option v-for="rate in RATES" :key="rate" :value="rate">{{ rate }}×</option>
      </select>
      <span v-if="player.preparingRate" class="meta">…</span>
    </label>

    <label class="volume">
      <Volume2 :size="15" aria-hidden="true" />
      <span class="visually-hidden">{{ t('transport.volume') }}</span>
      <input v-model.number="player.master" type="range" min="0" max="1" step="0.01" :aria-label="t('transport.volume')" />
    </label>

    <button
      v-if="!simple || player.metronome" class="btn quiet small icon" :aria-pressed="player.metronome" :disabled="!player.canUseMetronome"
      :aria-label="t('transport.metronome')" :title="player.canUseMetronome ? t('transport.metronome') : t('transport.metronomeOff')"
      @click="player.metronome = !player.metronome"
    >
      <Metronome :size="15" />
    </button>

    <div v-if="!overview" class="group zoom" data-help="control.zoom">
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomOut')" :title="`${t('workspace.zoomOut')} (−)`" @click="workspace.zoom(1 / 1.5, undefined, song.duration)"><ZoomOut :size="15" /></button>
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomFit')" :title="t('workspace.zoomFit')" @click="workspace.fit(song.duration)"><Maximize2 :size="14" /></button>
      <button class="btn quiet small icon" :aria-label="t('workspace.zoomIn')" :title="`${t('workspace.zoomIn')} (+)`" @click="workspace.zoom(1.5, undefined, song.duration)"><ZoomIn :size="15" /></button>
    </div>
    <p v-if="player.error" class="meta error" role="alert">{{ player.error }}</p>
  </div>
</template>

<style scoped lang="scss">
.seek { flex: 1; min-width: 90px; accent-color: var(--accent); cursor: pointer; }
.return {
  flex: none;
  gap: 4px;
}

.transport {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 48px;
  padding: 0 12px;
  border-bottom: 1px solid var(--border);
  overflow-x: auto;
  background: var(--panel);
}

.group {
  display: flex;
  align-items: center;
  gap: 4px;
}

.play {
  width: 36px;
  min-height: 34px;
  border-radius: 50%;
}

.clock {
  display: grid;
  min-width: 82px;
  line-height: 1.15;

  strong {
    font-size: 17px;
    font-weight: 600;
  }
}

.speed,
.volume {
  display: flex;
  align-items: center;
  gap: 6px;
}

.input.small {
  width: auto;
  min-height: 28px;
  padding: 2px 26px 2px 8px;
}

.volume input {
  width: 84px;
  accent-color: var(--accent);
}

.zoom {
  margin-left: auto;
}

.error {
  color: var(--danger);
}

@media (max-width: 1100px) {
  .volume,
  .speed .meta {
    display: none;
  }
}
</style>
