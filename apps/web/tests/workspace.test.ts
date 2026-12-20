import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { useWorkspaceStore } from '@/stores/workspace'

describe('workspace view', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('zooms around the cursor without moving the time under it', () => {
    const workspace = useWorkspaceStore()
    workspace.laneWidth = 1000
    workspace.pxPerSecond = 10
    workspace.viewStart = 20
    const before = workspace.xToTime(300)
    workspace.zoom(2, 300, 600)
    expect(workspace.pxPerSecond).toBe(20)
    expect(workspace.xToTime(300)).toBeCloseTo(before)
  })

  it('fits the whole song and ignores tiny selections', () => {
    const workspace = useWorkspaceStore()
    workspace.laneWidth = 900
    workspace.fit(180)
    expect(workspace.viewEnd).toBeCloseTo(180)
    workspace.select({ start: 4, end: 4.01 })
    expect(workspace.selection).toBeNull()
  })
})
