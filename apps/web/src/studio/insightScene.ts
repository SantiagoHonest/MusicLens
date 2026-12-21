/**
 * An insight as a scene: region, the view that shows it, highlighted layers, facts and hypotheses as explanations,
 * its question, its listening sequence and its experiment. The orchestrator applies it like any other scene, so
 * «Ver en detalle» from a card, the guided tour and the mentor all share one path (and one «Volver»).
 */
import type { Insight } from './pedagogy'
import type { Explanation, Presentation } from './types'

const FACT_KIND: Record<string, Explanation['kind']> = {
  measurement: 'fact', detection: 'fact', configuration: 'fact', inference: 'hypothesis', interpretation: 'interpretation',
}

export function insightScene(projectId: string, insight: Insight): Presentation {
  const explanations: Explanation[] = [
    ...insight.facts.map((fact) => ({ text: fact.text, kind: FACT_KIND[fact.kind] ?? 'fact' })),
    ...insight.hypotheses.map((text) => ({ text, kind: 'hypothesis' as const })),
  ]
  const tracks = insight.elements.tracks
  return {
    projectId,
    title: insight.title,
    objective: insight.summary,
    region: { start: insight.start, end: insight.end },
    panes: [{ visualization: insight.visualization.visualization, mode: insight.visualization.mode ?? null,
              params: insight.visualization.params ?? {} }],
    split: 'single',
    selection: tracks.length ? { trackKeys: tracks } : undefined,
    highlights: [{ start: insight.start, end: insight.end, trackKeys: tracks, label: insight.concept, tone: 'focus' }],
    dimOthers: tracks.length > 0,
    explanations: explanations.slice(0, 12),
    questions: [insight.question],
    sequence: insight.listen,
    experiment: insight.experiment ? { type: insight.experiment.type, params: insight.experiment.params ?? {} } : null,
    inspector: 'explanations',
  }
}
