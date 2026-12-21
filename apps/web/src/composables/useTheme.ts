import { ref, watch } from 'vue'

export type ThemeChoice = 'light' | 'dark' | 'system'

const KEY = 'musiclens.theme'
const choice = ref<ThemeChoice>((localStorage.getItem(KEY) as ThemeChoice) || 'dark')
const prefersDark = window.matchMedia('(prefers-color-scheme: dark)')
const resolved = ref<'light' | 'dark'>('dark')

function apply(): void {
  resolved.value = choice.value === 'system' ? (prefersDark.matches ? 'dark' : 'light') : choice.value
  document.documentElement.dataset.theme = resolved.value
}

prefersDark.addEventListener('change', apply)
watch(choice, (value) => {
  localStorage.setItem(KEY, value)
  apply()
}, { immediate: true })

/** Dark is the default studio experience; light and "follow the system" are options. */
export function useTheme() {
  return { choice, resolved }
}
