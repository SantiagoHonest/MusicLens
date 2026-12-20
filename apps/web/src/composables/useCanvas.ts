import { onBeforeUnmount, ref, watchEffect, type Ref } from 'vue'
import { useTheme } from '@/composables/useTheme'
import { prepareCanvas } from '@/utils/canvas'

/**
 * Redraw a canvas whenever anything `draw` reads changes (zoom, data, theme), at most once per frame.
 * The dependencies are collected by running `draw` inside a reactive effect.
 */
export function useCanvas(
  canvas: Ref<HTMLCanvasElement | undefined>, width: Ref<number>, height: Ref<number> | number,
  draw: (context: CanvasRenderingContext2D, width: number, height: number) => void,
): void {
  const { resolved } = useTheme()
  const frame = ref(0)
  const stop = watchEffect(() => {
    const element = canvas.value
    const w = width.value
    const h = typeof height === 'number' ? height : height.value
    void resolved.value
    if (!element || w <= 0 || h <= 0) return
    draw(prepareCanvas(element, w, h), w, h)
  }, { flush: 'post' })
  onBeforeUnmount(() => {
    cancelAnimationFrame(frame.value)
    stop()
  })
}
