<script setup lang="ts">
import { Notify } from 'quasar'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Rhythm } from '@/api/types'
import DataTable from '@/components/common/DataTable.vue'
import LineChart from '@/components/common/LineChart.vue'
import { useFocusRange, useRangeLoader } from '@/composables/useFocusRange'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { formatRange, formatTime } from '@/utils/time'

const song = useSongStore()
const player = usePlayerStore()
const { t } = useI18n()
const focus = useFocusRange()
const numerator = ref(4)

const { data, loading, error, reload } = useRangeLoader(focus, (range) =>
  api.get<Rhythm>(`/projects/${song.id}/rhythm`, { start: range.start.toFixed(2), end: range.end.toFixed(2) }),
)

const tempoCurve = computed(() => song.beatMap?.tempo?.curve ?? [])
const tempoStep = computed(() => {
  const curve = tempoCurve.value
  return curve.length > 1 ? (curve.at(-1)!.time - curve[0]!.time) / (curve.length - 1) : 1
})
const tableRows = computed(() =>
  (data.value?.layers ?? []).map((layer) => [layer.label, layer.onsets, layer.onsetsPerSecond.toFixed(2), layer.grid ? `${Math.round(layer.grid.offbeatShare * 100)} %` : null, layer.method]),
)

function cellsFor(strength: number[], beatsPerBar: number, subdivisions: number) {
  return strength.map((value, index) => ({ value, onBeat: index % subdivisions === 0, downbeat: index === 0, index, beatsPerBar }))
}

async function correct(kind: string, payload: Record<string, unknown>): Promise<void> {
  try {
    await song.correct(kind, payload)
    await reload()
  } catch (failure) {
    Notify.create({ type: 'negative', message: (failure as Error).message })
  }
}
</script>

<template>
  <div class="rhythm">
    <section class="layers">
      <h4 class="label">{{ t('rhythm.grid') }} · <span class="num">{{ formatRange(focus) }}</span></h4>
      <p class="meta">{{ t('rhythm.gridHint') }}</p>
      <p v-if="error" class="notice error">{{ error }}</p>
      <p v-else-if="loading && !data" class="meta">{{ t('common.loading') }}</p>
      <template v-else-if="data">
        <p v-if="!data.layers.some((layer) => layer.grid)" class="notice">{{ t('rhythm.noGrid') }}</p>
        <div v-for="layer in data.layers" :key="layer.trackKey" class="layer">
          <span class="name" :title="layer.method">{{ layer.label }}</span>
          <div v-if="layer.grid" class="grid" :style="{ gridTemplateColumns: `repeat(${layer.grid.strength.length}, 1fr)` }">
            <span
              v-for="cell in cellsFor(layer.grid.strength, layer.grid.beatsPerBar, layer.grid.subdivisions)" :key="cell.index"
              :class="{ beat: cell.onBeat }" :style="{ '--strength': cell.value }" :title="`${Math.round(cell.value * 100)} %`"
            />
          </div>
          <span v-else class="meta">—</span>
          <span class="meta num">{{ t('rhythm.density', { n: layer.onsetsPerSecond.toFixed(1) }) }}</span>
          <span v-if="layer.grid" class="meta num">{{ t('rhythm.offbeat') }} {{ Math.round(layer.grid.offbeatShare * 100) }} %</span>
        </div>
        <DataTable :caption="t('rhythm.grid')" :columns="[t('detail.track'), t('rhythm.onsets'), t('rhythm.onsetsPerSecond'), t('rhythm.offbeat'), t('rhythm.method')]" :rows="tableRows" />
      </template>
    </section>

    <section class="pulse">
      <p v-if="song.beatMap?.pulse && !song.beatMap.pulse.clear" class="notice warning">
        {{ t('workspace.noPulse') }} · {{ t('rhythm.pulseReason') }}: {{ song.beatMap.pulse.reason }}
      </p>
      <LineChart
        v-if="tempoCurve.length > 1" :label="t('rhythm.tempoCurve')" unit="ppm" :values="tempoCurve.map((point) => point.bpm)"
        :start="tempoCurve[0]!.time" :step="tempoStep" color="var(--role-pulso)"
      />
      <h4 class="label">{{ t('rhythm.corrections') }}</h4>
      <div class="actions">
        <button class="btn small" :disabled="!song.beats.length" @click="correct('beat.scale', { factor: 'halve' })">{{ t('rhythm.halve') }}</button>
        <button class="btn small" :disabled="!song.beats.length" @click="correct('beat.scale', { factor: 'double' })">{{ t('rhythm.double') }}</button>
      </div>
      <div class="actions">
        <label class="field inline"><span>{{ t('rhythm.numerator') }}</span>
          <input v-model.number="numerator" class="input" type="number" min="2" max="15" /></label>
        <button class="btn small" :disabled="!song.beats.length" @click="correct('beat.downbeat', { time: Number(player.position.toFixed(3)), numerator })">
          {{ t('rhythm.setDownbeat') }} · <span class="num">{{ formatTime(player.position, 2) }}</span>
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.rhythm {
  display: grid;
  grid-template-columns: minmax(360px, 1.6fr) minmax(240px, 1fr);
  gap: 24px;
  height: 100%;
  padding: 12px 16px;
  overflow: auto;
}

.layers,
.pulse {
  display: grid;
  align-content: start;
  gap: 8px;
}

.layer {
  display: grid;
  grid-template-columns: 140px minmax(160px, 1fr) 84px 110px;
  gap: 10px;
  align-items: center;
  font-size: 12px;

  .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.grid {
  display: grid;
  gap: 2px;

  span {
    height: 16px;
    border-radius: 2px;
    background: color-mix(in srgb, var(--accent) calc(var(--strength) * 100%), var(--panel));

    &.beat {
      box-shadow: inset 0 -2px 0 var(--grid-strong);
    }
  }
}

.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.field.inline {
  display: flex;
  align-items: center;
  gap: 6px;

  .input {
    width: 64px;
    min-height: 28px;
  }
}
</style>
