/**
 * Listening Companion commands sent by the mentor through the interface bus (listening.*). They run the same store
 * actions as the buttons. Sound starts only if the user allowed mentor playback; otherwise the state is prepared
 * and the outcome says so.
 */
import { useCompanionStore } from '@/stores/companion'
import { useExplorationStore } from '@/stores/exploration'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import type { ListeningCue } from './attention'
import type { CommandOutcome } from './types'

type Args = Record<string, unknown>
type ReturnOption = 'interrupt' | 'current' | 'after' | 'repeat' | 'start'

const RETURN_OPTIONS: ReturnOption[] = ['interrupt', 'current', 'after', 'repeat', 'start']
const ok = (applied: Args = {}, status: CommandOutcome['status'] = 'applied'): CommandOutcome => ({ ok: true, status, applied })
const fail = (reason: string): CommandOutcome => ({ ok: false, status: 'failed', reason })

function mayPlay(): boolean {
  return useStudioStore().mentorPlayback === 'allow'
}

/** Open the script in the companion. It must belong to the song on screen. */
async function start(args: Args): Promise<CommandOutcome> {
  const companion = useCompanionStore()
  const song = useSongStore()
  await companion.load(song.id)
  const script = companion.scripts.find((item) => item.id === args.scriptId)
  if (!script) return fail('Ese guion no es de la canción abierta.')
  companion.select(script)
  useStudioStore().openWorkspace('listen')
  if (args.play && mayPlay()) {
    await usePlayerStore().play()
    return ok({ scriptId: script.id, played: true })
  }
  return ok({ scriptId: script.id, played: false }, args.play ? 'prepared' : 'applied')
}

async function onCue(cue: ListeningCue, action: unknown): Promise<CommandOutcome> {
  const companion = useCompanionStore()
  const player = usePlayerStore()
  if (action === 'focus') {
    companion.browsing = cue.id
    await companion.jumpTo(cue)
    return ok({ cueId: cue.id })
  }
  if (action === 'investigate') {
    await companion.investigate(cue)
    return ok({ cueId: cue.id, mode: companion.mode })
  }
  if (action === 'repeat') {
    if (mayPlay()) {
      await companion.repeat(cue)
      return ok({ cueId: cue.id, played: true })
    }
    // Arm the loop on the fragment and wait for the user.
    await player.setLoop(cue.loop)
    if (!player.loopEnabled) await player.toggleLoop()
    await player.seek(cue.loop.start)
    return ok({ cueId: cue.id, played: false }, 'prepared')
  }
  return fail('Acción de comentario desconocida.')
}

async function resume(args: Args): Promise<CommandOutcome> {
  const companion = useCompanionStore()
  const option = RETURN_OPTIONS.includes(args.option as ReturnOption) ? (args.option as ReturnOption) : 'interrupt'
  if (!companion.snapshot) return fail('No hay ninguna escucha en pausa para continuar.')
  // Coming back must not start sound by itself unless the user allowed it.
  const exploration = useExplorationStore()
  const wasPlaying = exploration.temporary?.wasPlaying ?? false
  if (wasPlaying && !mayPlay() && exploration.temporary) exploration.temporary = { ...exploration.temporary, wasPlaying: false }
  await companion.continueListening(option)
  return ok({ option, played: wasPlaying && mayPlay() }, wasPlaying && !mayPlay() ? 'prepared' : 'applied')
}

export async function listeningCommand(action: string, args: Args): Promise<CommandOutcome> {
  const companion = useCompanionStore()
  if (action === 'listening.start') return start(args)
  if (action === 'listening.pause') {
    usePlayerStore().pause()
    return ok({ playing: false })
  }
  if (action === 'listening.resume') return resume(args)
  if (action === 'listening.cue') {
    if (companion.script?.id !== args.scriptId) return fail('Ese guion no está abierto en la ventana.')
    const cue = companion.cues.find((item) => item.id === args.cueId)
    return cue ? onCue(cue, args.action) : fail('Ese comentario no está en el guion abierto.')
  }
  return fail(`Acción desconocida: ${action}`)
}

/** What the mentor can read about the listening session (get_listening_session_state). */
export function listeningState() {
  const companion = useCompanionStore()
  if (!companion.script) return null
  const direction = companion.direction
  return {
    scriptId: companion.script.id, title: companion.script.title, style: companion.script.style, mode: companion.mode,
    activeCueId: direction.cue?.id ?? null, phase: direction.phase ?? null, browsingCueId: companion.browsing,
    focusCueId: companion.focusCue?.id ?? null, stale: companion.script.stale,
  }
}
