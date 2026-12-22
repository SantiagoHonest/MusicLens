/**
 * Guided listening: a sequence of steps (region, source, solo/mute, filter, repeats) that a scene or the mentor
 * prepares. It plays only when the user starts it, or when the user allowed the mentor to play. Any pause by the
 * user cancels it. The context before it is saved once in the exploration snapshot: the transport then offers
 * «Volver al contexto anterior», which restores mix, position, view and playback in one step.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { ListenStep } from '@/studio/types'
import { useExplorationStore } from './exploration'
import { usePlayerStore } from './player'
import { useSongStore } from './song'

export const useListeningStore = defineStore('listening', () => {
  const player = usePlayerStore()
  const song = useSongStore()
  const exploration = useExplorationStore()

  const title = ref<string | null>(null)
  const steps = ref<ListenStep[]>([])
  const running = ref(false)
  const stepIndex = ref(-1)
  let run = 0

  const pending = computed(() => steps.value.length > 0 && !running.value)
  const currentStep = computed(() => steps.value[stepIndex.value] ?? null)

  function prepare(next: ListenStep[], label: string | null = null): void {
    cancel()
    steps.value = next
    title.value = label
    stepIndex.value = -1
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
    exploration.begin(title.value ?? 'Escucha guiada', 'listen')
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
      }
    }
  }

  function cancel(): void {
    if (running.value) player.pause()
    run++
    running.value = false
    stepIndex.value = -1
  }

  function clear(): void {
    cancel()
    steps.value = []
    title.value = null
  }

  return { title, steps, running, stepIndex, pending, currentStep, prepare, start, cancel, clear }
})
