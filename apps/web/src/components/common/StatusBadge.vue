<script setup lang="ts">
import { CircleAlert, CircleCheck, CircleDashed, CircleMinus, CirclePause, LoaderCircle, TriangleAlert } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ status: string; progress?: number | null }>()
const { t } = useI18n()

const ICONS = {
  none: CircleDashed, queued: CirclePause, running: LoaderCircle, partial: TriangleAlert, degraded: TriangleAlert,
  succeeded: CircleCheck, failed: CircleAlert, cancelled: CircleMinus, interrupted: CirclePause, skipped: CircleMinus,
} as const

const icon = computed(() => ICONS[props.status as keyof typeof ICONS] ?? CircleDashed)
const tone = computed(() => {
  if (['failed'].includes(props.status)) return 'error'
  if (['partial', 'degraded', 'interrupted'].includes(props.status)) return 'warning'
  if (['succeeded'].includes(props.status)) return 'ok'
  return 'idle'
})
const text = computed(() => {
  const label = t(`status.${props.status}`)
  return props.status === 'running' && props.progress ? `${label} ${Math.round(props.progress * 100)} %` : label
})
</script>

<template>
  <span class="status" :class="tone">
    <component :is="icon" :size="14" :class="{ spin: status === 'running' }" aria-hidden="true" />
    <span class="num">{{ text }}</span>
  </span>
</template>

<style scoped lang="scss">
.status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--text-2);
  font-size: 12px;
  white-space: nowrap;

  &.ok svg {
    color: var(--accent);
  }

  &.warning {
    color: var(--warning);
  }

  &.error {
    color: var(--danger);
  }
}

.spin {
  animation: spin 1.1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
