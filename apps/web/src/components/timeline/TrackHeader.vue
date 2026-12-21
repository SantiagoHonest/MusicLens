<script setup lang="ts">
import { ChevronDown, ChevronUp, TriangleAlert } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Track } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { familyColor, trackColor } from '@/utils/music'

const props = defineProps<{ track: Track; height: number }>()
const emit = defineEmits<{ editFunctions: [track: Track] }>()
const player = usePlayerStore()
const song = useSongStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const sources = computed(() => Object.entries(props.track.noteSources))
const tall = computed(() => workspace.layout.tall.includes(props.track.key))
const muted = computed(() => player.muted.has(props.track.key))
const soloed = computed(() => player.soloed.has(props.track.key))
const audible = computed(() => player.levelOf(props.track) > 0)
const level = computed(() => player.levels[props.track.key] ?? 0.85)
const residual = computed(() => props.track.activity.presence === 'residual')
const roleTitle = computed(() =>
  props.track.roles.map((role) => `${t(`roles.${role.role}`)}: ${role.reasons.join('; ')}`).join('\n') || t('workspace.unknownRole'),
)
const warningText = computed(() => [...props.track.warnings, ...(residual.value ? [t('track.residual')] : [])].join('\n'))
const selected = computed(() => workspace.detailTrackKey === props.track.key)

function sourceLabel(source: string): string {
  const [name, program] = source.split(':')
  const base = t(`track.sources.${name}`, name ?? source)
  return program ? `${base} · ${program}` : base
}

function chooseSource(event: Event): void {
  void song.setTrackSource(props.track.key, (event.target as HTMLSelectElement).value)
}
</script>

<template>
  <div
    class="header" :class="{ selected, quiet: !audible }" data-help="control.track" :data-ctx-track="track.key" :data-ctx-label="track.label" :style="{ height: `${height}px`, '--role': trackColor(track) }"
    @click="workspace.detailTrackKey = track.key"
  >
    <div class="top">
      <span class="swatch" aria-hidden="true" />
      <strong class="name" :title="track.label">{{ track.label }}</strong>
      <TriangleAlert v-if="warningText" :size="13" class="warn" :aria-label="warningText"><title>{{ warningText }}</title></TriangleAlert>
      <span class="buttons" @click.stop>
        <button class="btn small icon ms" :aria-pressed="muted" :aria-label="`${t('track.mute')} ${track.label}`" :title="t('track.mute')" @click="player.toggleMute(track)">M</button>
        <button class="btn small icon ms" :aria-pressed="soloed" :aria-label="`${t('track.solo')} ${track.label}`" :title="`${t('track.solo')} (⌥ clic: solo exclusivo)`" @click="player.toggleSolo(track, $event.altKey)">S</button>
      </span>
    </div>
    <button
      v-if="track.key !== 'original'" type="button" class="roles" data-help="control.functions" :title="`${roleTitle}\n${t('functionEditor.open')}`"
      :aria-label="t('functionEditor.openFor', { name: track.label })" @click.stop="emit('editFunctions', track)"
    >
      <span v-for="fn in track.functions.slice(0, 2)" :key="fn.function" class="chip" :title="fn.reasons.join(' · ')"><span class="dot" :style="{ background: familyColor(fn.family) }" />{{ t(`functions.${fn.function}`) }}</span>
      <span v-if="!track.functions.length" class="meta">{{ t('functionEditor.none') }}</span>
    </button>
    <div v-if="height > 50" class="controls" @click.stop>
      <select v-if="sources.length > 1" class="input source" :value="track.activeSource ?? ''" :aria-label="`${t('track.source')} · ${track.label}`" @change="chooseSource">
        <option v-for="[source, count] in sources" :key="source" :value="source">{{ sourceLabel(source) }} · {{ count }}</option>
      </select>
      <span v-else-if="sources.length" class="meta">{{ sourceLabel(sources[0]![0]) }}</span>
      <input
        type="range" min="0" max="1" step="0.01" :value="level" :aria-label="t('track.volume', { name: track.label })"
        @input="player.setLevel(track, Number(($event.target as HTMLInputElement).value))"
      />
    </div>
    <button class="btn quiet small icon expand" :aria-label="tall ? t('track.collapse') : t('track.expand')" @click.stop="workspace.toggleTall(track.key)">
      <ChevronUp v-if="tall" :size="13" /><ChevronDown v-else :size="13" />
    </button>
  </div>
</template>

<style scoped lang="scss">
.header {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 5px 8px 4px 10px;
  overflow: hidden;
  border-bottom: 1px solid var(--border);
  background: var(--surface);
  box-shadow: inset 3px 0 0 var(--role);
  cursor: pointer;

  &.selected {
    background: var(--accent-soft);
  }

  &.quiet .name {
    color: var(--text-2);
  }
}

.top,
.roles,
.controls {
  flex: none;
}

.top {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.swatch {
  display: none;
}

.name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.warn {
  flex: none;
  color: var(--warning);
}

.buttons {
  display: flex;
  gap: 2px;
}

.ms {
  width: 22px !important;
  min-height: 20px !important;
  font-size: 10px;
  font-weight: 700;
}

.roles {
  display: flex;
  gap: 4px;
  min-width: 0;
  overflow: hidden;
  padding: 0;
  border: 0;
  border-radius: var(--radius-s);
  background: none;
  text-align: left;
  cursor: pointer;

  &:hover .chip {
    border-color: var(--border-strong);
  }

  .chip {
    padding: 0 6px;
    font-size: 10px;
  }
}

.controls {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;

  .source {
    min-height: 24px;
    padding: 1px 22px 1px 6px;
    font-size: 11px;
  }

  input[type='range'] {
    width: 60px;
    accent-color: var(--accent);
  }
}

.expand {
  position: absolute;
  right: 4px;
  bottom: 2px;
  width: 20px !important;
  min-height: 18px !important;
  opacity: 0;
}

.header:hover .expand,
.expand:focus-visible {
  opacity: 1;
}
</style>
