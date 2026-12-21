<script setup lang="ts">
/**
 * Global contextual help, mounted once in the shell:
 * - right click on anything musical opens the context menu (the browser's menu stays in fields, links,
 *   selected text and with Shift);
 * - ? toggles help mode: hovering or focusing a control shows its help; a click pins it instead of acting;
 * - F1 shows the help of the focused element, Shift+F10 or the menu key opens its context menu;
 * - Esc closes the innermost layer first.
 */
import { CircleHelp, X } from '@lucide/vue'
import { onBeforeUnmount, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { actionsFor } from '@/help/actions'
import { registerBuiltinActions } from '@/help/builtinActions'
import { isEmpty, keepNativeMenu, readContext } from '@/help/context'
import { findEntry } from '@/manual/content'
import { useHelpStore } from '@/stores/help'
import ContextMenu from './ContextMenu.vue'
import HelpPopover from './HelpPopover.vue'

const help = useHelpStore()
const { t } = useI18n()

const EDITABLE = 'input, textarea, select, [contenteditable=""], [contenteditable="true"]'
const LAYERS = '.context-menu, .help-popover, [data-help-toggle]'

// --- Lookup ---------------------------------------------------------------------------------------------------

function helpTarget(target: EventTarget | null): HTMLElement | null {
  const element = target instanceof Element ? target.closest<HTMLElement>('[data-help]') : null
  return element && findEntry(element.dataset.help!) ? element : null
}

function below(element: Element): { x: number; y: number } {
  const box = element.getBoundingClientRect()
  return { x: box.left, y: box.bottom }
}

function isEditable(target: EventTarget | null): boolean {
  return target instanceof Element && Boolean(target.closest(EDITABLE))
}

// --- Context menu -------------------------------------------------------------------------------------------

function onContextMenu(event: MouseEvent): void {
  if (event.defaultPrevented || keepNativeMenu(event)) return
  const context = readContext(event.target as Element)
  if (isEmpty(context) || !actionsFor(context).length) return
  event.preventDefault()
  help.openMenu(context, { x: event.clientX, y: event.clientY })
}

function openMenuForFocused(): boolean {
  const focused = document.activeElement
  if (!(focused instanceof Element) || isEditable(focused)) return false
  const context = readContext(focused)
  if (isEmpty(context) || !actionsFor(context).length) return false
  help.openMenu(context, below(focused))
  return true
}

// --- Help mode ----------------------------------------------------------------------------------------------

function onPointerOver(event: PointerEvent): void {
  if (!help.helpMode || help.topic?.pinned) return
  const element = helpTarget(event.target)
  if (element) help.showTopic(element.dataset.help!, below(element), false)
}

function onFocusIn(event: FocusEvent): void {
  if (!help.helpMode) return
  const element = helpTarget(event.target)
  if (element) help.showTopic(element.dataset.help!, below(element), false)
}

/** In help mode a click explains instead of acting. Outside it, a click elsewhere closes the open layers. */
function onClick(event: MouseEvent): void {
  const target = event.target instanceof Element ? event.target : null
  if (target?.closest(LAYERS)) return
  if (help.helpMode) {
    const element = helpTarget(target)
    if (element) {
      event.preventDefault()
      event.stopPropagation()
      help.showTopic(element.dataset.help!, below(element), true)
      return
    }
  }
  help.closeMenu()
  if (help.topic?.pinned) help.hideTopic()
}

// --- Keys ---------------------------------------------------------------------------------------------------

function onKey(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    if (help.closeTop()) {
      event.preventDefault()
      event.stopPropagation()
    }
    return
  }
  if (isEditable(event.target)) return
  if (event.key === '?' && !event.metaKey && !event.ctrlKey) {
    event.preventDefault()
    help.toggleHelpMode()
  } else if (event.key === 'F1') {
    event.preventDefault()
    const element = helpTarget(document.activeElement)
    if (element) help.showTopic(element.dataset.help!, below(element), true)
    else help.toggleHelpMode()
  } else if ((event.key === 'F10' && event.shiftKey) || event.key === 'ContextMenu') {
    if (openMenuForFocused()) event.preventDefault()
  }
}

// --- Lifecycle ----------------------------------------------------------------------------------------------

onMounted(() => {
  registerBuiltinActions()
  document.addEventListener('contextmenu', onContextMenu)
  document.addEventListener('pointerover', onPointerOver)
  document.addEventListener('focusin', onFocusIn)
  document.addEventListener('click', onClick, true)
  window.addEventListener('keydown', onKey, true)
})

onBeforeUnmount(() => {
  document.removeEventListener('contextmenu', onContextMenu)
  document.removeEventListener('pointerover', onPointerOver)
  document.removeEventListener('focusin', onFocusIn)
  document.removeEventListener('click', onClick, true)
  window.removeEventListener('keydown', onKey, true)
})

// Outline what has help while the mode is on.
watch(() => help.helpMode, (on) => document.body.classList.toggle('help-mode', on))
</script>

<template>
  <ContextMenu />
  <HelpPopover />
  <div v-if="help.helpMode" class="help-banner" role="status" data-help-toggle data-testid="help-banner">
    <CircleHelp :size="14" aria-hidden="true" />
    <span>{{ t('manual.help.modeOn') }}</span>
    <button class="btn quiet small icon" :aria-label="t('manual.help.close')" @click="help.toggleHelpMode(false)"><X :size="14" /></button>
  </div>
</template>

<style scoped lang="scss">
.help-banner {
  position: fixed;
  bottom: var(--space-3);
  left: 50%;
  z-index: 8999;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-1) var(--space-2) var(--space-1) var(--space-3);
  border: 1px solid var(--accent);
  border-radius: var(--radius-m);
  background: var(--raised);
  box-shadow: var(--shadow);
  font-size: var(--text-small);
  transform: translateX(-50%);
}

:global(body.help-mode [data-help]) {
  outline: 1px dashed color-mix(in srgb, var(--accent) 60%, transparent);
  outline-offset: 1px;
  cursor: help;
}
</style>
