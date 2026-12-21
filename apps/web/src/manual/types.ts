import type { Component } from 'vue'

/**
 * The manual is data: sections hold entries, and every entry's text lives in i18n under manual.entries.<id>
 * (title, short and one key per field). The entry id is also its anchor and its help topic id.
 */
export type EntryKind = 'guide' | 'control' | 'chart' | 'faq'

export interface ManualEntry {
  id: string
  kind: EntryKind
  /** Text fields, in reading order (labels in manual.fields.<field>). */
  fields: readonly string[]
  /** Keys as shown on the keyboard. */
  keys?: readonly string[]
  /** «Abrir herramienta»: the workspace that shows it, when a project is open. */
  workspace?: string
  /** Or the single visualization to open when no workspace holds it. */
  visualization?: string
  /** A real screenshot in /manual/shots (generated with `make manual-shots`). */
  shot?: string
  related?: readonly string[]
  synthmate?: boolean
}

export type SectionKind = 'entries' | 'shortcuts' | 'glossary'

export interface ManualSection {
  id: string
  icon: Component
  kind: SectionKind
  entries: readonly ManualEntry[]
}

export interface Shortcut {
  id: string
  keys: readonly string[]
  /** Where it works: the workspace, the piano roll or anywhere. */
  scope: 'global' | 'workspace' | 'piano'
}
