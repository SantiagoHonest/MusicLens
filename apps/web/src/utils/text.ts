/** Cut a label to `max` characters with an ellipsis, for places (SVG, canvas) where CSS cannot do it. */
export function shorten(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, Math.max(max - 1, 1)).trimEnd()}…` : text
}
