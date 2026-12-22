import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Catalog, UiCommand } from '@/studio/types'

vi.mock('@/api/client', () => ({
  API: '/api/v1',
  api: { get: vi.fn(), post: vi.fn(async () => ({})), put: vi.fn(async () => ({})), patch: vi.fn(), remove: vi.fn() },
}))

const { applyCommand, applyScene, restoreScene } = await import('@/studio/orchestrator')
const { useStudioStore } = await import('@/stores/studio')
const { useListeningStore } = await import('@/stores/listening')
const { useExplorationStore } = await import('@/stores/exploration')

const catalog = {
  version: '1',
  visualizations: [
    { id: 'x-ray', modes: ['lanes'], params: {} },
    { id: 'weave', modes: ['register', 'rhythm'], params: {} },
    { id: 'harmony', modes: ['chords'], params: {} },
  ],
  workspaces: [
    { id: 'arrangement', kind: 'mode', split: 'single', panes: ['x-ray'], left: 'tracks' },
    { id: 'layers', kind: 'tool', split: 'horizontal', panes: ['weave', 'harmony'], left: 'tracks' },
  ],
  experiments: [],
} as unknown as Catalog

const command = (action: string, args: Record<string, unknown> = {}): UiCommand =>
  ({ id: 'c1', version: 2, projectId: 'p', action, arguments: args, expiresAt: Date.now() / 1000 + 10 })

describe('scene orchestrator', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useStudioStore().catalog = catalog
  })

  it('opens a workspace and a visualization, and rejects unknown ones', async () => {
    expect((await applyCommand(command('workspace.open', { workspace: 'layers' }))).ok).toBe(true)
    expect(useStudioStore().panes.map((p) => p.visualization)).toEqual(['weave', 'harmony'])
    const opened = await applyCommand(command('visualization.open', { visualization: 'x-ray', slot: 'secondary' }))
    expect(opened.applied).toEqual({ visualization: 'x-ray', pane: 1 })
    expect((await applyCommand(command('visualization.open', { visualization: 'nope' }))).ok).toBe(false)
  })

  it('applies a scene and restores the previous view', async () => {
    const studio = useStudioStore()
    studio.openWorkspace('arrangement')
    const outcome = await applyScene({
      projectId: 'p', title: 'Pulso y melodía', workspace: 'layers', region: { start: 10, end: 20 },
      highlights: [{ start: 10, end: 20, trackKeys: ['a'] }], dimOthers: true,
    })
    expect(outcome.status).toBe('applied')
    expect(studio.focus).toEqual({ start: 10, end: 20 })
    expect(studio.dimOthers).toBe(true)
    expect(restoreScene().ok).toBe(true)
    expect(studio.workspaceId).toBe('arrangement')
    expect(studio.highlights).toEqual([])
  })

  it('shows a scene with a view on the composition map and returns to the previous context', async () => {
    const studio = useStudioStore()
    const exploration = useExplorationStore()
    studio.projectId = 'p'
    studio.openWorkspace('arrangement')
    exploration.applyNavigation({ intent: 'voices', regionId: 'region-2' })
    const outcome = await applyScene({
      projectId: 'p', title: 'El grave', workspace: 'layers',
      view: { intent: 'composition', elementIds: ['el-3'], regionId: 'region-4', layers: ['structure', 'register'] },
    })
    expect(outcome.status).toBe('applied')
    expect(studio.workspaceId).toBe('arrangement') // the view wins over the workspace
    expect(exploration.intent).toBe('composition')
    expect(exploration.elementId).toBe('el-3')
    expect(exploration.emphasis).toEqual(['el-3'])
    expect([...exploration.layers]).toEqual(['structure', 'register'])
    expect(restoreScene().ok).toBe(true)
    await vi.waitFor(() => expect(exploration.intent).toBe('voices'))
    expect(exploration.regionId).toBe('region-2')
    expect(exploration.emphasis).toBeNull()
    expect(exploration.layers.has('register')).toBe(false)
  })

  it('prepares listening instead of playing without permission', async () => {
    const outcome = await applyCommand(command('transport.play', { start: 0, end: 4 }))
    expect(outcome.status).toBe('prepared')
    expect(outcome.applied).toMatchObject({ played: false })
    expect(useListeningStore().steps).toHaveLength(1)
  })

  it('refuses expired commands and unknown actions', async () => {
    expect((await applyCommand({ ...command('highlight.clear'), expiresAt: 1 })).status).toBe('expired')
    expect((await applyCommand(command('do.something'))).ok).toBe(false)
  })
})
