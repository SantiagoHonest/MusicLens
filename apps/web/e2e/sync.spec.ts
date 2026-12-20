/** Layer synchronisation measured on the real engine with OfflineAudioContext. */
import { expect, test } from '@playwright/test'

const SAMPLE_RATE = 44100
const TOLERANCE = 0.03

/** 8 s of PCM16 mono silence with a short click at every whole second. */
function impulsesWav(): Buffer {
  const frames = 8 * SAMPLE_RATE
  const data = Buffer.alloc(frames * 2)
  for (let second = 1; second < 8; second++) {
    for (let frame = 0; frame < 32; frame++) data.writeInt16LE(29000, (second * SAMPLE_RATE + frame) * 2)
  }
  const header = Buffer.alloc(44)
  header.write('RIFF', 0)
  header.writeUInt32LE(36 + data.length, 4)
  header.write('WAVEfmt ', 8)
  header.writeUInt32LE(16, 16)
  header.writeUInt16LE(1, 20)
  header.writeUInt16LE(1, 22)
  header.writeUInt32LE(SAMPLE_RATE, 24)
  header.writeUInt32LE(SAMPLE_RATE * 2, 28)
  header.writeUInt16LE(2, 32)
  header.writeUInt16LE(16, 34)
  header.write('data', 36)
  header.writeUInt32LE(data.length, 40)
  return Buffer.concat([header, data])
}

test('audio chunks and synthesized notes land on the same clock', async ({ page }) => {
  const wav = impulsesWav()
  await page.route('**/sync-audio.wav', async (route) => {
    const match = /bytes=(\d+)-(\d+)/.exec(route.request().headers().range ?? '')
    const [start, end] = match ? [Number(match[1]), Math.min(Number(match[2]), wav.length - 1)] : [0, wav.length - 1]
    await route.fulfill({ status: 206, body: wav.subarray(start, end + 1), headers: { 'content-type': 'audio/wav' } })
  })
  await page.goto(`${process.env.SYNC_URL ?? 'http://127.0.0.1:5299'}/e2e/sync/index.html`)
  await page.waitForFunction(() => 'runSync' in window)
  const result = await page.evaluate(() => (window as unknown as { runSync: () => Promise<Record<string, number[]>> }).runSync())
  console.log(JSON.stringify(result))

  // From 0: song time t sounds at t + the engine's start offset, the same for both layers.
  expect(result.audio!.length).toBe(7)
  expect(result.notes!.length).toBe(7)
  const offset = result.audio![0]! - 1
  result.audio!.forEach((time, index) => expect(Math.abs(time - (index + 1 + offset))).toBeLessThan(TOLERANCE))
  result.notes!.forEach((time, index) => expect(Math.abs(time - result.audio![index]!)).toBeLessThan(TOLERANCE))

  // From 2.5 s (a seek in the middle of a chunk): the next click is 0.5 s after the start in both layers.
  expect(Math.abs(result.audioFrom2_5![0]! - (0.5 + offset))).toBeLessThan(TOLERANCE)
  expect(Math.abs(result.notesFrom2_5![0]! - result.audioFrom2_5![0]!)).toBeLessThan(TOLERANCE)
})
