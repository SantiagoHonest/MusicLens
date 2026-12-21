/**
 * MusicLens Connect in the interface: pairing, paired instruments, the live feed (SSE) and commands to SynthMate.
 * A command counts as done only when the API says `executed` (SynthMate confirmed it).
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import {
  appendBounded, type CommandOutcomeLive, type LiveLink, type LiveNote, type LiveTransport,
} from '@/studio/live'

export interface PairingCode { code: string; permissions: string[]; expiresIn: number }
export interface ConnectClient {
  id: string; app: string; version: string; origin: string; permissions: string[]; createdAt: string
  expiresAt: string; lastSeenAt: string | null; revoked: boolean
}
export interface ConnectOverview {
  protocolVersion: string; contract: string; gateway: string; pairing: PairingCode | null
  links: LiveLink[]; clients: ConnectClient[]
  trustedOrigins: string[]; refusedOrigins: { origin: string; secondsAgo: number }[]
}
export interface NativeTimelineTrack {
  key: string; layerId: string; name: string; type: string | null; function: string | null
  assignedFunction: { id: string; description: string } | null; notes: { start: number; end: number; pitch: number }[]
}
export interface NativeProjectInfo {
  nativeId: string; latestRevision: number; analysedRevision: number | null
  timeline: { duration: number; tracks: NativeTimelineTrack[]; sections: { start: number; end: number; label: string; sceneId: string }[]; assumptions: string[] } | null
  revisions: { revision: number; receivedAt: string }[]
  live: LiveLink | null
}

const NOTES_KEPT = 400
const COMMANDS_KEPT = 30

export const useConnectStore = defineStore('connect', () => {
  const overview = ref<ConnectOverview | null>(null)
  const links = ref<LiveLink[]>([])
  const transports = ref<Record<string, { transport: LiveTransport; receivedAt: number }>>({})
  const notes = ref<Record<string, LiveNote[]>>({})
  const commands = ref<CommandOutcomeLive[]>([])
  const native = ref<NativeProjectInfo | null>(null)
  const feedOpen = ref(false)
  const error = ref<string | null>(null)
  let source: EventSource | null = null

  const pairing = computed(() => overview.value?.pairing ?? null)
  const clients = computed(() => overview.value?.clients ?? [])

  function linkFor(projectId: string | null): LiveLink | null {
    if (!projectId) return null
    return links.value.find((link) => link.projectId === projectId) ?? null
  }

  async function load(): Promise<void> {
    try {
      overview.value = await api.get<ConnectOverview>('/connect')
      links.value = overview.value.links
      error.value = null
    } catch (reason) {
      error.value = (reason as Error).message
    }
  }

  async function createCode(permissions: string[]): Promise<void> {
    await api.post('/connect/pairing-code', { permissions })
    await load()
  }

  async function cancelCode(): Promise<void> {
    await api.remove('/connect/pairing-code')
    await load()
  }

  async function revoke(clientId: string): Promise<void> {
    await api.post(`/connect/clients/${clientId}/revoke`)
    await load()
  }

  /** Allow a non-local SynthMate origin (published web app) to pair; removing it stops its clients at once. */
  async function trustOrigin(origin: string): Promise<void> {
    await api.post('/connect/origins', { origin })
    await load()
  }

  async function distrustOrigin(origin: string): Promise<void> {
    await api.remove(`/connect/origins?origin=${encodeURIComponent(origin)}`)
    await load()
  }

  async function loadNative(projectId: string): Promise<void> {
    native.value = await api.get<NativeProjectInfo>(`/connect/projects/${projectId}`)
  }

  /** Commands the person sends from the Live Studio. Returns the real outcome. */
  async function send(command: string, params: Record<string, unknown>, sessionId: string): Promise<CommandOutcomeLive> {
    const outcome = await api.post<CommandOutcomeLive>('/connect/commands', { command, params, sessionId })
    remember(outcome)
    return outcome
  }

  async function previewExperiment(type: string, params: Record<string, unknown>, sessionId: string, goal = '') {
    const outcome = await api.post<CommandOutcomeLive & { experiment: { id: string } }>(
      '/connect/experiments/preview', { type, params, goal, sessionId })
    remember(outcome)
    return outcome
  }

  async function cancelExperiment(experimentId: string, sessionId: string): Promise<CommandOutcomeLive> {
    const outcome = await api.post<CommandOutcomeLive>(`/connect/experiments/${experimentId}/cancel?session_id=${sessionId}`)
    remember(outcome)
    return outcome
  }

  function remember(outcome: CommandOutcomeLive): void {
    const others = commands.value.filter((item) => item.commandId !== outcome.commandId)
    commands.value = [outcome, ...others].slice(0, COMMANDS_KEPT)
  }

  // --- Live feed -------------------------------------------------------------------------------

  function openFeed(): void {
    if (source) return
    source = new EventSource('/api/v1/connect/live')
    source.onopen = () => (feedOpen.value = true)
    source.onerror = () => (feedOpen.value = false)
    source.onmessage = (event) => handle(JSON.parse(event.data))
  }

  function closeFeed(): void {
    source?.close()
    source = null
    feedOpen.value = false
  }

  function handle(message: Record<string, unknown> & { type: string }): void {
    if (message.type === 'links') links.value = message.links as LiveLink[]
    else if (message.type === 'transport') {
      transports.value = { ...transports.value, [message.sessionId as string]: { transport: message.transport as LiveTransport, receivedAt: performance.now() } }
    } else if (message.type === 'events') {
      const id = message.sessionId as string
      notes.value = { ...notes.value, [id]: appendBounded(notes.value[id] ?? [], message.notes as LiveNote[], NOTES_KEPT) }
    } else if (message.type === 'command' && typeof message.commandId === 'string' && message.command) {
      remember(message as unknown as CommandOutcomeLive)
    } else if (message.type === 'snapshot' && native.value && message.projectId === native.value.live?.projectId) {
      native.value = { ...native.value, latestRevision: (message.ack as { revision: number }).revision }
    }
  }

  /** The freshest transport of a session: from the feed when it moved, else from the link view. */
  function transportOf(link: LiveLink): { transport: LiveTransport; receivedAt: number } | null {
    return transports.value[link.sessionId] ?? (link.transport ? { transport: link.transport, receivedAt: performance.now() } : null)
  }

  return {
    overview, links, transports, notes, commands, native, feedOpen, error, pairing, clients,
    linkFor, load, createCode, cancelCode, revoke, trustOrigin, distrustOrigin, loadNative, send, previewExperiment, cancelExperiment,
    openFeed, closeFeed, handle, transportOf,
  }
})
