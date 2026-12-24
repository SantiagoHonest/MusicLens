/** One way to name a compositional region, shared by every view (map, inspectors, pickers, lab context). */
import type { CompositionalRegion } from './types'
import { formatRange } from '@/utils/time'

type RegionLike = Pick<CompositionalRegion, 'letter' | 'variant'> & { sectionLabels?: string[] }

/**
 * Letter of the region: the structure's own label when it marks a varied return (A′), so the map and the
 * sections band agree; otherwise the letter with its occurrence (A·2). Empty when the region has no letter.
 */
export function regionLetter(region: RegionLike): string {
  if (!region.letter) return ''
  const label = region.sectionLabels?.[0]
  if (label && label !== region.letter && label.startsWith(region.letter)) return label
  return region.variant ? `${region.letter}·${region.variant + 1}` : region.letter
}

/** Letter and interpretive name («A′ · Regreso»), or the time range when the region has neither. */
export function regionTitle(region: CompositionalRegion): string {
  return [regionLetter(region), region.name].filter(Boolean).join(' · ') || formatRange(region)
}
