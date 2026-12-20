<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Features } from '@/api/types'
import DataTable from '@/components/common/DataTable.vue'
import LineChart from '@/components/common/LineChart.vue'
import { useFocusRange, useRangeLoader } from '@/composables/useFocusRange'
import { useSongStore } from '@/stores/song'
import { formatRange, formatTime } from '@/utils/time'

const song = useSongStore()
const { t } = useI18n()
const focus = useFocusRange()
const COLORS: Record<string, string> = {
  rms_db: 'var(--accent)', centroid: 'var(--role-destellos)', density: 'var(--role-pulso)',
  band_low: 'var(--role-base)', band_mid: 'var(--role-teclas)', band_high: 'var(--role-melodia)',
}
const SHOWN = ['rms_db', 'centroid', 'density', 'band_low', 'band_mid', 'band_high']

const { data, loading, error } = useRangeLoader(focus, (range) =>
  api.get<Features>(`/projects/${song.id}/features`, { start: range.start.toFixed(2), end: range.end.toFixed(2), points: 300 }),
)

const series = computed(() => (data.value?.series ?? []).filter((item) => SHOWN.includes(item.name)))
const tableRows = computed(() => {
  const features = data.value
  if (!features?.hopSec || !series.value.length) return []
  const step = Math.max(1, Math.floor(series.value[0]!.values.length / 60))
  const rows: (string | number | null)[][] = []
  for (let index = 0; index < series.value[0]!.values.length; index += step) {
    rows.push([formatTime(features.start + index * features.hopSec, 1), ...series.value.map((item) => item.values[index] ?? null)])
  }
  return rows
})
</script>

<template>
  <div class="texture">
    <header>
      <h4 class="label">{{ t('texture.title', { range: formatRange(focus) }) }}</h4>
      <p class="meta">{{ t('texture.explain') }}</p>
    </header>
    <p v-if="error" class="notice error">{{ error }}</p>
    <p v-else-if="loading && !data" class="meta">{{ t('common.loading') }}</p>
    <p v-else-if="data && !series.length" class="meta">{{ t('common.noData') }}</p>
    <div v-else-if="data" class="charts">
      <LineChart
        v-for="item in series" :key="item.name" :label="item.label" :unit="item.unit" :values="item.values"
        :start="data.start" :step="data.hopSec ?? 1" :color="COLORS[item.name]" :height="48"
      />
    </div>
    <DataTable v-if="data && series.length" :caption="t('texture.title', { range: formatRange(focus) })" :columns="[t('common.time'), ...series.map((item) => `${item.label} (${item.unit})`)]" :rows="tableRows" />
  </div>
</template>

<style scoped lang="scss">
.texture {
  display: grid;
  align-content: start;
  gap: 10px;
  height: 100%;
  padding: 12px 16px;
  overflow: auto;
}

.charts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 12px 24px;
}
</style>
