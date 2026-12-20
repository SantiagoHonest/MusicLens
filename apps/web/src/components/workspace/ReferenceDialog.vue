<script setup lang="ts">
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, upload } from '@/api/client'
import type { NoteMetrics, ReferenceEvaluation, ReferenceTrack } from '@/api/types'
import { useSongStore } from '@/stores/song'

const open = defineModel<boolean>({ required: true })
const song = useSongStore()
const { t } = useI18n()
const referenceTracks = ref<ReferenceTrack[]>([])
const trackKey = ref('')
const reference = ref('all')
const toleranceMs = ref(50)
const offsetSec = ref(0)
const results = ref<Record<string, NoteMetrics> | null>(null)
const busy = ref(false)
const input = ref<HTMLInputElement>()

const candidates = computed(() => song.tracks.filter((track) => song.notes.get(track.key)?.length))

watch(open, (value) => {
  if (value && !trackKey.value) trackKey.value = candidates.value[0]?.key ?? ''
})

async function choose(file: File | undefined): Promise<void> {
  if (!file) return
  const form = new FormData()
  form.append('file', file)
  try {
    const answer = await upload<{ tracks: ReferenceTrack[] }>(`/projects/${song.id}/reference`, form, () => undefined, 'PUT')
    referenceTracks.value = answer.tracks
    results.value = null
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

async function evaluate(): Promise<void> {
  busy.value = true
  try {
    const answer = await api.get<ReferenceEvaluation>(`/projects/${song.id}/reference/evaluation`, {
      track: trackKey.value, reference: reference.value, toleranceMs: toleranceMs.value, offsetSec: offsetSec.value,
    })
    referenceTracks.value = answer.referenceTracks
    results.value = answer.results
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    busy.value = false
  }
}

const percent = (value: number | null) => (value == null ? '—' : `${Math.round(value * 100)} %`)
</script>

<template>
  <q-dialog v-model="open">
    <div class="dialog wide" role="dialog" aria-labelledby="reference-title">
      <h2 id="reference-title">{{ t('reference.title') }}</h2>
      <p class="muted">{{ t('reference.intro') }}</p>
      <div class="upload">
        <button class="btn" @click="input?.click()">{{ t('reference.upload') }}</button>
        <span class="meta">{{ referenceTracks.length ? referenceTracks.map((track) => `${track.name} (${track.notes})`).join(' · ') : '' }}</span>
        <input ref="input" type="file" accept=".mid,.midi,audio/midi" hidden @change="choose(($event.target as HTMLInputElement).files?.[0])" />
      </div>
      <div v-if="referenceTracks.length" class="grid">
        <label class="field"><span>{{ t('reference.track') }}</span>
          <select v-model="trackKey" class="input"><option v-for="track in candidates" :key="track.key" :value="track.key">{{ track.label }}</option></select></label>
        <label class="field"><span>{{ t('reference.referenceTrack') }}</span>
          <select v-model="reference" class="input">
            <option value="all">{{ t('reference.all') }}</option>
            <option v-for="track in referenceTracks" :key="track.key" :value="track.key">{{ track.name }}</option>
          </select></label>
        <label class="field"><span>{{ t('reference.tolerance') }} (ms)</span><input v-model.number="toleranceMs" class="input" type="number" min="10" max="500" /></label>
        <label class="field"><span>{{ t('reference.offset') }} (s)</span><input v-model.number="offsetSec" class="input" type="number" step="0.01" min="-60" max="60" /></label>
      </div>
      <table v-if="results" class="data-table">
        <thead><tr><th>{{ t('detail.source') }}</th><th>{{ t('reference.precision') }}</th><th>{{ t('reference.recall') }}</th><th>{{ t('reference.f1') }}</th><th>{{ t('reference.offsets') }}</th><th>{{ t('reference.deviation') }}</th></tr></thead>
        <tbody>
          <tr v-for="(metrics, source) in results" :key="source">
            <td>{{ source }}</td>
            <td class="num">{{ percent(metrics.precision) }}</td>
            <td class="num">{{ percent(metrics.recall) }}</td>
            <td class="num"><strong>{{ percent(metrics.f1) }}</strong></td>
            <td class="num">{{ percent(metrics.offsetAccuracy) }}</td>
            <td class="num">{{ metrics.meanOnsetDeviationMs == null ? '—' : `${metrics.meanOnsetDeviationMs.toFixed(0)} ms` }}</td>
          </tr>
        </tbody>
      </table>
      <p class="meta">{{ t('reference.explain') }}</p>
      <div class="actions">
        <button class="btn quiet" @click="open = false">{{ t('common.close') }}</button>
        <button class="btn primary" :disabled="!referenceTracks.length || !trackKey || busy" @click="evaluate">{{ t('reference.evaluate') }}</button>
      </div>
    </div>
  </q-dialog>
</template>

<style scoped lang="scss">
.wide {
  width: min(720px, 94vw);
}

.upload {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 14px 0;
}

.grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin-bottom: 14px;
}

table {
  margin-bottom: 10px;
}
</style>
