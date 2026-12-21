<script setup lang="ts">
/** A form generated from a catalog ParamSchema (the same rules the API validates). */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSongStore } from '@/stores/song'
import type { ParamRule, ParamSchema } from '@/studio/types'

const props = defineProps<{ schema: ParamSchema; modelValue: Record<string, unknown> }>()
const emit = defineEmits<{ 'update:modelValue': [value: Record<string, unknown>] }>()
const song = useSongStore()
const { t } = useI18n()

const fields = computed(() => Object.entries(props.schema) as [string, ParamRule][])
const tracks = computed(() => song.tracks.filter((track) => track.key !== 'original'))

function set(name: string, value: unknown): void {
  emit('update:modelValue', { ...props.modelValue, [name]: value })
}

function value(name: string, rule: ParamRule): unknown {
  return props.modelValue[name] ?? ('default' in rule ? rule.default : undefined)
}

function toggleKey(name: string, key: string, max = 12): void {
  const current = (props.modelValue[name] as string[] | undefined) ?? []
  const next = current.includes(key) ? current.filter((item) => item !== key) : [...current, key].slice(-max)
  set(name, next)
}

function selected(name: string, key: string): boolean {
  return ((props.modelValue[name] as string[] | undefined) ?? []).includes(key)
}

function label(name: string): string {
  return t(`studio.params.${name}`, name)
}
</script>

<template>
  <div class="form">
    <label v-for="[name, rule] in fields" :key="name" class="field">
      <span>{{ label(name) }}</span>
      <input v-if="rule.type === 'bool'" type="checkbox" :checked="Boolean(value(name, rule))" @change="set(name, ($event.target as HTMLInputElement).checked)">
      <input
        v-else-if="rule.type === 'int' || rule.type === 'number'" class="input num" type="number" :min="rule.min" :max="rule.max"
        :step="rule.type === 'int' ? 1 : 0.05" :value="value(name, rule)" @change="set(name, Number(($event.target as HTMLInputElement).value))"
      >
      <select v-else-if="rule.type === 'enum'" class="input" :value="value(name, rule)" @change="set(name, ($event.target as HTMLSelectElement).value)">
        <option v-for="option in rule.options" :key="option" :value="option">{{ t(`studio.params.options.${option}`, option) }}</option>
      </select>
      <span v-else-if="rule.type === 'trackKeys'" class="keys">
        <button v-for="track in tracks" :key="track.key" type="button" class="chip" :aria-pressed="selected(name, track.key)" @click="toggleKey(name, track.key, rule.max)">{{ track.label }}</button>
      </span>
      <span v-else class="meta">{{ t('studio.params.fromScene') }}</span>
    </label>
  </div>
</template>

<style scoped lang="scss">
.form { display: grid; gap: var(--space-2); }
.keys { display: flex; flex-wrap: wrap; gap: 4px; .chip { background: none; cursor: pointer; &[aria-pressed='true'] { border-color: var(--accent); color: var(--accent); } } }
</style>
