<script setup lang="ts">
/** Choose, explicitly, which waiting research session this recording belongs to. Shown only if some are waiting. */
import { useI18n } from 'vue-i18n'
import type { SessionSummary } from '@/api/types'
import { useResearchStore } from '@/stores/research'

const model = defineModel<string>({ required: true })
const emit = defineEmits<{ pick: [session: SessionSummary | null] }>()
const research = useResearchStore()
const { t } = useI18n()

function onChange(): void {
  emit('pick', research.waiting.find((session) => session.id === model.value) ?? null)
}
</script>

<template>
  <label v-if="research.waiting.length" class="field" data-testid="session-picker">
    <span>{{ t('research.picker') }}</span>
    <select v-model="model" class="input" @change="onChange">
      <option value="">{{ t('research.pickerNone') }}</option>
      <option v-for="session in research.waiting" :key="session.id" :value="session.id">{{ session.title }}</option>
    </select>
    <small class="meta">{{ t('research.pickerHint') }}</small>
  </label>
</template>
