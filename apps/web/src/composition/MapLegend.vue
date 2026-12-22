<script setup lang="ts">
/** Reading key of the map: shape and words carry the meaning, colour only names the element. */
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <ul class="legend" :aria-label="t('composition.legend.title')">
    <li><span class="sign solid" />{{ t('composition.legend.detected') }}</li>
    <li><span class="sign dashed" />{{ t('composition.legend.hypothesis') }}</li>
    <li><span class="sign empty" />{{ t('composition.legend.empty') }}</li>
    <li><span class="sign silence" />{{ t('composition.legend.silence') }}</li>
    <li><span class="sign italic">Aa</span>{{ t('composition.legend.interpretation') }}</li>
  </ul>
</template>

<style scoped lang="scss">
.legend { flex: none; display: flex; flex-wrap: wrap; gap: var(--space-1) var(--space-4); margin: 0; padding: var(--space-2) var(--space-3); list-style: none; color: var(--text-3); font-size: var(--text-small);
  li { display: flex; align-items: center; gap: 6px; } }
.sign { display: inline-block; width: 18px; height: 10px; border-radius: 3px;
  &.solid { background: var(--element-0); }
  &.dashed { border: 1px dashed var(--element-0); background: color-mix(in srgb, var(--element-0) 40%, transparent); }
  &.empty { background: var(--lane); border: 1px solid var(--border); }
  &.silence { background: var(--unknown-hatch); }
  &.italic { width: auto; height: auto; font-style: italic; color: var(--text-2); } }
</style>
