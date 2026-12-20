/** Size a canvas for the display density and return a context in CSS pixels. */
export function prepareCanvas(canvas: HTMLCanvasElement, width: number, height: number): CanvasRenderingContext2D {
  const ratio = window.devicePixelRatio || 1
  const [pixelWidth, pixelHeight] = [Math.round(width * ratio), Math.round(height * ratio)]
  if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
    canvas.width = pixelWidth
    canvas.height = pixelHeight
  }
  const context = canvas.getContext('2d')!
  context.setTransform(ratio, 0, 0, ratio, 0, 0)
  context.clearRect(0, 0, width, height)
  return context
}

/** Resolve `var(--token)` for canvas, which does not understand CSS variables. */
export function cssColor(token: string): string {
  const name = token.startsWith('var(') ? token.slice(4, -1) : token
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}
