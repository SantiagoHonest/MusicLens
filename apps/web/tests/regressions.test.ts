import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from '@/api/client'
import { fetchAnalysis, isUnmetRequirement } from '@/studio/useAnalysis'
import { shorten } from '@/utils/text'

vi.mock('@/api/client', async (original) => ({ ...(await original<typeof import('@/api/client')>()), api: { post: vi.fn(), get: vi.fn() } }))

describe('shorten', () => {
  it('keeps short labels and cuts long ones with an ellipsis', () => {
    expect(shorten('Bajo', 10)).toBe('Bajo')
    expect(shorten('Notas de la mezcla', 10)).toBe('Notas de…')
    expect(shorten('Notas de la mezcla', 10).length).toBeLessThanOrEqual(10)
  })
})

describe('analyses the song cannot support yet', () => {
  beforeEach(() => vi.resetAllMocks())

  it('treats a 422 as an unmet requirement, not as a failure to retry', async () => {
    const message = 'Hacen falta al menos dos capas con notas o audio para relacionarlas.'
    vi.mocked(api.post).mockRejectedValue(new ApiError(message, 422))
    await expect(fetchAnalysis('p1', 'relationships', {})).rejects.toThrow(message)
    expect(isUnmetRequirement(message)).toBe(true)
  })

  it('keeps real failures as errors', async () => {
    vi.mocked(api.post).mockRejectedValue(new ApiError('MusicLens no responde.', 0))
    await expect(fetchAnalysis('p1', 'harmony', {})).rejects.toThrow()
    expect(isUnmetRequirement('MusicLens no responde.')).toBe(false)
  })
})

it('does not persist provisional readings while a run is producing its sections', async () => {
  const post = vi.mocked(api.post).mockReset()
  post.mockResolvedValueOnce({ data: { regions: [] } }).mockResolvedValue({ data: { regions: ['A', 'B'] } })
  await fetchAnalysis('pending', 'composition', {})
  expect((await fetchAnalysis('pending', 'composition', {})).data).toEqual({ regions: ['A', 'B'] })
  await fetchAnalysis('pending', 'composition', {}, 0, 'finished')
  await fetchAnalysis('pending', 'composition', {}, 0, 'finished')
  expect(post).toHaveBeenCalledTimes(3)
})
