/** «Abrir herramienta» from the manual or a help popover: open the entry's workspace in the current project. */
import { useStudioStore } from '@/stores/studio'
import type { ManualEntry } from './types'

export function hasTool(entry: ManualEntry): boolean {
  return Boolean(entry.workspace || entry.visualization)
}

/** Opens the tool in the workspace already loaded. Returns false when the catalog does not offer it. */
export function openTool(entry: ManualEntry): boolean {
  const studio = useStudioStore()
  if (entry.workspace && studio.openWorkspace(entry.workspace)) return true
  return entry.visualization ? studio.openVisualization(entry.visualization) : false
}
