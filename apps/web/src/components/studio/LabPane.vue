<script setup lang="ts">
/** One cell of the lab host. It carries the free size of the lab body from LabFrame (writer) to the lab (reader). */
import { provide, ref } from 'vue'
import { LAB_SIZE } from '@/studio/useLab'
import type { PaneSize } from '@/utils/fit'

provide(LAB_SIZE, ref<PaneSize>({ width: 0, height: 0 }))
</script>

<template>
  <div class="pane"><slot /></div>
</template>

<style scoped lang="scss">
.pane { min-width: 0; min-height: 0; }
</style>
