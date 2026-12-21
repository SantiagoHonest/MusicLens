/**
 * Optional narration of listening comments with the browser's own speech synthesis (no network, no telemetry).
 * While it speaks, the mix is lowered (ducking) and then restored; a new comment interrupts the previous one.
 */
import { onBeforeUnmount } from 'vue'
import { usePlayerStore } from '@/stores/player'

const DUCK_FACTOR = 0.4

export function useNarration() {
  const player = usePlayerStore()
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window
  let restoreLevel: number | null = null

  function unduck(): void {
    if (restoreLevel !== null) player.master = restoreLevel
    restoreLevel = null
  }

  function stop(): void {
    if (supported) window.speechSynthesis.cancel()
    unduck()
  }

  function speak(text: string): void {
    if (!supported || !text.trim()) return
    stop()
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'es-ES'
    utterance.rate = 1.05
    utterance.onend = unduck
    utterance.onerror = (event) => {
      console.warn('Narration failed', event.error)
      unduck()
    }
    restoreLevel = player.master
    player.master = restoreLevel * DUCK_FACTOR
    window.speechSynthesis.speak(utterance)
  }

  onBeforeUnmount(stop)

  return { supported, speak, stop }
}
