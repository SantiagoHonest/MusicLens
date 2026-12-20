<script setup lang="ts">
/** Accessible tabular version of a chart. */
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

defineProps<{ caption: string; columns: string[]; rows: (string | number | null)[][] }>()
const { t } = useI18n()
const open = ref(false)
</script>

<template>
  <div class="table-toggle">
    <button class="btn quiet small" :aria-expanded="open" @click="open = !open">
      {{ open ? t('common.hideData') : t('common.showData') }}
    </button>
    <div v-if="open" class="scroll">
      <table class="data-table">
        <caption class="visually-hidden">{{ caption }}</caption>
        <thead><tr><th v-for="column in columns" :key="column" scope="col">{{ column }}</th></tr></thead>
        <tbody>
          <tr v-for="(row, index) in rows" :key="index">
            <td v-for="(cell, column) in row" :key="column" class="num">{{ cell ?? '—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.scroll {
  max-height: 220px;
  overflow: auto;
}
</style>
