/**
 * Lets the mentor and MCP clients see the selection and send non-destructive commands to this window.
 * Commands never start playback.
 */
import { Notify } from 'quasar'
import { onBeforeUnmount, onMounted, watch } from 'vue'
import { API, api } from '@/api/client'
import type { UiCommand } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'

const sessionId = crypto.randomUUID()
const HEARTBEAT_MS = 15000

export function useUiBridge(): void {
  const song = useSongStore()
  const player = usePlayerStore()
  const workspace = useWorkspaceStore()
  let source: EventSource | null = null
  let heartbeat: ReturnType<typeof setInterval> | undefined
  let pending: ReturnType<typeof setTimeout> | undefined

  function publish(): void {
    clearTimeout(pending)
    pending = setTimeout(() => {
      const selection = workspace.selection
        ? { ...workspace.selection, trackKeys: workspace.selectedTrackKeys }
        : { trackKeys: [...player.soloed] }
      void api.put(`/ui/${sessionId}`, {
        projectId: song.id || null, selection, position: Math.round(player.position * 100) / 100, view: workspace.view,
      }).catch(() => undefined)
    }, 250)
  }

  async function apply(command: UiCommand): Promise<{ ok: boolean; reason?: string }> {
    if (command.action === 'highlight') {
      workspace.highlight = command.arguments
      workspace.reveal(command.arguments, song.duration)
    } else if (command.action === 'loop') {
      await player.setLoop(command.arguments)
      workspace.reveal(command.arguments, song.duration)
    } else if (command.action === 'solo') {
      player.soloKeys(command.arguments.trackKeys)
    } else if (command.action === 'seek') {
      await player.seek(command.arguments.time)
      workspace.reveal({ start: command.arguments.time, end: command.arguments.time + 1 }, song.duration)
    } else return { ok: false, reason: 'Acción desconocida' }
    Notify.create({ message: describe(command), timeout: 2200 })
    return { ok: true }
  }

  function describe(command: UiCommand): string {
    const labels = { highlight: 'resaltó un rango', loop: 'preparó un bucle', solo: 'aisló pistas', seek: 'movió el cursor' }
    return `El mentor ${labels[command.action]}`
  }

  function connect(): void {
    source = new EventSource(`${API}/ui/${sessionId}/commands`)
    source.onmessage = async (event) => {
      const command = JSON.parse(event.data) as UiCommand
      const outcome = await apply(command).catch((error: Error) => ({ ok: false, reason: error.message }))
      await api.post(`/ui/commands/${command.id}/ack`, outcome).catch(() => undefined)
    }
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
  watch(() => [song.id, workspace.selection, workspace.selectedTrackKeys, player.soloed, workspace.view, player.playing], publish)
}
