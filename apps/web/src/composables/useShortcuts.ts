import { onBeforeUnmount, onMounted } from 'vue'

type Handler = (event: KeyboardEvent) => void

/** Global keys, ignored while the user types in a field. */
export function useShortcuts(handlers: Record<string, Handler>): void {
  function onKey(event: KeyboardEvent): void {
    // A focused control that handled the key (a map lane's arrows, a slider) keeps it.
    if (event.defaultPrevented) return
    const target = event.target as HTMLElement
    if (target.closest('input, textarea, select, [contenteditable="true"]')) return
    const key = [event.metaKey || event.ctrlKey ? 'mod+' : '', event.shiftKey ? 'shift+' : '', event.key.toLowerCase()].join('')
    const handler = handlers[key] ?? handlers[event.key.toLowerCase()]
    // Space on a focused button would also click it.
    if (handler && !(event.key === ' ' && target.closest('button, [role="slider"]'))) {
      event.preventDefault()
      handler(event)
    }
  }
  onMounted(() => window.addEventListener('keydown', onKey))
  onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
}
