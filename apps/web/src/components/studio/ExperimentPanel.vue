<script setup lang="ts">
/** Experiment bench: choose a type, set its parameters, hear original ↔ variant, undo/redo/reset, keep it. */
import { Notify } from 'quasar'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useExperimentsStore } from '@/stores/experiments'
import { useListeningStore } from '@/stores/listening'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { formatRange } from '@/utils/time'
import NativeExperiment from '@/components/connect/NativeExperiment.vue'
import ParamsForm from './ParamsForm.vue'

const experiments = useExperimentsStore()
const studio = useStudioStore()
const song = useSongStore()
const player = usePlayerStore()
const listening = useListeningStore()
const { t } = useI18n()

const chosenType = ref('')
const observation = ref('')
const busy = ref(false)

/** Native types (sm_*) need a SynthMate project; the others work on any analysed song. */
const isNative = computed(() => song.project?.sourceType === 'synthmate')
const types = computed(() => (studio.catalog?.experiments ?? []).filter((item) => isNative.value || !item.changeKind))
const chosenSpec = computed(() => types.value.find((item) => item.id === chosenType.value) ?? null)
const params = computed({
  get: () => experiments.params,
  set: (value) => experiments.setParams(value),
})

async function create(): Promise<void> {
  if (!chosenType.value || !song.id) return
  busy.value = true
  try {
    await experiments.create(song.id, chosenType.value, {})
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    busy.value = false
  }
}

/** Listen to the side that is active (A or B) on the experiment region; stepwise plans run their sequence. */
async function listenCurrentSide(): Promise<void> {
  const region = experiments.region
  const plan = experiments.plan
  if (!plan) return
  if (plan.steps.length) {
    listening.prepare(plan.steps, experiments.type?.label ?? null)
    await listening.start()
    return
  }
  await player.setLoop(region)
  await player.play(region.start)
}

async function save(): Promise<void> {
  await experiments.save(observation.value || undefined)
  if (!experiments.error) Notify.create({ message: t('studio.experiments.saved'), timeout: 1800 })
}
</script>

<template>
  <section class="bench">
    <template v-if="!experiments.current">
      <p class="meta">{{ t('studio.experiments.intro') }}</p>
      <label class="field">
        <span>{{ t('studio.experiments.type') }}</span>
        <select v-model="chosenType" class="input">
          <option value="" disabled>{{ t('studio.experiments.choose') }}</option>
          <option v-for="item in types" :key="item.id" :value="item.id">{{ item.label }}</option>
        </select>
      </label>
      <NativeExperiment v-if="chosenSpec?.changeKind" :type="chosenSpec" />
      <button v-else class="btn primary small" :disabled="!chosenType || busy" @click="create">{{ t('studio.experiments.create') }}</button>
      <ul v-if="experiments.list.length" class="saved">
        <li v-for="item in experiments.list" :key="item.id"><button class="link" @click="experiments.open(item)">{{ item.title }}</button> <span v-if="item.saved" class="chip">{{ t('studio.experiments.kept') }}</span></li>
      </ul>
    </template>
    <template v-else>
      <header>
        <strong>{{ experiments.current.title }}</strong>
        <span class="meta num">{{ formatRange(experiments.region) }}</span>
      </header>
      <ParamsForm v-if="experiments.type" v-model="params" :schema="experiments.type.params" />
      <div v-if="experiments.plan" class="plan meta">
        <p v-if="experiments.plan.changed.length">{{ t('studio.experiments.changed') }}: {{ experiments.plan.changed.join(', ') }}</p>
        <p v-if="experiments.plan.kept.length">{{ t('studio.experiments.kept') }}: {{ experiments.plan.kept.length }}</p>
        <p v-for="warning in experiments.plan.warnings" :key="warning" class="notice warning">{{ warning }}</p>
      </div>
      <div class="ab segmented" role="group" :aria-label="t('studio.experiments.ab')">
        <button :aria-pressed="experiments.side === 'original'" @click="experiments.applyOriginal()">A · {{ t('studio.experiments.original') }}</button>
        <button :aria-pressed="experiments.side === 'variant'" @click="experiments.applyVariant()">B · {{ t('studio.experiments.variant') }}</button>
      </div>
      <div class="row">
        <button class="btn small" @click="listenCurrentSide">{{ t('studio.lab.listen') }}</button>
        <button class="btn quiet small" :disabled="!experiments.canUndo" @click="experiments.undo()">{{ t('common.undo') }}</button>
        <button class="btn quiet small" :disabled="!experiments.canRedo" @click="experiments.redo()">{{ t('common.redo') }}</button>
        <button class="btn quiet small" @click="experiments.reset()">{{ t('studio.experiments.reset') }}</button>
      </div>
      <p class="meta">{{ t('studio.experiments.noJudgement') }}</p>
      <textarea v-model="observation" class="input" rows="3" :placeholder="t('studio.experiments.observation')" />
      <div class="row">
        <button class="btn primary small" @click="save">{{ t('studio.experiments.keep') }}</button>
        <button class="btn quiet small" @click="experiments.close()">{{ t('common.close') }}</button>
      </div>
      <p v-if="experiments.error" class="notice error">{{ experiments.error }}</p>
    </template>
  </section>
</template>

<style scoped lang="scss">
.bench { display: grid; gap: var(--space-3); padding: var(--space-3); }
header { display: grid; gap: 2px; }
.plan { display: grid; gap: 4px; }
.ab { width: 100%; button { flex: 1; } }
.row { display: flex; flex-wrap: wrap; gap: 4px; }
.saved { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.link { padding: 0; border: 0; background: none; color: var(--accent); cursor: pointer; }
</style>
