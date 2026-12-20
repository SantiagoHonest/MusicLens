<script setup lang="ts">
/** The form of a song at a glance: one proportional block per section, letters as labels. */
import { computed } from 'vue'

const props = defineProps<{ form: { label: string; start: number; end: number }[]; duration: number | null; height?: number }>()

const families = computed(() => [...new Set(props.form.map((part) => part.label.replace(/'+$/, '')))])
const parts = computed(() => {
  const total = props.duration || props.form.at(-1)?.end || 1
  return props.form.map((part) => ({
    ...part,
    width: ((part.end - part.start) / total) * 100,
    shade: families.value.indexOf(part.label.replace(/'+$/, '')) % 4,
  }))
})
const description = computed(() => props.form.map((part) => part.label).join(' · '))
</script>

<template>
  <div v-if="form.length" class="strip" :style="{ height: `${height ?? 18}px` }" role="img" :aria-label="`Forma: ${description}`">
    <span v-for="(part, index) in parts" :key="index" :class="`shade-${part.shade}`" :style="{ width: `${part.width}%` }">
      <em v-if="part.width > 7">{{ part.label }}</em>
    </span>
  </div>
  <span v-else class="meta">—</span>
</template>

<style scoped lang="scss">
.strip {
  display: flex;
  gap: 2px;
  width: 100%;
  min-width: 80px;
}

span {
  display: flex;
  align-items: center;
  padding-left: 4px;
  overflow: hidden;
  border-radius: 3px;

  em {
    color: var(--text);
    font: italic 600 11px/1 var(--font-music);
  }
}

/* Same letter, same tone: repetition is visible before reading. */
.shade-0 { background: color-mix(in srgb, var(--accent) 26%, transparent); }
.shade-1 { background: color-mix(in srgb, var(--role-pulso) 28%, transparent); }
.shade-2 { background: color-mix(in srgb, var(--role-base) 26%, transparent); }
.shade-3 { background: color-mix(in srgb, var(--role-ritmo) 28%, transparent); }
</style>
