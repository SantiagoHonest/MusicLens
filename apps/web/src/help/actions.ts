/**
 * Registry of musical context actions. Built-in actions live in builtinActions.ts; any module can add its own with
 * registerContextAction (for example a lab that knows how to compare two voices).
 */
import type { Component } from 'vue'
import type { MusicalContext } from './context'

/** true when it can run now; otherwise the i18n key of the reason, shown as the disabled item's title. */
export type Availability = true | string

export interface ContextAction {
  id: string
  icon: Component
  order: number
  /** i18n key of the label, which may depend on the context (Aislar / Quitar aislamiento). */
  label: (context: MusicalContext) => string
  applies: (context: MusicalContext) => boolean
  available?: (context: MusicalContext) => Availability
  run: (context: MusicalContext, origin: { x: number; y: number }) => void | Promise<void>
}

const registry = new Map<string, ContextAction>()

export function registerContextAction(action: ContextAction): void {
  registry.set(action.id, action)
}

export function actionsFor(context: MusicalContext): ContextAction[] {
  return [...registry.values()].filter((action) => action.applies(context)).sort((a, b) => a.order - b.order)
}

export function availability(action: ContextAction, context: MusicalContext): Availability {
  return action.available?.(context) ?? true
}
