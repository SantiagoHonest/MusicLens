import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import { useAppUpdateStore } from '@/stores/appUpdate'

vi.mock('@/api/client', () => ({ api: { get: vi.fn(), post: vi.fn() } }))

const state = (overrides = {}) => ({
  bootId: 'a', managed: true, branch: 'studio-v2', commit: '2cae326', dirty: false,
  needsBuild: false, needsRestart: false, updateAvailable: false, ...overrides,
})

describe('app update', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
  })

  it('hides the button when the launcher is not running the app', async () => {
    vi.mocked(api.get).mockResolvedValue(state({ managed: false }))
    const store = useAppUpdateStore()
    await store.load()
    expect(store.canUpdate).toBe(false)
  })

  it('shows branch, commit and whether there are local edits', async () => {
    vi.mocked(api.get).mockResolvedValue(state({ dirty: true }))
    const store = useAppUpdateStore()
    await store.load()
    expect(store.version).toBe('studio-v2 · 2cae326 +')
  })

  it('reports a failure when the launcher refuses the update', async () => {
    vi.mocked(api.get).mockResolvedValue(state())
    vi.mocked(api.post).mockRejectedValue(new Error('refused'))
    const store = useAppUpdateStore()
    await store.load()
    await store.update()
    expect(store.failed).toBe(true)
    expect(store.updating).toBe(false)
  })
})
