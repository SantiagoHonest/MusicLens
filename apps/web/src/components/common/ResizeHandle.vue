<script setup lang="ts">
/** Drag to resize a panel. Arrow keys work too, for keyboard users. */
const props = defineProps<{ direction: 'horizontal' | 'vertical'; label: string; min: number; max: number; value: number; invert?: boolean }>()
const emit = defineEmits<{ resize: [value: number] }>()

function clampValue(value: number): number {
  return Math.min(props.max, Math.max(props.min, value))
}

function startDrag(event: PointerEvent): void {
  const startPosition = props.direction === 'horizontal' ? event.clientX : event.clientY
  const startValue = props.value
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  const move = (moveEvent: PointerEvent) => {
    const delta = (props.direction === 'horizontal' ? moveEvent.clientX : moveEvent.clientY) - startPosition
    emit('resize', clampValue(startValue + (props.invert ? -delta : delta)))
  }
  const stop = () => {
    target.removeEventListener('pointermove', move)
    target.removeEventListener('pointerup', stop)
  }
  target.addEventListener('pointermove', move)
  target.addEventListener('pointerup', stop)
}

function onKey(event: KeyboardEvent): void {
  const grow = props.direction === 'horizontal' ? ['ArrowLeft', 'ArrowRight'] : ['ArrowUp', 'ArrowDown']
  const index = grow.indexOf(event.key)
  if (index < 0) return
  event.preventDefault()
  const sign = (index === 0 ? -1 : 1) * (props.invert ? -1 : 1)
  emit('resize', clampValue(props.value + sign * 16))
}
</script>

<template>
  <div
    class="handle" :class="direction" role="separator" tabindex="0" :aria-label="label"
    :aria-orientation="direction === 'horizontal' ? 'vertical' : 'horizontal'"
    :aria-valuenow="value" :aria-valuemin="min" :aria-valuemax="max"
    @pointerdown="startDrag" @keydown="onKey"
  />
</template>

<style scoped lang="scss">
.handle {
  position: relative;
  z-index: 5;
  flex: none;
  background: var(--border);
  touch-action: none;

  &::after {
    position: absolute;
    content: '';
  }

  &:hover,
  &:focus-visible {
    background: var(--focus);
  }

  &.horizontal {
    width: 1px;
    cursor: col-resize;

    &::after {
      inset: 0 -4px;
    }
  }

  &.vertical {
    height: 1px;
    cursor: row-resize;

    &::after {
      inset: -4px 0;
    }
  }
}
</style>
