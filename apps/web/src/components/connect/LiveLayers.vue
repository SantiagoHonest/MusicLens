<script setup lang="ts">
/** SynthMate layers in the Live Studio: configured function, live notes, and monitoring commands. */
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Track } from '@/api/types'
import ProvenanceBadge from '@/components/connect/ProvenanceBadge.vue'
import { useConnectStore } from '@/stores/connect'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { layerIdOf, recentNotes } from '@/studio/live'
import { cssColor, prepareCanvas, withAlpha } from '@/utils/canvas'
import { trackColor } from '@/utils/music'

const WINDOW_MS = 8000
const ROW = 22

const connect = useConnectStore()
const song = useSongStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const canvas = ref<HTMLCanvasElement | null>(null)
const soloed = ref<string | null>(null)
let frame = 0

const layers = computed<Track[]>(() => song.tracks.filter((track) => track.key.startsWith('sm:')))
const link = computed(() => connect.linkFor(song.id))
const canControl = computed(() => Boolean(link.value?.permissions.includes('control.playback')))
const liveNotes = computed(() => (link.value ? recentNotes(connect.notes[link.value.sessionId] ?? [], WINDOW_MS) : []))

function configured(track: Track): string | null {
  const native = track.functions.find((entry) => entry.basis === 'native')
  return native ? native.label : null
}

async function command(name: string, params: Record<string, unknown>): Promise<void> {
  if (!link.value) return
  const outcome = await connect.send(name, params, link.value.sessionId)
  if (!outcome.executed) Notify.create({ type: 'warning', message: outcome.reason ?? t(`connect.status.${outcome.status}`) })
}

function toggleSolo(track: Track): void {
  const on = soloed.value !== track.key
  soloed.value = on ? track.key : null
  void command('layer.solo', { layerId: layerIdOf(track.key), on })
}

/** Notes of the last seconds as short marks, one row per layer, newest at the right edge. */
function draw(): void {
  const element = canvas.value
  if (!element) return
  const width = element.clientWidth
  const context = prepareCanvas(element, width, Math.max(ROW, layers.value.length * ROW))
  context.fillStyle = cssColor('--panel-2')
  context.fillRect(0, 0, width, layers.value.length * ROW)
  const notes = liveNotes.value
  if (!notes.length) return
  const newest = Math.max(...notes.map((note) => note.audioTimeMs))
  layers.value.forEach((track, row) => {
    context.fillStyle = withAlpha(cssColor(trackColor(track)), 0.9)
    for (const note of notes) {
      if (note.layerId !== layerIdOf(track.key)) continue
      const x = width - ((newest - note.audioTimeMs) / WINDOW_MS) * width
      const y = row * ROW + ROW - 4 - ((note.pitch % 24) / 24) * (ROW - 8)
      context.fillRect(x, y, 3, 3)
    }
  })
}

onMounted(() => {
  const loop = () => {
    draw()
    frame = requestAnimationFrame(loop)
  }
  frame = requestAnimationFrame(loop)
})
onBeforeUnmount(() => cancelAnimationFrame(frame))

watch(layers, draw)
</script>

<template>
  <aside class="live-layers">
    <h3 class="panel-title">{{ t('connect.live.layers') }}</h3>
    <div class="rows">
      <div class="names">
        <div v-for="track in layers" :key="track.key" class="layer" @click="workspace.select(workspace.selection, [track.key])">
          <span class="family-dot" :style="{ background: trackColor(track) }" />
          <span class="name">{{ track.label }}</span>
          <span v-if="configured(track)" class="chip" :title="configured(track) ?? ''">{{ configured(track) }}</span>
          <ProvenanceBadge v-if="configured(track)" provenance="native-configured" />
          <span class="actions" @click.stop>
            <button class="btn quiet small" :disabled="!canControl" :aria-pressed="soloed === track.key" @click="toggleSolo(track)">S</button>
            <button class="btn quiet small" :disabled="!canControl" :title="t('connect.live.audition')" @click="command('patch.audition', { layerId: layerIdOf(track.key) })">♪</button>
          </span>
        </div>
      </div>
    </div>
    <h3 class="panel-title">{{ t('connect.live.notesTitle') }}</h3>
    <canvas ref="canvas" class="notes" :aria-label="t('connect.live.notesTitle')" />
    <p v-if="!liveNotes.length" class="meta">{{ t('connect.live.noNotes') }}</p>
    <template v-if="connect.native?.timeline?.assumptions.length">
      <h3 class="panel-title">{{ t('connect.live.assumptions') }}</h3>
      <ul class="assumptions"><li v-for="item in connect.native.timeline.assumptions" :key="item" class="meta">{{ item }}</li></ul>
    </template>
    <ul v-if="connect.commands.length" class="commands">
      <li v-for="item in connect.commands.slice(0, 4)" :key="item.commandId" class="meta">
        {{ t('connect.live.lastCommand', { command: item.command, status: t(`connect.status.${item.status}`) }) }}
      </li>
    </ul>
  </aside>
</template>

<style scoped lang="scss">
.live-layers { display: flex; flex-direction: column; gap: var(--space-2); width: 260px; flex: none; padding: var(--space-2); border-right: 1px solid var(--border); background: var(--panel-1); overflow-y: auto; }
.layer { display: flex; align-items: center; gap: 6px; height: 28px; cursor: pointer; .name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .actions { display: flex; gap: 2px; } }
.notes { width: 100%; border-radius: var(--radius-s); }
.assumptions, .commands { margin: 0; padding-left: var(--space-3); }
</style>
