/** Contextual help: the musical context menu, the help mode (? key) and the help popover. */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { MusicalContext } from '@/help/context'

export interface Point { x: number; y: number }

export const useHelpStore = defineStore('help', () => {
  const menu = ref<{ context: MusicalContext; origin: Point } | null>(null)
  const topic = ref<{ id: string; origin: Point; pinned: boolean } | null>(null)
  const helpMode = ref(false)
  /** A question prepared from a context menu, picked up by the mentor panel. */
  const mentorDraft = ref<string | null>(null)

  function openMenu(context: MusicalContext, origin: Point): void {
    topic.value = null
    menu.value = { context, origin }
  }

  function closeMenu(): void {
    menu.value = null
  }

  function showTopic(id: string, origin: Point, pinned = true): void {
    menu.value = null
    topic.value = { id, origin, pinned }
  }

  function hideTopic(): void {
    topic.value = null
  }

  function toggleHelpMode(value = !helpMode.value): void {
    helpMode.value = value
    if (!value) topic.value = null
  }

  /** Esc closes the innermost layer first. Returns whether something was closed. */
  function closeTop(): boolean {
    if (menu.value) menu.value = null
    else if (topic.value) topic.value = null
    else if (helpMode.value) helpMode.value = false
    else return false
    return true
  }

  return { menu, topic, helpMode, mentorDraft, openMenu, closeMenu, showTopic, hideTopic, toggleHelpMode, closeTop }
})
