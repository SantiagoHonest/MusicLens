<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { actionsFor, availability } from '@/help/actions'
import { useHelpStore } from '@/stores/help'

const help = useHelpStore()
const { t } = useI18n()

const element = ref<HTMLElement | null>(null)
const MENU_WIDTH = 240

const items = computed(() => {
  const menu = help.menu
  if (!menu) return []
  return actionsFor(menu.context).map((action) => {
    const state = availability(action, menu.context)
    return { action, label: t(action.label(menu.context)), disabled: state !== true, reason: state === true ? '' : t(state) }
  })
})

const title = computed(() => (help.menu?.context.label ? t('manual.help.menuTitle', { label: help.menu.context.label }) : t('manual.help.menuGeneric')))

// Keep the menu inside the window.
const position = computed(() => {
  const origin = help.menu?.origin ?? { x: 0, y: 0 }
  const height = 40 + items.value.length * 34
  return {
    left: `${Math.max(8, Math.min(origin.x, window.innerWidth - MENU_WIDTH - 8))}px`,
    top: `${Math.max(8, Math.min(origin.y, window.innerHeight - height - 8))}px`,
  }
})

async function run(index: number): Promise<void> {
  const menu = help.menu
  const item = items.value[index]
  if (!menu || !item || item.disabled) return
  help.closeMenu()
  try {
    await item.action.run(menu.context, menu.origin)
  } catch (failure) {
    console.error('Context action failed', item.action.id, failure)
  }
}

/** Arrow keys move between items; Esc is handled by the help layer. */
function onKey(event: KeyboardEvent): void {
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  event.preventDefault()
  const buttons = [...(element.value?.querySelectorAll<HTMLButtonElement>('button:not([disabled])') ?? [])]
  const current = buttons.indexOf(document.activeElement as HTMLButtonElement)
  const next = (current + (event.key === 'ArrowDown' ? 1 : -1) + buttons.length) % buttons.length
  buttons[next]?.focus()
}

watch(() => help.menu, async (menu) => {
  if (!menu) return
  await nextTick()
  element.value?.querySelector<HTMLButtonElement>('button:not([disabled])')?.focus()
})
</script>

<template>
  <div
    v-if="help.menu && items.length" ref="element" class="context-menu" role="menu" :aria-label="title" :style="position"
    data-testid="context-menu" @keydown="onKey" @contextmenu.prevent
  >
    <p class="label title">{{ title }}</p>
    <button
      v-for="(item, index) in items" :key="item.action.id" type="button" role="menuitem" class="item"
      :disabled="item.disabled" :title="item.reason || undefined" :data-action="item.action.id" @click="run(index)"
    >
      <component :is="item.action.icon" :size="14" aria-hidden="true" />
      <span>{{ item.label }}</span>
      <span v-if="item.reason" class="sr-only">. {{ item.reason }}</span>
    </button>
  </div>
</template>

<style scoped lang="scss">
.context-menu {
  position: fixed;
  z-index: 9000;
  display: grid;
  width: 240px;
  padding: var(--space-1);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-m);
  background: var(--raised);
  box-shadow: var(--shadow);
}

.title {
  overflow: hidden;
  padding: var(--space-1) var(--space-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 30px;
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-s);
  background: transparent;
  color: var(--text);
  font: inherit;
  font-size: var(--text-small);
  text-align: left;
  cursor: pointer;

  &:hover:not(:disabled),
  &:focus-visible {
    background: var(--accent-soft);
    outline: none;
  }

  &:disabled {
    color: var(--text-3);
    cursor: not-allowed;
  }
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
