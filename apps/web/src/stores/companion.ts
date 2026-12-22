/**
 * Listening Companion: the scripts of the open song, the session state (Flow or Focus, seen, hidden, revealed and
 * pinned cues) and the return to the listening after investigating.
 *
 * Flow never changes the audio by itself: no pause, no source, mix, region or speed change. Investigating is a
 * voluntary Focus episode: the exact listening state is saved first and «Continuar escucha» restores it, without
 * overwriting corrections or edits made meanwhile, and without starting sound that was not playing.
 */
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import { direct, neighbour, cueEntry, type CompanionStyle, type ListeningCue } from '@/studio/attention'
import { insightScene } from '@/studio/insightScene'
import { applyScene } from '@/studio/orchestrator'
import type { Presentation } from '@/studio/types'
import { useExplorationStore } from './exploration'
import { useInsightsStore } from './insights'
import { useListeningStore } from './listening'
import { usePlayerStore } from './player'
import { useSongStore } from './song'
import { useStudioStore } from './studio'

export interface ListeningScriptRecord {
  id: string
  projectId: string
  runId: string | null
  title: string
  focus: string
  style: CompanionStyle
  density: string
  generator: 'rules' | 'mentor' | 'user'
  cues: ListeningCue[]
  limitations: string[]
  state: { seen?: string[]; pinned?: string | null; saved?: string[] }
  stale: boolean
  updatedAt: string
}

export type ReturnOption = 'interrupt' | 'current' | 'after' | 'repeat' | 'start'

/** The cue being investigated. The listening state itself lives in the exploration snapshot (one for the app). */
interface FocusSnapshot {
  cueId: string
  /** Whether a scene was pushed (so the view returns through the orchestrator's own stack). */
  pushedScene: boolean
}

export const useCompanionStore = defineStore('companion', () => {
  const player = usePlayerStore()
  const song = useSongStore()
  const studio = useStudioStore()
  const listening = useListeningStore()
  const exploration = useExplorationStore()
  const insights = useInsightsStore()

  const scripts = ref<ListeningScriptRecord[]>([])
  const script = ref<ListeningScriptRecord | null>(null)
  const mode = ref<'flow' | 'focus'>('flow')
  const anticipation = ref(true)
  const narration = ref(false)
  const seen = ref<Set<string>>(new Set())
  const hidden = ref<Set<string>>(new Set())
  const revealed = ref<Set<string>>(new Set())
  const pinned = ref<string | null>(null)
  /** A cue consulted in the navigator: shown without moving the playhead. */
  const browsing = ref<string | null>(null)
  const snapshot = ref<FocusSnapshot | null>(null)
  const busy = ref(false)
  const error = ref<string | null>(null)
  let persistTimer: ReturnType<typeof setTimeout> | undefined

  const cues = computed(() => script.value?.cues ?? [])
  const direction = computed(() =>
    direct(cues.value, player.position, {
      mode: mode.value, style: script.value?.style ?? 'inmersiva', rate: player.rate, anticipation: anticipation.value,
      seen: seen.value, hidden: hidden.value, revealed: revealed.value, pinned: pinned.value,
    }),
  )
  const browsed = computed(() => cues.value.find((cue) => cue.id === browsing.value) ?? null)
  const focusCue = computed(() => cues.value.find((cue) => cue.id === snapshot.value?.cueId) ?? null)

  // --- Scripts ---------------------------------------------------------------------------------

  async function load(projectId: string): Promise<void> {
    try {
      scripts.value = await api.get<ListeningScriptRecord[]>(`/projects/${projectId}/listening-scripts`)
      error.value = null
    } catch (failure) {
      error.value = (failure as Error).message
    }
  }

  function select(record: ListeningScriptRecord): void {
    // A new listening is a new activity: a context left open before (a tour stop, a scene) is kept as it is,
    // so «Investigar» later returns to where this listening was interrupted, not to that older moment.
    exploration.keep()
    script.value = record
    seen.value = new Set(record.state.seen ?? [])
    pinned.value = record.state.pinned ?? null
    hidden.value = new Set()
    revealed.value = new Set()
    browsing.value = null
  }

  async function create(settings: { preset?: string; focus?: string; style?: string; density?: string }): Promise<void> {
    if (!song.id) return
    busy.value = true
    try {
      const record = await api.post<ListeningScriptRecord>(`/projects/${song.id}/listening-scripts`, settings)
      scripts.value = [record, ...scripts.value]
      select(record)
      error.value = null
    } catch (failure) {
      error.value = (failure as Error).message
    } finally {
      busy.value = false
    }
  }

  async function regenerate(): Promise<void> {
    if (!script.value) return
    busy.value = true
    try {
      const record = await api.post<ListeningScriptRecord>(`/listening-scripts/${script.value.id}/regenerate`)
      scripts.value = scripts.value.map((item) => (item.id === record.id ? record : item))
      select(record)
    } catch (failure) {
      error.value = (failure as Error).message
    } finally {
      busy.value = false
    }
  }

  async function remove(id: string): Promise<void> {
    await api.remove(`/listening-scripts/${id}`)
    scripts.value = scripts.value.filter((item) => item.id !== id)
    if (script.value?.id === id) script.value = null
  }

  /** Runtime state is saved apart from the script's cues, a moment after it changes. */
  function persistState(): void {
    const current = script.value
    if (!current) return
    clearTimeout(persistTimer)
    persistTimer = setTimeout(() => {
      api.patch(`/listening-scripts/${current.id}`, { state: { seen: [...seen.value], pinned: pinned.value } })
        .catch((failure: Error) => console.warn('Listening state was not saved', failure.message))
    }, 1500)
  }

  function markSeen(id: string): void {
    if (seen.value.has(id)) return
    seen.value = new Set([...seen.value, id])
    persistState()
  }

  function togglePin(id: string): void {
    pinned.value = pinned.value === id ? null : id
    persistState()
  }

  function hide(id: string): void {
    hidden.value = new Set([...hidden.value, id])
    if (pinned.value === id) pinned.value = null
  }

  function reveal(id: string): void {
    revealed.value = new Set([...revealed.value, id])
  }

  // --- Navigation: consulting, jumping and playing are separate actions ---------------------------

  function browse(step: 1 | -1): void {
    const from = browsed.value?.perceive.start ?? player.position
    browsing.value = neighbour(cues.value, from, step)?.id ?? browsing.value
  }

  async function jumpTo(cue: ListeningCue, play = false): Promise<void> {
    browsing.value = null
    if (play) await player.play(cueEntry(cue))
    else await player.seek(cueEntry(cue))
  }

  // --- Focus and return ---------------------------------------------------------------------------

  function remember(cue: ListeningCue, pushedScene: boolean): void {
    if (snapshot.value) return // already investigating: keep the first point of interruption
    exploration.begin(cue.title, 'investigate')
    snapshot.value = { cueId: cue.id, pushedScene }
    mode.value = 'focus'
  }

  function cueScene(cue: ListeningCue): Presentation {
    const insight = cue.insightId ? insights.byId(cue.insightId) : undefined
    if (insight) return { ...insightScene(song.id, insight), sequence: [] }
    return {
      projectId: song.id, title: cue.title, objective: cue.short, region: cue.loop,
      panes: cue.visualization ? [{ visualization: cue.visualization.visualization, mode: cue.visualization.mode ?? null }] : [],
      split: 'single', highlights: [{ ...cue.phenomenon, trackKeys: cue.tracks, label: cue.title, tone: 'focus' }],
      explanations: cue.long ? [{ text: cue.long, kind: 'interpretation' }] : [], questions: [cue.question],
      inspector: 'explanations',
    }
  }

  /** Open the cue's view, region and evidence in the workspace (no sound starts). */
  async function investigate(cue: ListeningCue): Promise<void> {
    remember(cue, true)
    await applyScene(cueScene(cue))
  }

  /** Loop the cue's range and play it: a user action, so sound may start. */
  async function repeat(cue: ListeningCue): Promise<void> {
    remember(cue, false)
    await player.setLoop(cue.loop)
    if (!player.loopEnabled) await player.toggleLoop()
    await player.play(cue.loop.start)
  }

  /** Solo the cue's layers on a source that can isolate them; with none, say so instead of faking it. */
  async function isolate(cue: ListeningCue): Promise<boolean> {
    const step = cue.listen.find((item) => item.solo?.length)
    if (!step) return false
    remember(cue, false)
    listening.prepare([{ ...step, region: cue.loop }], cue.title)
    await listening.start()
    return true
  }

  /** Play the cue's comparison sequence (for example mix → bass → piano → both → mix). */
  async function compare(cue: ListeningCue): Promise<void> {
    if (!cue.listen.length) return
    remember(cue, false)
    listening.prepare(cue.listen, cue.title)
    await listening.start()
  }

  /** «Continuar escucha»: restore the listening state and resume as chosen. Corrections made meanwhile stay. */
  async function continueListening(option: ReturnOption = 'interrupt'): Promise<void> {
    const saved = snapshot.value
    if (!saved) {
      mode.value = 'flow'
      return
    }
    const cue = cues.value.find((item) => item.id === saved.cueId)
    const current = player.position
    const before = exploration.temporary
    const position = before?.position ?? current
    const playing = before?.wasPlaying ?? false
    listening.clear()
    if (saved.pushedScene) studio.restoreScene()
    snapshot.value = null
    mode.value = 'flow'
    await exploration.restore({ resume: false })
    const target = {
      interrupt: position, current, after: cue?.loop.end ?? current, repeat: cue?.context.start ?? position, start: 0,
    }[option]
    if (playing) await player.play(target)
    else {
      player.pause()
      await player.seek(target)
    }
  }

  function reset(): void {
    clearTimeout(persistTimer)
    scripts.value = []
    script.value = null
    snapshot.value = null
    mode.value = 'flow'
    browsing.value = null
  }

  // «Volver al contexto anterior» in the transport ends the investigation too: no stale focus mode remains.
  watch(() => exploration.temporary, (current) => {
    if (!current && snapshot.value) {
      snapshot.value = null
      mode.value = 'flow'
    }
  })

  return {
    scripts, script, mode, anticipation, narration, seen, hidden, revealed, pinned, browsing, snapshot, busy, error,
    cues, direction, browsed, focusCue,
    load, select, create, regenerate, remove, markSeen, togglePin, hide, reveal, browse, jumpTo,
    investigate, repeat, isolate, compare, continueListening, reset,
  }
})
