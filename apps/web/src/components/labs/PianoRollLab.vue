<script setup lang="ts">
/** Piano roll inside a lab pane: the existing editor, so corrections work the same everywhere. */
import LabFrame from './LabFrame.vue'
import PianoRoll from '@/components/detail/PianoRoll.vue'
import type { PaneState } from '@/studio/types'

defineProps<{ pane: PaneState; index: number }>()
</script>

<template>
  <LabFrame :pane="pane" :index="index">
    <div class="roll"><PianoRoll :aligned="false" /></div>
  </LabFrame>
</template>

<style scoped>
.roll { height: 100%; min-height: 320px; }
</style>
