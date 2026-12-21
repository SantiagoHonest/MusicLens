<script setup lang="ts">
/**
 * Visual editor of a track's musical functions (up to four). Saving writes a versioned `track.update` correction:
 * the original estimate is kept, analyses that depend on functions are recomputed, and «Volver a la estimación»
 * or undo bring the estimate back.
 */
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Track } from '@/api/types'
import { useSongStore } from '@/stores/song'
import { familyColor } from '@/utils/music'

type FunctionId = Track['functions'][number]['function']
type Family = Track['functions'][number]['family']

const FUNCTION_FAMILIES: [FunctionId, Family][] = [
  ['foundation', 'harmony'], ['bass', 'bass'], ['pad', 'harmony'], ['pulse', 'pulse'], ['ostinato', 'pulse'],
  ['lead', 'melody'], ['countermelody', 'counterpoint'], ['counterpoint', 'counterpoint'], ['sparkle', 'texture'],
  ['texture', 'texture'], ['percussion', 'percussion'], ['tension', 'harmony'], ['transition', 'texture'],
  ['accent', 'percussion'], ['structural_silence', 'unclassified'],
]
const MAX_FUNCTIONS = 4

const props = defineProps<{ track: Track | null }>()
const emit = defineEmits<{ close: [] }>()
const song = useSongStore()
const { t } = useI18n()

const chosen = ref<FunctionId[]>([])
const saving = ref(false)

const open = computed({ get: () => Boolean(props.track), set: (value) => !value && emit('close') })
const userAssigned = computed(() => props.track?.functions.some((item) => item.basis === 'user') ?? false)
/** The estimate: kept aside once the user replaced it, otherwise the current functions. */
const estimate = computed(() => (userAssigned.value ? props.track?.detectedFunctions ?? [] : props.track?.functions ?? []))
const estimateIds = computed(() => new Set(estimate.value.map((item) => item.function)))
const full = computed(() => chosen.value.length >= MAX_FUNCTIONS)

function toggle(id: FunctionId): void {
  if (chosen.value.includes(id)) chosen.value = chosen.value.filter((item) => item !== id)
  else if (!full.value) chosen.value = [...chosen.value, id]
}

async function apply(payload: Record<string, unknown>): Promise<void> {
  if (!props.track) return
  saving.value = true
  try {
    await song.correct('track.update', { trackKey: props.track.key, ...payload })
    emit('close')
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    saving.value = false
  }
}

watch(() => props.track, (track) => {
  chosen.value = (track?.functions ?? []).map((item) => item.function)
})
</script>

<template>
  <q-dialog v-model="open">
    <form v-if="track" class="dialog" @submit.prevent="apply({ functions: chosen })">
      <h2>{{ t('functionEditor.title', { name: track.label }) }}</h2>
      <p class="meta">{{ t('functionEditor.intro', { n: MAX_FUNCTIONS }) }}</p>
      <div class="options" role="group" :aria-label="t('functionEditor.options')">
        <button
          v-for="[id, family] in FUNCTION_FAMILIES" :key="id" type="button" class="option" :aria-pressed="chosen.includes(id)"
          :disabled="full && !chosen.includes(id)" :title="t(`functionEditor.descriptions.${id}`)" @click="toggle(id)"
        >
          <span class="dot" :style="{ background: familyColor(family) }" />{{ t(`functions.${id}`) }}
          <span v-if="estimateIds.has(id)" class="meta estimated">{{ t('functionEditor.estimated') }}</span>
        </button>
      </div>
      <section v-if="estimate.length" class="estimate">
        <h3 class="meta label">{{ t('functionEditor.estimate') }}</h3>
        <p v-for="item in estimate" :key="item.function" class="meta">
          <strong>{{ t(`functions.${item.function}`) }}</strong> · {{ item.confidence }} · {{ item.reasons.join('; ') }}
        </p>
      </section>
      <p class="meta">{{ t('functionEditor.effect') }}</p>
      <div class="actions">
        <button v-if="userAssigned" type="button" class="btn quiet" :disabled="saving" @click="apply({ resetFunctions: true })">{{ t('functionEditor.reset') }}</button>
        <button type="button" class="btn quiet" @click="emit('close')">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn primary" :disabled="saving || !chosen.length">{{ t('common.save') }}</button>
      </div>
    </form>
  </q-dialog>
</template>

<style scoped lang="scss">
.options { display: flex; flex-wrap: wrap; gap: var(--space-1); margin: var(--space-2) 0; }
.option {
  display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border: 1px solid var(--border);
  border-radius: 999px; background: none; color: var(--text-2); cursor: pointer;
  &[aria-pressed='true'] { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
  &:disabled { opacity: 0.4; cursor: default; }
}
.dot { width: 8px; height: 8px; border-radius: 50%; }
.estimated { font-size: 10px; }
.estimate { display: grid; gap: 2px; }
.estimate p { margin: 0; }
.label { margin: 0; text-transform: uppercase; letter-spacing: 0.04em; }
</style>
