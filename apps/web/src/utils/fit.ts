/**
 * Fitting a drawing to the space a lab pane really has. Charts are authored at a comfortable base size; these
 * helpers grow them (never shrink them) to use the free space, within a cap so nothing becomes disproportionate.
 */

export interface PaneSize {
  width: number
  height: number
}

/** Multiplier in [1, max] that grows a drawing of `base` px to fill `available` px of height. */
export function fitScale(base: number, available: number, max = 2): number {
  if (base <= 0 || available <= base) return 1
  return Math.min(max, available / base)
}

/** Text scale in [1, 1.4]: small panes keep the authored size, big screens get larger labels. */
export function textScale(size: PaneSize): number {
  if (size.width <= 0 || size.height <= 0) return 1
  return Math.min(1.4, Math.max(1, Math.min(size.width / 800, size.height / 460)))
}

/** Side of the biggest square (at least `min`, at most `max`) that fits the free width and height. */
export function fitSquare(min: number, availableWidth: number, availableHeight: number, max = 520): number {
  return Math.max(min, Math.min(max, availableWidth, availableHeight))
}
