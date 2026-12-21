/**
 * A notebook entry as a scene: its region, layers, view, the facts and hypotheses it kept, its question and its
 * listening sequence. Entries saved from an insight carry all of that in `evidence`; older entries only a region.
 */
import type { Explanation, ListenStep, NotebookEntry, Presentation } from './types'

interface SavedEvidence {
  facts?: { text: string; kind?: string }[]
  hypotheses?: string[]
  question?: string
  listen?: ListenStep[]
  context?: { runId: string | null; corrections: number }
}

export function findingScene(entry: NotebookEntry): Presentation {
  const evidence = entry.evidence as SavedEvidence
  const region = entry.start !== null && entry.end !== null ? { start: entry.start, end: entry.end } : null
  const explanations: Explanation[] = [
    ...(evidence.facts ?? []).map((fact) => ({ text: fact.text, kind: 'fact' as const })),
    ...(evidence.hypotheses ?? []).map((text) => ({ text, kind: 'hypothesis' as const })),
  ]
  if (!explanations.length && entry.body) explanations.push({ text: entry.body, kind: 'interpretation' })
  const tracks = entry.elements.filter((key) => !key.includes('#'))
  return {
    projectId: entry.projectId,
    title: entry.title,
    objective: entry.application ?? '',
    region,
    panes: entry.visualization ? [{ visualization: entry.visualization }] : [],
    split: entry.visualization ? 'single' : null,
    selection: tracks.length ? { trackKeys: tracks } : undefined,
    highlights: region ? [{ ...region, trackKeys: tracks, label: entry.concept ?? entry.title, tone: 'focus' }] : [],
    explanations: explanations.slice(0, 12),
    questions: evidence.question ? [evidence.question] : [],
    sequence: evidence.listen ?? [],
    inspector: 'explanations',
  }
}

/** True when the entry was written against another analysis run or another set of corrections. */
export function isHistorical(entry: NotebookEntry, runId: string | null, corrections: number): boolean {
  const context = (entry.evidence as SavedEvidence).context
  if (!context) return false
  return context.runId !== runId || context.corrections !== corrections
}
