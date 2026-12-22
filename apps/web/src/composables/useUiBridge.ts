/**
 * Bridge between this window and the mentor / MCP clients: publishes what the user sees (workspace, panes,
 * selection, playback, scene, experiment, learning step) and applies the commands they send through the
 * Scene Orchestrator. Every command gets an acknowledgement with what was really applied.
 */
import { Notify } from 'quasar'
import { onBeforeUnmount, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { API, api, followStudio, layerSpec } from '@/api/client'
import { useCompanionStore } from '@/stores/companion'
import { useExperimentsStore } from '@/stores/experiments'
import { useLearningStore } from '@/stores/learning'
import { useListeningStore } from '@/stores/listening'
import { useResearchStore } from '@/stores/research'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import { listeningState } from '@/studio/listeningCommands'
import { applyCommand } from '@/studio/orchestrator'
import type { CommandOutcome, UiCommand } from '@/studio/types'

const sessionId = crypto.randomUUID()
const HEARTBEAT_MS = 15000
/** Commands that change only what is shown are not announced: a toast for each would be noise. */
const QUIET = new Set(['highlight.clear', 'visualization.params', 'reveal', 'cancel'])

export function useUiBridge(): void {
  const song = useSongStore()
  const player = usePlayerStore()
  const workspace = useWorkspaceStore()
  const studio = useStudioStore()
  const experiments = useExperimentsStore()
  const learning = useLearningStore()
  const listening = useListeningStore()
  const companion = useCompanionStore()
  const research = useResearchStore()
  const { t } = useI18n()
  let source: EventSource | null = null
  let heartbeat: ReturnType<typeof setInterval> | undefined
  let pending: ReturnType<typeof setTimeout> | undefined

  function state() {
    const selection = workspace.selection
      ? { ...workspace.selection, trackKeys: workspace.selectedTrackKeys, chordId: workspace.selectedChordId }
      : { trackKeys: workspace.selectedTrackKeys.length ? workspace.selectedTrackKeys : [...player.soloed] }
    return {
      projectId: song.id || null,
      selection,
      position: Math.round(player.position * 100) / 100,
      view: studio.workspaceId,
      workspace: { id: studio.workspaceId, layers: layerSpec.value, followStudio: followStudio.value, split: studio.split, panes: studio.panes, inspector: studio.inspectorTab },
      playback: {
        playing: player.playing, source: player.listening, solo: [...player.soloed], mute: [...player.muted], rate: player.rate,
        loop: player.loopEnabled ? player.loop : null, mentorMayPlay: studio.mentorPlayback === 'allow',
        sequence: listening.steps.length ? { title: listening.title, steps: listening.steps.length, running: listening.running } : null,
      },
      focus: studio.focus,
      scene: studio.currentScene ? { ...studio.currentScene, highlights: studio.highlights.length, stack: studio.sceneStack.length } : null,
      experiment: experiments.current ? { id: experiments.current.id, type: experiments.current.type, side: experiments.side } : null,
      learning: learning.session ? { sessionId: learning.session.id, pathId: learning.session.pathId, current: learning.session.current } : null,
      listeningSession: listeningState(),
      research: research.current
        ? { sessionId: research.current.id, title: research.current.title, status: research.current.status,
            openHypotheses: research.hypotheses.filter((h) => !['supported', 'contradicted', 'user-reviewed'].includes(h.status)).length }
        : null,
    }
  }

  function publish(): void {
    clearTimeout(pending)
    pending = setTimeout(async () => {
      try {
        await api.put(`/ui/${sessionId}`, state())
      } catch (error) {
        console.warn('Window state was not published', error)
      }
    }, 250)
  }

  function announce(command: UiCommand, outcome: CommandOutcome): void {
    if (QUIET.has(command.action)) return
    if (!outcome.ok) {
      Notify.create({ type: 'warning', message: t('studio.bridge.failed', { reason: outcome.reason ?? '' }), timeout: 3000 })
      return
    }
    const key = outcome.status === 'prepared' ? 'studio.bridge.prepared' : 'studio.bridge.applied'
    Notify.create({ message: t(key, { action: t(`studio.bridge.actions.${command.action}`, command.action) }), timeout: 2200 })
  }

  async function handle(command: UiCommand): Promise<void> {
    let outcome: CommandOutcome
    try {
      outcome = await applyCommand(command)
    } catch (error) {
      outcome = { ok: false, status: 'failed', reason: (error as Error).message }
    }
    announce(command, outcome)
    try {
      await api.post(`/ui/commands/${command.id}/ack`, outcome)
    } catch (error) {
      console.warn('Command acknowledgement failed', error)
    }
    publish()
  }

  function connect(): void {
    source = new EventSource(`${API}/ui/${sessionId}/commands`)
    source.onmessage = (event) => void handle(JSON.parse(event.data) as UiCommand)
  }

  onMounted(() => {
    connect()
    publish()
    heartbeat = setInterval(publish, HEARTBEAT_MS)
  })
  onBeforeUnmount(() => {
    source?.close()
    clearInterval(heartbeat)
  })
  watch(
    () => [song.id, workspace.selection, workspace.selectedTrackKeys, player.soloed, player.playing, studio.workspaceId,
      studio.panes, studio.focus, studio.currentScene, experiments.side, learning.session?.current, listening.running,
      companion.script?.id, companion.mode, companion.direction.cue?.id, companion.browsing, research.currentId,
      research.hypotheses.length],
    publish,
  )
}
