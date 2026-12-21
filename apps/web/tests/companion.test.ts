import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ListeningCue } from '@/studio/attention'
import type { Catalog } from '@/studio/types'

vi.mock('@/api/client', () => ({
  API: '/api/v1',
  api: { get: vi.fn(), post: vi.fn(async () => ({})), put: vi.fn(async () => ({})), patch: vi.fn(async () => ({})), remove: vi.fn() },
}))

const { useCompanionStore } = await import('@/stores/companion')
const { usePlayerStore } = await import('@/stores/player')
const { useSongStore } = await import('@/stores/song')
const { useStudioStore } = await import('@/stores/studio')

const catalog = {
  version: '1',
  visualizations: [{ id: 'x-ray', modes: ['lanes'], params: {} }, { id: 'weave', modes: ['register'], params: {} }],
  workspaces: [{ id: 'listen', kind: 'listen', split: 'single', panes: [], left: 'tracks' }],
  experiments: [],
} as unknown as Catalog

const cue = {
  id: 'cue-1', insightId: null, techniqueId: 'density-change', kind: 'entry', dimension: 'layers', title: 'Entra el bajo',
  question: '¿Qué entra?', anticipateText: 'Atento', perceiveText: 'Ahora', short: 'Entra el bajo.', long: '',
  phenomenon: { start: 20, end: 28 }, anticipate: { start: 17, end: 20 }, perceive: { start: 20, end: 24 },
  understand: { start: 24, end: 30 }, context: { start: 14, end: 34 }, loop: { start: 18, end: 30 },
  tracks: ['bass'], evidenceIds: [], provenance: 'symbolic-inferred', confidence: 'alta', priority: 0.6,
  readingSeconds: 2, listeningSeconds: 4, reveal: 'immediate', repeat: 'once', enabled: true,
  visualization: { visualization: 'weave' }, listen: [], experiment: null, transfer: '',
} as ListeningCue

describe('listening companion', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useStudioStore().catalog = catalog
    const song = useSongStore()
    song.project = { id: 'p', duration: 60 } as typeof song.project
    useCompanionStore().select({
      id: 's', projectId: 'p', runId: 'r', title: 'Guion', focus: 'global', style: 'inmersiva', density: 'esencial',
      generator: 'rules', cues: [cue], limitations: [], state: {}, stale: false, updatedAt: '',
    })
  })

  it('derives the active comment from the playback position only', async () => {
    const companion = useCompanionStore()
    const player = usePlayerStore()
    await player.seek(21)
    expect(companion.direction).toMatchObject({ phase: 'perceive', cue: { id: 'cue-1' } })
    expect(player.playing).toBe(false)
  })

  it('investigates in focus and «Continuar escucha» restores the exact listening state', async () => {
    const companion = useCompanionStore()
    const player = usePlayerStore()
    const studio = useStudioStore()
    await player.seek(22)
    player.soloKeys(['pad'])
    await companion.investigate(cue)
    expect(companion.mode).toBe('focus')
    expect(companion.direction.suspended).toBe(true)
    expect(studio.panes.map((pane) => pane.visualization)).toEqual(['weave'])
    expect(player.playing).toBe(false) // investigating never starts sound

    await player.seek(40)
    player.soloKeys(['bass'])
    await companion.continueListening('interrupt')
    expect(companion.mode).toBe('flow')
    expect(player.position).toBe(22)
    expect([...player.soloed]).toEqual(['pad'])
    expect(studio.sceneStack).toHaveLength(0)
    expect(player.playing).toBe(false)
  })

  it('can continue after the fragment or from the current position', async () => {
    const companion = useCompanionStore()
    const player = usePlayerStore()
    await player.seek(22)
    await companion.investigate(cue)
    await player.seek(45)
    await companion.continueListening('after')
    expect(player.position).toBe(30)
    await companion.investigate(cue)
    await player.seek(50)
    await companion.continueListening('current')
    expect(player.position).toBe(50)
  })
})

describe('listening commands from the mentor', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useStudioStore().catalog = catalog
    const song = useSongStore()
    song.project = { id: 'p', duration: 60 } as typeof song.project
    useCompanionStore().select({
      id: 's', projectId: 'p', runId: 'r', title: 'Guion', focus: 'global', style: 'inmersiva', density: 'esencial',
      generator: 'rules', cues: [cue], limitations: [], state: {}, stale: false, updatedAt: '',
    })
  })

  it('prepares a repeat without sound unless the user allowed mentor playback', async () => {
    const { listeningCommand } = await import('@/studio/listeningCommands')
    const player = usePlayerStore()
    const outcome = await listeningCommand('listening.cue', { scriptId: 's', cueId: 'cue-1', action: 'repeat' })
    expect(outcome).toMatchObject({ ok: true, status: 'prepared' })
    expect(player.loop).toEqual(cue.loop)
    expect(player.position).toBe(cue.loop.start)
    expect(player.playing).toBe(false)
  })

  it('rejects cues of another script, and resumes without starting sound', async () => {
    const { listeningCommand, listeningState } = await import('@/studio/listeningCommands')
    expect((await listeningCommand('listening.cue', { scriptId: 'other', cueId: 'cue-1', action: 'focus' })).ok).toBe(false)
    expect((await listeningCommand('listening.resume', {})).ok).toBe(false)
    const player = usePlayerStore()
    await player.seek(22)
    await listeningCommand('listening.cue', { scriptId: 's', cueId: 'cue-1', action: 'investigate' })
    expect(listeningState()).toMatchObject({ scriptId: 's', mode: 'focus', focusCueId: 'cue-1' })
    const resumed = await listeningCommand('listening.resume', { option: 'interrupt' })
    expect(resumed.ok).toBe(true)
    expect(player.position).toBe(22)
    expect(player.playing).toBe(false)
  })
})
