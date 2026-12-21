<script setup lang="ts">
/**
 * A recognition exercise: the person answers first (an option, or only in their head), then sees what the data
 * support. It never grades: a different answer is an invitation to listen again, not a mistake.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Recognition } from '@/studio/types'

const props = defineProps<{ recognition: Recognition }>()
const emit = defineEmits<{ answered: [text: string]; relisten: [] }>()
const { t } = useI18n()

const chosen = ref<string[]>([])
const shown = ref(false)

const supported = computed(() => props.recognition.options.filter((option) => option.supported).map((option) => option.id))
const matches = computed(() => chosen.value.length > 0 && chosen.value.every((id) => supported.value.includes(id)))

function toggle(id: string): void {
  if (shown.value) return
  chosen.value = chosen.value.includes(id) ? chosen.value.filter((item) => item !== id) : [...chosen.value, id]
}

function show(): void {
  shown.value = true
  const labels = props.recognition.options.filter((option) => chosen.value.includes(option.id)).map((option) => option.label)
  emit('answered', labels.length ? labels.join(', ') : t('learning.recognition.mental'))
}
</script>

<template>
  <section class="exercise" :aria-label="t('learning.recognition.label')">
    <p class="question"><strong>{{ recognition.question }}</strong></p>
    <div class="options" role="group">
      <button
        v-for="option in recognition.options" :key="option.id" type="button" class="option"
        :class="{ supported: shown && option.supported }" :aria-pressed="chosen.includes(option.id)" @click="toggle(option.id)"
      >
        {{ option.label }}
        <span v-if="shown && option.supported" class="meta">· {{ t('learning.recognition.supported') }}</span>
      </button>
    </div>
    <div v-if="!shown" class="row">
      <button class="btn small" @click="show">{{ chosen.length ? t('learning.recognition.check') : t('learning.recognition.thought') }}</button>
    </div>
    <div v-else class="result" role="status">
      <p>{{ recognition.evidence }}</p>
      <p class="meta">{{ matches ? t('learning.recognition.agree') : t('learning.recognition.differ') }}</p>
      <button class="btn quiet small" @click="emit('relisten')">{{ t('learning.relisten') }}</button>
    </div>
  </section>
</template>

<style scoped lang="scss">
.exercise { display: grid; gap: var(--space-1); padding: var(--space-2); border: 1px dashed var(--border-strong); border-radius: var(--radius-m); }
.question { margin: 0; }
.options { display: flex; flex-wrap: wrap; gap: 4px; }
.option {
  padding: 3px 10px; border: 1px solid var(--border); border-radius: 999px; background: none; color: var(--text-2); cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); color: var(--text); }
  &.supported { background: var(--accent-soft); }
}
.row { display: flex; gap: 4px; }
.result { display: grid; gap: 4px; p { margin: 0; } }
</style>
