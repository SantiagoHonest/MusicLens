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
  if (!token.startsWith('var(') && !token.startsWith('--')) return token
  const name = token.startsWith('var(') ? token.slice(4, -1) : token
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

/** Colour with alpha, for canvas fills from tokens or hex values. */
export function withAlpha(color: string, alpha: number): string {
  const hex = cssColor(color).replace('#', '')
  if (hex.length !== 6) return color
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16))
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
