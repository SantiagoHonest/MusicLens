<script setup lang="ts">
/**
 * Discoveries (Composition Insights): compositional decisions the data show, as cards, or grouped by perspective
 * (horizontal, vertical, generative, sonic, perceptual). Cards in the lab's region come first.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import InsightCard from './insights/InsightCard.vue'
import type { Insight } from '@/studio/pedagogy'
import type { PaneState } from '@/studio/types'
import { insightScene } from '@/studio/insightScene'
import { applyScene } from '@/studio/orchestrator'
import { useLab } from '@/studio/useLab'
import { useInsightsStore } from '@/stores/insights'
import { useListeningStore } from '@/stores/listening'

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const insights = useInsightsStore()
const listening = useListeningStore()
const { t } = useI18n()

const perspective = ref<string | null>(null)
const message = ref<string | null>(null)

const techniqueFilter = computed(() => (props.pane.params?.techniqueId as string | undefined) ?? null)
const inRegion = (item: Insight) => item.end > lab.region.value.start && item.start < lab.region.value.end
const filtered = computed(() =>
  insights.visible
    .filter((item) => !techniqueFilter.value || item.techniqueId === techniqueFilter.value)
    .filter((item) => !perspective.value || item.perspectives.includes(perspective.value))
    .filter(inRegion)
    .sort((a, b) => b.priority - a.priority),
)
const perspectives = computed(() => insights.catalog?.perspectives ?? [])
const groups = computed(() =>
  perspectives.value
    .map((item) => ({ ...item, insights: filtered.value.filter((insight) => insight.perspectives[0] === item.id) }))
    .filter((group) => group.insights.length),
)
const notFound = computed(() =>
  (insights.result?.notFound ?? []).map((id) => insights.technique(id)?.concept ?? id).join(', '),
)
const version = computed(() => `${lab.song.loadedRun ?? ''}:${lab.song.history.active}`)
const empty = computed(() => (insights.result && !filtered.value.length ? t('insights.empty') : null))

function load(force = false): void {
  if (lab.song.id) void insights.load(lab.song.id, version.value, force)
}

function listen(insight: Insight): void {
  listening.prepare(insight.listen, insight.title)
  void listening.start()
}

function open(insight: Insight): void {
  void applyScene(insightScene(lab.song.id, insight))
}

async function feedback(insight: Insight, status: 'confirmed' | 'rejected' | 'unsure'): Promise<void> {
  try {
    await insights.setFeedback(insight.id, { status })
    message.value = null
  } catch (failure) {
    message.value = (failure as Error).message
  }
}

async function save(insight: Insight): Promise<void> {
  try {
    await insights.save(insight.id)
    message.value = t('insights.saved')
  } catch (failure) {
    message.value = (failure as Error).message
  }
}

watch(() => [lab.song.id, version.value], () => load(), { immediate: true })
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="insights.loading" :error="insights.error" :empty="empty"
    :limitations="insights.result?.limitations" @retry="load(true)"
  >
    <template #tools>
      <select v-model="perspective" class="input small" :aria-label="t('insights.perspective')">
        <option :value="null">{{ t('insights.allPerspectives') }}</option>
        <option v-for="item in perspectives" :key="item.id" :value="item.id">{{ item.label }}</option>
      </select>
      <label v-if="insights.rejectedCount" class="meta toggle">
        <input v-model="insights.showRejected" type="checkbox"> {{ t('insights.showRejected', { n: insights.rejectedCount }) }}
      </label>
    </template>

    <p v-if="message" class="meta" role="status">{{ message }}</p>
    <div v-if="pane.mode === 'perspectives'" class="groups">
      <section v-for="group in groups" :key="group.id" class="group">
        <h3 class="panel-title">{{ group.label }}</h3>
        <p class="meta">{{ group.question }}</p>
        <InsightCard
          v-for="item in group.insights" :key="item.id" :insight="item" :track-label="lab.label"
          @listen="listen" @open="open" @feedback="feedback" @save="save"
        />
      </section>
    </div>
    <div v-else class="cards">
      <InsightCard
        v-for="item in filtered" :key="item.id" :insight="item" :track-label="lab.label"
        @listen="listen" @open="open" @feedback="feedback" @save="save"
      />
    </div>
    <p v-if="notFound" class="meta not-found">{{ t('insights.notFound', { list: notFound }) }}</p>
  </LabFrame>
</template>

<style scoped lang="scss">
.cards, .groups, .group { display: grid; gap: var(--space-2); }
.groups { gap: var(--space-4); }
.group .panel-title { margin: 0; }
.toggle { display: inline-flex; align-items: center; gap: 4px; }
.not-found { margin-top: var(--space-3); }
</style>
