<script setup lang="ts">
/** The manual's reference tables: keyboard shortcuts or the bilingual glossary. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { GLOSSARY, SHORTCUTS } from '@/manual/content'

const props = defineProps<{ kind: 'shortcuts' | 'glossary' }>()
const { t } = useI18n()

const scopes = computed(() =>
  (['global', 'workspace', 'piano'] as const).map((scope) => ({
    scope, title: t(`manual.shortcuts.scopes.${scope}`), items: SHORTCUTS.filter((item) => item.scope === scope),
  })),
)
const terms = computed(() =>
  GLOSSARY.map((id) => ({
    id, es: t(`manual.glossary.terms.${id}.es`), en: t(`manual.glossary.terms.${id}.en`),
    definition: t(`manual.glossary.terms.${id}.definition`),
  })).sort((a, b) => a.es.localeCompare(b.es, 'es')),
)
</script>

<template>
  <div v-if="props.kind === 'shortcuts'" class="reference">
    <table v-for="group in scopes" :key="group.scope" class="table">
      <caption>{{ group.title }}</caption>
      <tbody>
        <tr v-for="item in group.items" :key="item.id">
          <th scope="row"><kbd v-for="key in item.keys" :key="key">{{ key }}</kbd></th>
          <td>{{ t(`manual.shortcuts.items.${item.id}`) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  <table v-else class="table glossary">
    <thead>
      <tr>
        <th scope="col">{{ t('manual.glossary.term') }}</th>
        <th scope="col">{{ t('manual.glossary.english') }}</th>
        <th scope="col">{{ t('manual.glossary.definition') }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="term in terms" :id="`glossary.${term.id}`" :key="term.id">
        <th scope="row">{{ term.es }}</th>
        <td lang="en">{{ term.en }}</td>
        <td>{{ term.definition }}</td>
      </tr>
    </tbody>
  </table>
</template>

<style scoped lang="scss">
.reference {
  display: grid;
  gap: var(--space-3);
}

.table {
  width: 100%;
  border-collapse: collapse;
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--panel);
  font-size: var(--text-small);

  caption {
    padding: var(--space-2) 0;
    color: var(--text-3);
    text-align: left;
  }

  th,
  td {
    padding: var(--space-1) var(--space-3);
    border-top: 1px solid var(--border);
    text-align: left;
    vertical-align: top;
  }

  tbody th {
    width: 30%;
    font-weight: 500;
  }

  tr:target {
    background: var(--accent-soft);
  }
}

.glossary td:nth-child(2) {
  color: var(--text-2);
  white-space: nowrap;
}

kbd {
  margin-right: 4px;
  padding: 0 var(--space-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  font-family: var(--font-mono);
  font-size: var(--text-micro);
}
</style>
