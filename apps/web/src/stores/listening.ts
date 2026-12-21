/**
 * Guided listening: a sequence of steps (region, source, solo/mute, filter, repeats) that a scene or the mentor
 * prepares. It plays only when the user starts it, or when the user allowed the mentor to play. Any pause by the
 * user cancels it, and the mix is restored at the end.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { ListenStep } from '@/studio/types'
import { usePlayerStore } from './player'
import { useSongStore } from './song'

interface MixState { listening: 'original' | 'stems' | 'midi'; soloed: string[]; muted: string[]; rate: number }

export const useListeningStore = defineStore('listening', () => {
  const player = usePlayerStore()
  const song = useSongStore()

  const title = ref<string | null>(null)
  const steps = ref<ListenStep[]>([])
  const running = ref(false)
  const stepIndex = ref(-1)
  let run = 0
  let saved: MixState | null = null

  const pending = computed(() => steps.value.length > 0 && !running.value)
  const currentStep = computed(() => steps.value[stepIndex.value] ?? null)

  function prepare(next: ListenStep[], label: string | null = null): void {
    cancel()
    steps.value = next
    title.value = label
    stepIndex.value = -1
  }

  function remember(): void {
    saved = { listening: player.listening, soloed: [...player.soloed], muted: [...player.muted], rate: player.rate }
  }

  async function restore(): Promise<void> {
    if (!saved) return
    player.listening = saved.listening
    player.soloKeys(saved.soloed)
    player.muted = new Set(saved.muted)
    player.setFilter(null)
    if (player.rate !== saved.rate) await player.setRate(saved.rate)
    saved = null
  }

  async function applyStep(step: ListenStep): Promise<number> {
    if (step.source === 'midi' && player.canUseMidi) player.listening = 'midi'
    else if (step.source === 'stems' && player.canUseStems) player.listening = 'stems'
    else if (step.source === 'original') player.listening = 'original'
    player.soloKeys(step.solo ?? [])
    player.muted = new Set(step.mute ?? [])
    player.setFilter(step.filter ?? null)
    const rate = step.rate ?? 1
    if (player.rate !== rate) await player.setRate(rate)
    const region = step.region ?? { start: player.position, end: Math.min(song.duration, player.position + 8) }
    await player.setLoop(null)
    await player.play(region.start)
    return ((region.end - region.start) * Math.max(step.repeat ?? 1, 1) * 1000) / rate
  }

  /** Wait for `ms`, or stop early when the user pauses or a newer run starts. Returns false when cancelled. */
  function wait(ms: number, ticket: number): Promise<boolean> {
    return new Promise((resolve) => {
      const started = performance.now()
      const check = () => {
        if (ticket !== run || !player.playing) return resolve(false)
        if (performance.now() - started >= ms) return resolve(true)
        setTimeout(check, 100)
      }
      setTimeout(check, 150)
    })
  }

  /** Run the prepared sequence. Must come from a user action or the mentor-playback permission. */
  async function start(): Promise<void> {
    if (!steps.value.length) return
    const ticket = ++run
    running.value = true
    remember()
    try {
      for (let i = 0; i < steps.value.length; i++) {
        stepIndex.value = i
        const duration = await applyStep(steps.value[i]!)
        if (!(await wait(duration, ticket))) return
      }
      player.pause()
    } finally {
      if (ticket === run) {
        running.value = false
        stepIndex.value = -1
        await restore()
      }
    }
  }

  function cancel(): void {
    if (running.value) player.pause()
    run++
    running.value = false
    stepIndex.value = -1
    void restore()
  }

  function clear(): void {
    cancel()
    steps.value = []
    title.value = null
  }

  return { title, steps, running, stepIndex, pending, currentStep, prepare, start, cancel, clear }
})
