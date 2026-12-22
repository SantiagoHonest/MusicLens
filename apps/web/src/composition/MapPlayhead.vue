<script setup lang="ts">
/** The playhead lives in its own component: the position changes every frame and must not re-render the map. */
import { computed } from 'vue'
import type { Scale } from './geometry'
import { usePlayerStore } from '@/stores/player'

const props = defineProps<{ scale: Scale; top: number; height: number }>()
const player = usePlayerStore()

const x = computed(() => props.scale.x(player.position))
const visible = computed(() => player.position >= props.scale.start && player.position <= props.scale.end)
</script>

<template>
  <div v-show="visible" class="playhead" aria-hidden="true" :style="{ transform: `translateX(${x}px)`, top: `${top}px`, height: `${height}px` }" />
</template>

<style scoped lang="scss">
.playhead { position: absolute; left: 0; width: 1.5px; background: var(--playhead); pointer-events: none; will-change: transform; }
</style>
