<script setup lang="ts">
import { Check, X } from '@lucide/vue'
import { useI18n } from 'vue-i18n'
import type { Identity } from '@/api/types'

defineProps<{ proposals: Identity['proposals'] }>()
const emit = defineEmits<{ resolve: [proposalId: string, accept: boolean] }>()
const { t, te } = useI18n()

function readable(value: unknown): string {
  if (Array.isArray(value)) return value.map((item) => item.url ?? String(item)).join(', ')
  return String(value)
}

function sourceLabel(source: string): string {
  return te(`identity.proposalSources.${source}`) ? t(`identity.proposalSources.${source}`) : source
}
</script>

<template>
  <section v-if="proposals.length" class="proposals" :aria-label="t('identity.proposalsTitle')">
    <h3>{{ t('identity.proposalsTitle') }}</h3>
    <ul>
      <li v-for="proposal in proposals" :key="proposal.id">
        <div>
          <strong>{{ t(`identity.fields.${proposal.field}`) }}:</strong> {{ readable(proposal.value) }}
          <p class="meta">{{ t('identity.proposalFrom', { source: sourceLabel(proposal.source) }) }} · {{ proposal.reason }}</p>
        </div>
        <div class="buttons">
          <button type="button" class="btn small" @click="emit('resolve', proposal.id, true)"><Check :size="14" />{{ t('identity.accept') }}</button>
          <button type="button" class="btn quiet small" @click="emit('resolve', proposal.id, false)"><X :size="14" />{{ t('identity.reject') }}</button>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.proposals {
  margin-bottom: 16px;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--panel-2);
}

h3 {
  margin-bottom: 6px;
  font-size: var(--text-small);
  font-weight: 600;
}

li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 6px 0;
}

.buttons {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}
</style>
