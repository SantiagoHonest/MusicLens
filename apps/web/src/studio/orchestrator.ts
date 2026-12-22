/**
 * Scene Orchestrator: applies an AnalysisPresentation (or a single interface command) to the studio, and reports
 * exactly what was applied. Playback requested by the mentor is only *prepared* unless the user allowed it.
 * Scenes are declarative data: nothing here evaluates code that comes from a presentation.
 */
import { api, followStudio, layerSpec } from '@/api/client'
import { useExperimentsStore } from '@/stores/experiments'
import { useExplorationStore, type Depth } from '@/stores/exploration'
import { useListeningStore } from '@/stores/listening'
import { useLearningStore } from '@/stores/learning'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import type { CommandOutcome, ExperimentRecord, Highlight, ListenStep, Presentation, SceneView, Source, UiCommand } from './types'

type Args = Record<string, unknown>

function stores() {
  return {
    song: useSongStore(), player: usePlayerStore(), workspace: useWorkspaceStore(), studio: useStudioStore(),
    listening: useListeningStore(), experiments: useExperimentsStore(), learning: useLearningStore(),
  }
}

const ok = (applied: Args = {}, status: CommandOutcome['status'] = 'applied'): CommandOutcome => ({ ok: true, status, applied })
const fail = (reason: string): CommandOutcome => ({ ok: false, status: 'failed', reason })

function mentorMayPlay(): boolean {
  return useStudioStore().mentorPlayback === 'allow'
}

/** Prepare listening steps; start them only with permission. The answer says whether anything sounded. */
async function listen(steps: ListenStep[], title: string | null, autoplay: boolean): Promise<CommandOutcome> {
  const { listening } = stores()
  listening.prepare(steps, title)
  if (autoplay && mentorMayPlay()) {
    void listening.start()
    return ok({ steps: steps.length, played: true })
  }
  return ok({ steps: steps.length, played: false }, 'prepared')
}

function focusRegion(start: number, end: number): void {
  const { studio, workspace, song } = stores()
  studio.focus = { start, end }
  workspace.reveal({ start, end }, song.duration)
}

function applyMix(mix: NonNullable<Presentation['mix']>): Args {
  const { player } = stores()
  if (mix.source === 'stems' && player.canUseStems) player.listening = 'stems'
  else if (mix.source === 'midi' && player.canUseMidi) player.listening = 'midi'
  else if (mix.source === 'original') player.listening = 'original'
  if (mix.solo) player.soloKeys(mix.solo)
  if (mix.mute) player.muted = new Set(mix.mute)
  for (const [key, gain] of Object.entries(mix.gains ?? {})) player.levels = { ...player.levels, [key]: gain }
  if (mix.filter !== undefined) player.setFilter(mix.filter ?? null)
  return { source: player.listening, solo: [...player.soloed], mute: [...player.muted] }
}

/** Apply a whole scene. The previous view is pushed on the scene stack so `scene.restore` can bring it back. */
/** A scene on the semantic views: the same map and inspector the user works with, with the scene's emphasis. */
function applyView(view: SceneView): SceneView {
  const exploration = useExplorationStore()
  exploration.applyNavigation({
    intent: view.intent ?? 'composition', depth: Math.min(5, Math.max(1, view.depth ?? 1)) as Depth,
    elementId: view.elementIds?.length === 1 ? view.elementIds[0]! : null, regionId: view.regionId ?? null,
    compare: view.compare ?? null, ideaId: view.ideaId ?? null, appearance: null,
  })
  if (view.layers?.length) exploration.setLayers(view.layers)
  exploration.emphasis = view.elementIds?.length ? view.elementIds : null
  return view
}

export async function applyScene(scene: Presentation): Promise<CommandOutcome> {
  const { studio, workspace, player, experiments } = stores()
  const applied: Args = {}
  useExplorationStore().begin(scene.title, 'scene')
  studio.pushScene(scene.title)
  studio.currentScene = {
    id: scene.id ?? null, title: scene.title, objective: scene.objective ?? '',
    explanations: scene.explanations ?? [], questions: scene.questions ?? [], actions: scene.actions ?? [],
  }
  if (scene.view) applied.view = applyView(scene.view)
  else if (scene.workspace && studio.openWorkspace(scene.workspace)) applied.workspace = scene.workspace
  if (scene.panes?.length) {
    studio.setLayout(scene.split ?? (scene.panes.length > 1 ? 'horizontal' : 'single'), scene.panes)
    applied.panes = scene.panes.map((pane) => pane.visualization)
  }
  if (scene.region) {
    focusRegion(scene.region.start, scene.region.end)
    applied.region = scene.region
  }
  if (scene.selection) {
    workspace.select(scene.region ?? workspace.selection, scene.selection.trackKeys ?? [])
    if (scene.selection.chordId) workspace.selectedChordId = scene.selection.chordId
    applied.selection = scene.selection
  }
  studio.setHighlights(scene.highlights ?? [], scene.dimOthers ?? false)
  studio.annotations = scene.annotations ?? []
  if (scene.mix) applied.mix = applyMix(scene.mix)
  if (scene.loop && scene.region) {
    await player.setLoop(scene.region)
    applied.loop = true
  }
  if (scene.experiment) {
    try {
      await experiments.create(scene.projectId, scene.experiment.type, scene.experiment.params ?? {}, scene.experiment.title ?? undefined)
      applied.experiment = scene.experiment.type
    } catch (error) {
      applied.experimentError = (error as Error).message
    }
  }
  if (scene.inspector) studio.inspectorTab = scene.inspector
  else if (scene.explanations?.length) studio.inspectorTab = 'explanations'
  studio.schedulePersist()
  if (scene.interactive) window.dispatchEvent(new CustomEvent('musiclens:studio', { detail: scene }))
  if (scene.sequence?.length) {
    const outcome = await listen(scene.sequence, scene.title, true)
    applied.sequence = outcome.applied
    return { ok: true, status: outcome.status, applied }
  }
  if (scene.id) void api.post(`/presentations/${scene.id}/presented`).catch((error: Error) => console.warn(error.message))
  return ok(applied)
}

export function restoreScene(): CommandOutcome {
  const { studio, listening } = stores()
  listening.clear()
  const exploration = useExplorationStore()
  const restored = studio.restoreScene()
  // The scene stack restores the layout; the exploration snapshot restores mix, position and navigation too.
  if (exploration.temporary?.kind === 'scene') void exploration.restore({ resume: false })
  return restored ? ok({ restored: true }) : fail('No hay ninguna escena anterior que restaurar.')
}

// --- Single commands ----------------------------------------------------------------------------

function num(value: unknown, fallback = 0): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback
}

function strings(value: unknown): string[] {
  return Array.isArray(value) ? value.map(String) : []
}

function regionOf(args: Args): { start: number; end: number } {
  return { start: num(args.start), end: num(args.end, num(args.start) + 8) }
}

async function transport(action: string, args: Args): Promise<CommandOutcome> {
  const { player, listening } = stores()
  if (action === 'transport.play') {
    const region = regionOf(args)
    const step: ListenStep = { label: 'Escucha', region, source: (args.source as Source) ?? null, repeat: args.loop ? 2 : 1 }
    return listen([step], null, true)
  }
  if (action === 'transport.pause' || action === 'transport.stop') {
    listening.cancel()
    if (action === 'transport.stop') player.stop()
    else player.pause()
    return ok()
  }
  if (action === 'transport.seek') {
    await player.seek(num(args.time))
    return ok({ time: num(args.time) })
  }
  if (action === 'transport.loop') {
    await player.setLoop(regionOf(args))
    focusRegion(num(args.start), num(args.end))
    return ok({ loop: regionOf(args), played: false })
  }
  await player.setRate(num(args.rate, 1))
  return ok({ rate: player.rate })
}

function mix(action: string, args: Args): CommandOutcome {
  const { player } = stores()
  if (action === 'mix.source') return ok(applyMix({ source: args.source as Source }))
  if (action === 'mix.solo') return ok(applyMix({ solo: strings(args.trackKeys) }))
  if (action === 'mix.mute') return ok(applyMix({ mute: strings(args.trackKeys) }))
  if (action === 'mix.gain') {
    player.levels = { ...player.levels, [String(args.trackKey)]: num(args.gain, 1) }
    return ok({ trackKey: args.trackKey, gain: args.gain })
  }
  player.soloKeys([])
  player.muted = new Set()
  player.levels = {}
  player.setFilter(null)
  return ok({ restored: true })
}

async function audition(action: string, args: Args): Promise<CommandOutcome> {
  const { song } = stores()
  if (action === 'audition.sequence') {
    const steps = (args.steps as ListenStep[] | undefined) ?? []
    return listen(steps, null, Boolean(args.autoplay))
  }
  if (action === 'audition.band') {
    const low = num(args.low, 20)
    const high = num(args.high, 20000)
    const centre = Math.sqrt(low * high)
    const step: ListenStep = {
      label: `${Math.round(low)}–${Math.round(high)} Hz`, region: regionOf(args), source: args.trackKey ? 'stems' : 'original',
      solo: args.trackKey ? [String(args.trackKey)] : [], filter: { type: 'bandpass', frequency: centre, q: centre / Math.max(high - low, 1) },
    }
    return listen([step], null, true)
  }
  if (action === 'audition.voice') {
    const keys = [...new Set(strings(args.voiceIds).map((id) => id.split('#')[0]!))]
    return listen([{ label: 'Voces', region: regionOf(args), source: 'midi', solo: keys }], null, true)
  }
  if (action === 'audition.chord') {
    const chord = song.chords.find((item) => item.id === args.chordId)
    if (!chord) return fail('Ese acorde no está en la canción.')
    return listen([{ label: chord.label, region: { start: chord.start, end: chord.end }, source: 'original' }], null, true)
  }
  return fail('La escucha de notas sueltas no está disponible en esta ventana; usa una región de la canción.')
}

async function experiment(action: string, args: Args): Promise<CommandOutcome> {
  const { experiments, studio } = stores()
  const record = args.experiment as ExperimentRecord | undefined
  if (!record) return fail('Falta el experimento.')
  experiments.open(record)
  if (!studio.isTimelineWorkspace && studio.workspaceId !== 'experiment') studio.inspectorTab = 'element'
  if (action === 'experiment.open') return ok({ experimentId: record.id, played: false })
  if (action === 'experiment.preview' || action === 'experiment.apply') {
    experiments.applyVariant()
    return ok({ experimentId: record.id, side: 'variant', played: false }, action === 'experiment.preview' ? 'prepared' : 'applied')
  }
  if (action === 'experiment.reset') {
    experiments.reset()
    return ok({ experimentId: record.id, side: 'original' })
  }
  // experiment.compare: A (original) then B (variant), prepared as a sequence the user starts.
  experiments.applyOriginal()
  return ok({ experimentId: record.id, compare: true, played: false }, 'prepared')
}

function view(action: string, args: Args): CommandOutcome {
  const { studio, workspace, song } = stores()
  switch (action) {
    case 'workspace.open':
      return studio.openWorkspace(String(args.workspace)) ? ok({ workspace: args.workspace }) : fail('Ese espacio de trabajo no existe.')
    case 'visualization.open': {
      const pane = args.slot === 'secondary' ? 1 : 0
      const opened = studio.openVisualization(String(args.visualization), { pane, mode: (args.mode as string) ?? null, params: (args.params as Args) ?? {} })
      return opened ? ok({ visualization: args.visualization, pane }) : fail('Esa visualización no existe.')
    }
    case 'layout.set':
      studio.setLayout(args.split as 'single', strings(args.panes).map((id) => ({ visualization: id })))
      return ok({ split: args.split, panes: args.panes })
    case 'focus.region':
      focusRegion(num(args.start), num(args.end))
      return ok({ region: regionOf(args) })
    case 'select.tracks':
      workspace.select(workspace.selection, strings(args.trackKeys))
      return ok({ trackKeys: args.trackKeys })
    case 'select.voices':
      studio.setHighlights([{ start: 0, end: song.duration, voiceIds: strings(args.voiceIds), tone: 'focus' }], true)
      return ok({ voiceIds: args.voiceIds })
    case 'select.motif': {
      const done = studio.openVisualization('motif-dna', { params: { motifId: args.motifId } })
      return done ? ok({ motifId: args.motifId }) : fail('No se pudo abrir Motif DNA.')
    }
    case 'highlight.set':
      studio.setHighlights((args.items as Highlight[]) ?? [], Boolean(args.dimOthers))
      return ok({ items: ((args.items as unknown[]) ?? []).length })
    case 'highlight.clear':
      studio.clearHighlights()
      return ok()
    case 'annotate':
      studio.annotations = [...studio.annotations, { start: num(args.start), end: num(args.end), text: String(args.text), trackKey: (args.trackKey as string) ?? null }]
      return ok({ annotations: studio.annotations.length })
    case 'visualization.mode':
    case 'visualization.params': {
      const index = studio.panes.findIndex((pane) => pane.visualization === args.visualization)
      if (index < 0) return fail('Esa visualización no está abierta.')
      studio.updatePane(index, action === 'visualization.mode' ? { mode: String(args.mode) } : { params: (args.params as Args) ?? {} })
      return ok({ visualization: args.visualization })
    }
    case 'comparison.show': {
      const [a, b] = [args.a as number[], args.b as number[]]
      workspace.compareA = { start: a[0]!, end: a[1]! }
      workspace.compareB = { start: b[0]!, end: b[1]! }
      studio.openVisualization(String(args.visualization ?? 'evolution'), { params: { regions: [workspace.compareA, workspace.compareB] } })
      return ok({ a, b })
    }
    case 'anatomy.expand':
    case 'anatomy.collapse': {
      const done = studio.openVisualization('exploded', { params: { depth: num(args.depth, action === 'anatomy.expand' ? 4 : 1) } })
      return done ? ok({ depth: args.depth }) : fail('No se pudo abrir la vista despiezada.')
    }
    case 'reveal':
      return ok({ kind: args.kind, ids: args.ids })
    default:
      return fail(`Acción desconocida: ${action}`)
  }
}

/** Entry point for every interface command coming from the bus. */
export async function applyCommand(command: UiCommand): Promise<CommandOutcome> {
  const { action } = command
  const args = command.arguments
  if (command.expiresAt && Date.now() / 1000 > command.expiresAt) return { ok: false, status: 'expired', reason: 'La orden llegó tarde.' }
  if (action === 'layer.activate') {
    if (!followStudio.value) return fail('Activa el seguimiento de capas en Studio.')
    const before = layerSpec.value
    try {
      layerSpec.value = String(args.spec ?? '')
      await stores().song.refresh()
      return ok({ layer: layerSpec.value })
    } catch (error) {
      layerSpec.value = before
      await stores().song.refresh()
      return fail((error as Error).message)
    }
  }
  if (action === 'scene.apply') return applyScene(args.presentation as Presentation)
  if (action === 'scene.restore') return restoreScene()
  if (action === 'learning.present') return stores().learning.present(String(args.sessionId), num(args.index, -1))
  if (action === 'cancel') {
    stores().listening.cancel()
    return ok({ cancelled: true })
  }
  // Loaded on demand: the companion store itself imports this module.
  if (action.startsWith('listening.')) return (await import('./listeningCommands')).listeningCommand(action, args)
  if (action.startsWith('transport.')) return transport(action, args)
  if (action.startsWith('mix.')) return mix(action, args)
  if (action.startsWith('audition.')) return audition(action, args)
  if (action.startsWith('experiment.')) return experiment(action, args)
  return view(action, args)
}
