<script setup lang="ts">
/**
 * A native experiment: SynthMate builds the variant on a copy and plays it; MusicLens only asks. "Volver al original"
 * cancels the preview. Applying it for good is never offered here: that is confirmed by the person in SynthMate.
 */
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import ParamsForm from '@/components/studio/ParamsForm.vue'
import { useConnectStore } from '@/stores/connect'
import { useSongStore } from '@/stores/song'
import type { ExperimentTypeSpec } from '@/studio/types'

const props = defineProps<{ type: ExperimentTypeSpec }>()
const connect = useConnectStore()
const song = useSongStore()
const { t } = useI18n()

const params = ref<Record<string, unknown>>({})
const experimentId = ref<string | null>(null)
const busy = ref(false)
const lastCommandId = ref<string | null>(null)

const link = computed(() => connect.linkFor(song.id))
const canPreview = computed(() => Boolean(link.value?.permissions.includes('experiment.temporary')))
const lastOutcome = computed(() => connect.commands.find((item) => item.commandId === lastCommandId.value) ?? null)

async function preview(): Promise<void> {
  if (!link.value) return
  busy.value = true
  try {
    const outcome = await connect.previewExperiment(props.type.id, params.value, link.value.sessionId)
    lastCommandId.value = outcome.commandId
    experimentId.value = outcome.status === 'rejected' || outcome.status === 'failed' ? null : outcome.experiment.id
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    busy.value = false
  }
}

async function backToOriginal(): Promise<void> {
  if (!link.value || !experimentId.value) return
  busy.value = true
  try {
    const outcome = await connect.cancelExperiment(experimentId.value, link.value.sessionId)
    lastCommandId.value = outcome.commandId
    experimentId.value = null
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    busy.value = false
  }
}

watch(() => props.type.id, () => {
  params.value = {}
  experimentId.value = null
})
</script>

<template>
  <div class="native">
    <p class="meta">{{ t('connect.experiments.native') }}</p>
    <p v-if="type.hypothesis">{{ t('connect.experiments.hypothesis', { text: type.hypothesis }) }}</p>
    <ParamsForm v-model="params" :schema="type.params" />
    <p v-if="!canPreview" class="notice warning">{{ t('connect.experiments.needsLink') }}</p>
    <div class="actions">
      <button class="btn primary small" :disabled="!canPreview || busy" @click="preview">{{ t('connect.experiments.preview') }}</button>
      <button class="btn quiet small" :disabled="!experimentId || busy" @click="backToOriginal">{{ t('connect.experiments.cancel') }}</button>
    </div>
    <p v-if="lastOutcome" class="meta">
      {{ t(`connect.status.${lastOutcome.status}`) }}<template v-if="lastOutcome.reason"> · {{ lastOutcome.reason }}</template>
    </p>
  </div>
</template>

<style scoped lang="scss">
.native { display: grid; gap: var(--space-2); p { margin: 0; } }
.actions { display: flex; gap: var(--space-2); }
</style>
