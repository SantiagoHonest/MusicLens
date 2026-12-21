<script setup lang="ts">
/** Live Studio connection bar: link state, revision, SynthMate's playhead, transport and the six modes. */
import { Play, Square } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useConnectStore } from '@/stores/connect'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { barBeat, positionNow } from '@/studio/live'

const connect = useConnectStore()
const song = useSongStore()
const studio = useStudioStore()
const { t } = useI18n()

const now = ref(performance.now())
let frame = 0

const link = computed(() => connect.linkFor(song.id))
const native = computed(() => connect.native)
const liveModes = computed(() => studio.workspaces.filter((item) => item.kind === 'live'))
const stale = computed(() => native.value && native.value.analysedRevision !== null && native.value.analysedRevision !== native.value.latestRevision)
const position = computed(() => {
  const current = link.value ? connect.transportOf(link.value) : null
  if (!current) return null
  const seconds = positionNow(current.transport, current.receivedAt, now.value)
  return { playing: current.transport.state === 'playing', bpm: current.transport.bpm, ...barBeat(seconds, current.transport.bpm, current.transport.timeSignature) }
})
const canPlay = computed(() => Boolean(link.value?.permissions.includes('control.playback')))

async function transport(command: 'transport.play' | 'transport.stop'): Promise<void> {
  if (!link.value) return
  const outcome = await connect.send(command, {}, link.value.sessionId)
  if (!outcome.executed) Notify.create({ type: 'warning', message: outcome.reason ?? t(`connect.status.${outcome.status}`) })
}

/** Redraw the playhead while playing; idle otherwise. */
function animate(): void {
  now.value = performance.now()
  frame = requestAnimationFrame(animate)
}

onMounted(() => {
  connect.openFeed()
  if (song.id) void connect.loadNative(song.id)
  frame = requestAnimationFrame(animate)
})
onBeforeUnmount(() => cancelAnimationFrame(frame))
</script>

<template>
  <div class="live-bar">
    <span class="state" :class="{ on: link }">
      <span class="dot" aria-hidden="true" />
      {{ link ? t('connect.live.connected') : t('connect.live.disconnected') }}
    </span>
    <span v-if="native" class="chip num">{{ t('connect.live.revision', { latest: native.latestRevision }) }}</span>
    <span v-if="stale" class="meta">{{ t('connect.live.stale', { analysed: native?.analysedRevision }) }}</span>
    <span v-if="position" class="num meta">{{ position.bpm }} BPM · {{ t('connect.live.position', { bar: position.bar, beat: position.beat }) }}</span>
    <template v-if="link">
      <button class="btn quiet small icon" :disabled="!canPlay" :title="canPlay ? t('connect.live.play') : t('connect.live.noPermission', { permission: 'control.playback' })" @click="transport('transport.play')">
        <Play :size="14" aria-hidden="true" /><span class="visually-hidden">{{ t('connect.live.play') }}</span>
      </button>
      <button class="btn quiet small icon" :disabled="!canPlay" :title="t('connect.live.stop')" @click="transport('transport.stop')">
        <Square :size="14" aria-hidden="true" /><span class="visually-hidden">{{ t('connect.live.stop') }}</span>
      </button>
    </template>
    <span class="spacer" />
    <div class="segmented" role="tablist" :aria-label="t('connect.live.modes')">
      <button
        v-for="mode in liveModes" :key="mode.id" role="tab" :aria-selected="studio.workspaceId === mode.id"
        @click="studio.openWorkspace(mode.id)"
      >
        {{ t(`connect.live.mode.${mode.id}`) }}
      </button>
    </div>
  </div>
  <p v-if="!link" class="meta hint">{{ t('connect.live.disconnectedHint') }}</p>
</template>

<style scoped lang="scss">
.live-bar { display: flex; align-items: center; flex-wrap: wrap; gap: var(--space-2); padding: var(--space-1) var(--space-3); border-bottom: 1px solid var(--border); background: var(--panel-1); }
.state { display: inline-flex; align-items: center; gap: 6px; font-size: var(--font-s); color: var(--text-2); .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-3); } &.on { color: var(--text); .dot { background: var(--success); } } }
.spacer { flex: 1; }
.hint { margin: 0; padding: 2px var(--space-3); }
</style>
