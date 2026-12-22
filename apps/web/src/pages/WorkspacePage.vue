<script setup lang="ts">
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import type { Chord, Section } from '@/api/types'
import ResizeHandle from '@/components/common/ResizeHandle.vue'
import CompositionView from '@/composition/CompositionView.vue'
import LanguageView from '@/language/LanguageView.vue'
import VoicesView from '@/voices/VoicesView.vue'
import IntentNav from '@/components/workspace/IntentNav.vue'
import LiveLayers from '@/components/connect/LiveLayers.vue'
import LiveStudioBar from '@/components/connect/LiveStudioBar.vue'
import LabContext from '@/components/studio/LabContext.vue'
import LabHost from '@/components/studio/LabHost.vue'
import WorkspaceRail from '@/components/studio/WorkspaceRail.vue'
import OverviewMap from '@/components/timeline/OverviewMap.vue'
import DetailPanel from '@/components/detail/DetailPanel.vue'
import SidePanel from '@/components/side/SidePanel.vue'
import TimelineView from '@/components/timeline/TimelineView.vue'
import AnalyseDialog from '@/components/workspace/AnalyseDialog.vue'
import AnalysisBanner from '@/components/workspace/AnalysisBanner.vue'
import TourInvite from '@/components/studio/TourInvite.vue'
import ListeningCompanion from '@/components/companion/ListeningCompanion.vue'
import ExportDialog from '@/components/workspace/ExportDialog.vue'
import { findEntry } from '@/manual/content'
import { openTool } from '@/manual/tools'
import IdentityDialog from '@/components/identity/IdentityDialog.vue'
import ReferenceDialog from '@/components/workspace/ReferenceDialog.vue'
import TransportBar from '@/components/workspace/TransportBar.vue'
import WorkspaceHeader from '@/components/workspace/WorkspaceHeader.vue'
import { useShortcuts } from '@/composables/useShortcuts'
import { useWidth } from '@/studio/useLab'
import { useUiBridge } from '@/composables/useUiBridge'
import { navigationQuery, useExplorationUrl } from '@/composables/useExplorationUrl'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore } from '@/stores/exploration'
import { useExperimentsStore } from '@/stores/experiments'
import { useLibraryStore } from '@/stores/library'
import { useListeningStore } from '@/stores/listening'
import { usePlayerStore } from '@/stores/player'
import { useCompanionStore } from '@/stores/companion'
import { useNotebookStore } from '@/stores/notebook'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore, type View } from '@/stores/workspace'
import { formatRange } from '@/utils/time'

const props = defineProps<{ id: string }>()
const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const library = useLibraryStore()
const studio = useStudioStore()
const experiments = useExperimentsStore()
const listening = useListeningStore()
const notebook = useNotebookStore()
const companion = useCompanionStore()
const exploration = useExplorationStore()
const composition = useCompositionStore()
const router = useRouter()
const route = useRoute()
const { t } = useI18n()

const exporting = ref(false)
const referencing = ref(false)
const editingIdentity = ref(false)
const analysing = ref(false)
const loadError = ref<string | null>(null)
const loaded = ref(false)
const compact = ref(window.innerWidth < 900)
const overviewHost = ref<HTMLElement>()
const overviewWidth = useWidth(overviewHost)

const job = computed(() => library.jobFor(props.id))
const stageSignature = computed(() => JSON.stringify(Object.entries(job.value?.stages ?? {}).map(([name, stage]) => [name, stage.status])))
const views = computed<View[]>(() => ['audio', 'midi', 'composition'])
/** Live Studio workspaces add the SynthMate bar and the live layers beside the labs. */
const isLive = computed(() => studio.currentWorkspace?.kind === 'live' && song.project?.sourceType === 'synthmate')
const isListen = computed(() => studio.currentWorkspace?.kind === 'listen')

useUiBridge()
const explorationUrl = useExplorationUrl()
/** The studio column (rail, labs, timeline) belongs to the lab and to learning; the other intents have their views. */
const syntheticNotice = computed(() => song.tracks.find((track) => track.key === 'original')?.warnings[0] ?? t('track.reconstruction'))
const showsStudio = computed(() => exploration.intent === 'lab' || exploration.intent === 'learn')

// The overview opens without the study panel. Preserve the lab's own layout.
const overview = computed(() => exploration.intent === 'composition' || exploration.intent === 'language')
const overviewPanel = ref(false)
const panelOpen = computed({
  get: () => overview.value ? overviewPanel.value : workspace.layout.mentorOpen,
  set: (open: boolean) => {
    if (overview.value) overviewPanel.value = open
    else workspace.layout.mentorOpen = open
  },
})
watch(() => studio.currentScene, scene => {
  if (loaded.value && overview.value) overviewPanel.value = Boolean(scene)
})

async function load(): Promise<void> {
  overviewPanel.value = false
  loaded.value = false
  loadError.value = null
  player.resetForSong()
  workspace.resetForSong()
  companion.reset()
  composition.reset()
  try {
    await Promise.all([song.open(props.id), studio.openProject(props.id)])
    // The last stage may finish during the initial parallel reads, before the job watcher is active.
    if (!song.loadedRun && ['succeeded', 'partial'].includes(job.value?.status ?? '')) await song.refresh()
    overviewPanel.value = false
    exploration.reset()
    explorationUrl.apply()
    void composition.load()
    loaded.value = true
    notebook.openPending(props.id).catch((error: Error) => console.warn('Notebook entry was not reopened', error.message))
    openRequestedTool()
    experiments.load(props.id).catch((error: Error) => console.warn('Experiments were not loaded', error.message))
  } catch (error) {
    loadError.value = (error as Error).message
  }
}

/** «Abrir herramienta» from the manual arrives as ?tool=<entry id>: open it once, then drop the query. */
function openRequestedTool(): void {
  const entry = typeof route.query.tool === 'string' ? findEntry(route.query.tool) : null
  if (!entry) return
  openTool(entry)
  // Keep the navigation state (now «Laboratorio»): an empty query would read back as the default view.
  void router.replace({ query: navigationQuery(exploration.navigation) })
}

function pickSection(section: Section): void {
  workspace.select({ start: section.start, end: section.end })
  studio.inspectorTab = 'element'
}

function pickChord(chord: Chord): void {
  workspace.selectedChordId = chord.id
  workspace.detailTab = 'harmony'
  void player.seek(chord.start)
}

async function retry(stages: string[]): Promise<void> {
  try {
    await library.analyse(props.id, (song.project?.profile as 'light' | 'standard' | 'deep' | null) ?? 'standard', stages)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

function nudge(seconds: number): void {
  void player.seek(Math.min(song.duration, Math.max(0, player.position + seconds)))
}

/** One bar when the meter is known, otherwise two seconds. */
function barLength(): number {
  const downbeats = song.beats.filter((beat) => beat.downbeat)
  return downbeats.length > 1 ? song.duration / downbeats.length : 2
}

async function loopSelection(): Promise<void> {
  if (workspace.selection) {
    await player.setLoop(workspace.selection)
    if (!player.loopEnabled) await player.toggleLoop()
  } else await player.toggleLoop()
}

async function history(direction: 'undo' | 'redo'): Promise<void> {
  if (direction === 'undo' ? !song.history.canUndo : !song.history.canRedo) return
  await song.moveHistory(direction)
  Notify.create({ message: direction === 'undo' ? t('common.undo') : t('common.redo'), timeout: 1200 })
}

useShortcuts({
  ' ': () => {
    listening.cancel()
    void player.toggle()
  },
  l: () => void loopSelection(),
  escape: () => {
    exploration.clearSelection()
    workspace.select(null)
    studio.clearHighlights()
    studio.focus = null
  },
  '+': () => workspace.zoom(1.5, undefined, song.duration),
  '=': () => workspace.zoom(1.5, undefined, song.duration),
  '-': () => workspace.zoom(1 / 1.5, undefined, song.duration),
  '0': () => workspace.fit(song.duration),
  arrowleft: () => nudge(-5),
  arrowright: () => nudge(5),
  'shift+arrowleft': () => nudge(-barLength()),
  'shift+arrowright': () => nudge(barLength()),
  home: () => void player.seek(0),
  '1': () => (workspace.view = 'audio'),
  '2': () => (workspace.view = 'midi'),
  '3': () => (workspace.view = 'composition'),
  'mod+z': () => void history('undo'),
  'mod+shift+z': () => void history('redo'),
})

onBeforeUnmount(() => {
  listening.clear()
  experiments.close()
  player.pause()
})

watch(() => props.id, load, { immediate: true })
// A stage that finishes brings its partial result into view without waiting for the whole analysis.
watch(stageSignature, () => loaded.value && void song.refresh())
watch(() => job.value?.status, (status, previous) => {
  if (previous && ['queued', 'running'].includes(previous) && status && !['queued', 'running'].includes(status)) void song.refresh()
})
</script>

<template>
  <div v-if="loadError" class="state">
    <p class="notice error" role="alert">{{ loadError }}</p>
    <div class="actions">
      <button class="btn" @click="load">{{ t('common.retry') }}</button>
      <button class="btn quiet" @click="router.push('/')">{{ t('workspace.back') }}</button>
    </div>
  </div>
  <div v-else-if="!loaded" class="state"><p class="meta">{{ t('common.loading') }}</p></div>

  <div v-else class="workspace" :class="{ compact }" :style="{ '--header-width': compact ? '132px' : '220px' }">
    <WorkspaceHeader v-model:panel-open="panelOpen" @export="exporting = true" @reference="referencing = true" @reanalyse="analysing = true" @identity="editingIdentity = true" />
    <TransportBar :class="{ docked: overview && !compact }" />
    <AnalysisBanner @retry="retry" @analyse="analysing = true" />
    <TourInvite v-if="exploration.intent === 'learn'" />
    <IntentNav />

    <div class="body">
      <CompositionView v-if="exploration.intent === 'composition'" />
      <VoicesView v-else-if="exploration.intent === 'voices'" />
      <LanguageView v-else-if="exploration.intent === 'language'" />
      <WorkspaceRail v-if="!compact && exploration.intent === 'lab'" />
      <template v-if="!showsStudio" />
      <div v-else-if="!studio.isTimelineWorkspace" class="center studio">
        <div class="viewbar">
          <strong class="panel-title">{{ t(`studio.workspaces.${studio.workspaceId}`) }}</strong>
          <LabContext v-if="exploration.intent === 'lab'" />
          <span v-if="studio.currentScene" class="chip">{{ studio.currentScene.title }}</span>
          <span class="spacer" />
          <span v-if="studio.focus" class="num meta nowrap">{{ t('studio.focus', { range: formatRange(studio.focus) }) }}</span>
          <button v-if="studio.focus" class="btn quiet small" @click="studio.focus = null">{{ t('studio.clearFocus') }}</button>
          <template v-else-if="workspace.selection">
            <span class="num meta nowrap">{{ t('workspace.selection', { range: formatRange(workspace.selection) }) }}</span>
            <button class="btn quiet small" @click="workspace.select(null)">{{ t('workspace.clearSelection') }}</button>
          </template>
          <button class="btn quiet small" :disabled="!studio.sceneStack.length" @click="studio.restoreScene()">{{ t('studio.scene.restore') }}</button>
        </div>
        <LiveStudioBar v-if="isLive" />
        <div ref="overviewHost" class="overview"><OverviewMap :width="overviewWidth" mode="select" /></div>
        <div v-if="isLive" class="labs live-row"><LiveLayers /><LabHost /></div>
        <div v-else-if="isListen" class="labs"><ListeningCompanion /></div>
        <div v-else class="labs"><LabHost /></div>
      </div>
      <div v-else class="center">
        <div class="viewbar">
          <div class="segmented" role="tablist" :aria-label="t('workspace.views.audio')">
            <button v-for="(view, index) in views" :key="view" role="tab" :aria-selected="workspace.view === view" :title="`${index + 1}`" @click="workspace.view = view">
              {{ t(`workspace.views.${view}`) }}
            </button>
          </div>
          <LabContext />
          <span v-if="workspace.view === 'composition'" class="meta hint" :title="t('workspace.compositionHint')">{{ t('workspace.compositionHint') }}</span>
          <span v-if="workspace.view === 'midi' || player.listening === 'midi'" class="meta hint">{{ t('track.reconstruction') }}</span>
          <span v-if="song.isSynthetic" class="chip" :title="syntheticNotice">{{ syntheticNotice }}</span>
          <span class="spacer" />
          <template v-if="workspace.selection">
            <span class="num meta nowrap">{{ t('workspace.selection', { range: formatRange(workspace.selection) }) }}</span>
            <button class="btn quiet small" @click="loopSelection">{{ t('workspace.loopSelection') }}</button>
            <button class="btn quiet small" @click="workspace.select(null)">{{ t('workspace.clearSelection') }}</button>
          </template>
          <span class="history">
            <button class="btn quiet small" :disabled="!song.history.canUndo" :title="`${t('common.undo')} (⌘Z)`" @click="history('undo')">{{ t('common.undo') }}</button>
            <button class="btn quiet small" :disabled="!song.history.canRedo" :title="`${t('common.redo')} (⇧⌘Z)`" @click="history('redo')">{{ t('common.redo') }}</button>
          </span>
        </div>
        <div class="timeline-area">
          <TimelineView @pick-section="pickSection" @pick-chord="pickChord" />
        </div>
        <ResizeHandle
          direction="vertical" :label="t('workspace.detail')" :min="140" :max="560" :value="workspace.layout.detailHeight" invert
          @resize="(value) => (workspace.layout.detailHeight = value)"
        />
        <div class="detail-area" :style="{ height: `${workspace.layout.detailHeight}px` }">
          <DetailPanel />
        </div>
      </div>
      <template v-if="panelOpen">
        <ResizeHandle
          direction="horizontal" :label="t('workspace.mentorOpen')" :min="280" :max="560" :value="workspace.layout.mentorWidth" invert
          @resize="(value) => (workspace.layout.mentorWidth = value)"
        />
        <div class="side-area" :style="{ width: `${workspace.layout.mentorWidth}px` }"><SidePanel /></div>
      </template>
    </div>
    <p v-if="compact" class="notice mobile">{{ t('workspace.mobileNote') }}</p>

    <ExportDialog v-model="exporting" />
    <ReferenceDialog v-model="referencing" />
    <IdentityDialog :project="editingIdentity ? song.project : null" @close="editingIdentity = false" />
    <AnalyseDialog v-model="analysing" />
  </div>
</template>

<style scoped lang="scss">
.workspace {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.docked { order: 1; flex: none; border-top: 1px solid var(--border); min-height: 60px; padding: 0 22px; }
.state {
  display: grid;
  justify-items: start;
  gap: 12px;
  padding: 40px;
}

.body {
  display: flex;
  flex: 1;
  min-height: 0;
}

.center {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.viewbar {
  display: flex;
  flex: none; /* a wrapped second line must not be squeezed by the timeline below */
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  min-width: 0;
  min-height: 40px;
  padding: 4px 12px;
  border-bottom: 1px solid var(--border);
  background: var(--surface);
}

.spacer {
  flex: 1;
}

/* Long notices never push the bar's buttons under the inspector: they shrink with an ellipsis. */
.viewbar .chip {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hint {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nowrap,
.viewbar .btn {
  flex: none;
  white-space: nowrap;
}

.history {
  display: flex;
}

.timeline-area {
  flex: 1;
  min-height: 160px;
}

.studio {
  background: var(--ws);
}

.overview {
  flex: none;
  border-bottom: 1px solid var(--border);
}

.labs {
  flex: 1;
  min-height: 0;
}

.live-row {
  display: grid;
  grid-template-columns: minmax(220px, 280px) 1fr;
  min-width: 0;
}

.detail-area {
  flex: none;
  min-height: 0;
}

.side-area {
  flex: none;
  min-width: 0;
  height: 100%;
}

.mobile {
  display: none;
}

/* Small screens: listen and read. The timeline stays, the side panel moves below it. */
.compact {
  height: auto;
  min-height: 100%;

  .body {
    flex-direction: column;
  }

  .side-area {
    width: 100% !important;
    height: auto;
  }

  .timeline-area {
    height: 360px;
    flex: none;
  }

  .mobile {
    display: flex;
    margin: 8px 12px;
  }

  .viewbar .meta,
  .viewbar .history {
    display: none;
  }
}
</style>
