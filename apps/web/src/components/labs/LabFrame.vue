<script setup lang="ts">
/** Common frame of a lab: title, question, modes, loading/error states, findings and limitations. */
import { computed, inject, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Finding, PaneState } from '@/studio/types'
import { isUnmetRequirement } from '@/studio/useAnalysis'
import { LAB_SIZE } from '@/studio/useLab'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import { textScale, type PaneSize } from '@/utils/fit'
import { formatRange } from '@/utils/time'

const props = defineProps<{
  pane: PaneState
  index: number
  loading?: boolean
  error?: string | null
  findings?: Finding[]
  limitations?: string[]
  empty?: string | null
}>()
const emit = defineEmits<{ retry: [] }>()
const studio = useStudioStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const showNotes = ref(false)
const bodyElement = ref<HTMLElement>()
// Free size of the body, shared with the lab so its drawing can use the space; text grows on big panes.
const paneSize = inject(LAB_SIZE, ref<PaneSize>({ width: 0, height: 0 }))
const bodyStyle = computed(() => ({ '--lab-scale': String(textScale(paneSize.value)) }))

const spec = computed(() => studio.visualization(props.pane.visualization))
const modes = computed(() => spec.value?.modes ?? [])
const findingList = computed(() => props.findings ?? [])
const limitationList = computed(() => props.limitations ?? [])

const sizeObserver = new ResizeObserver(([entry]) => {
  if (!entry) return
  paneSize.value = { width: Math.floor(entry.contentRect.width), height: Math.floor(entry.contentRect.height) }
})
watch(bodyElement, (current, previous) => {
  if (previous) sizeObserver.unobserve(previous)
  if (current) sizeObserver.observe(current)
}, { immediate: true, flush: 'post' })
onBeforeUnmount(() => sizeObserver.disconnect())

function setMode(mode: string): void {
  studio.updatePane(props.index, { mode })
}

function focusFinding(finding: Finding): void {
  if (finding.start === undefined || finding.end === undefined) return
  const range = { start: finding.start, end: finding.end }
  workspace.select(range, finding.elements?.filter((key) => !key.includes('#')) ?? [])
  studio.setHighlights([{ ...range, trackKeys: finding.elements ?? [], label: finding.title, tone: 'focus' }])
}

function findingRange(finding: Finding): string {
  return finding.start === undefined || finding.end === undefined ? '' : formatRange({ start: finding.start, end: finding.end })
}
</script>

<template>
  <section class="lab" :class="{ active: studio.activePane === index }" :data-help="`chart.${pane.visualization}`" :aria-label="spec?.title" @pointerdown="studio.activePane = index">
    <header class="head">
      <div class="titles">
        <h2 class="panel-title">{{ spec?.label ?? pane.visualization }}</h2>
        <p class="meta question" :title="spec?.description">{{ spec?.description }}</p>
      </div>
      <div class="tools">
        <slot name="tools" />
        <div v-if="modes.length > 1" class="segmented" role="tablist" :aria-label="t('studio.lab.modes')">
          <button v-for="mode in modes" :key="mode" role="tab" :aria-selected="pane.mode === mode" @click="setMode(mode)">
            {{ t(`studio.modes.${mode}`) }}
          </button>
        </div>
        <button v-if="studio.panes.length > 1" class="btn quiet small icon" :title="t('studio.lab.close')" :aria-label="t('studio.lab.close')" @click="studio.closePane(index)">×</button>
      </div>
    </header>

    <div ref="bodyElement" class="body scroll" :style="bodyStyle">
      <div v-if="error && isUnmetRequirement(error)" class="empty-state">
        <p class="meta" role="status">{{ error }}</p>
      </div>
      <div v-else-if="error" class="empty-state">
        <p class="notice error" role="alert">{{ error }}</p>
        <button class="btn small" @click="emit('retry')">{{ t('common.retry') }}</button>
      </div>
      <div v-else-if="loading && !$slots.default" class="empty-state"><span class="meta">{{ t('studio.lab.computing') }}</span></div>
      <div v-else-if="empty" class="empty-state"><span class="meta">{{ empty }}</span></div>
      <template v-else>
        <div v-if="loading" class="busy meta" aria-live="polite">{{ t('studio.lab.computing') }}</div>
        <slot />
      </template>
    </div>

    <footer v-if="findingList.length || limitationList.length" class="foot">
      <button class="btn quiet small" :aria-expanded="showNotes" @click="showNotes = !showNotes">
        {{ t('studio.lab.findings', { n: findingList.length }) }} · {{ t('studio.lab.limitations', { n: limitationList.length }) }}
      </button>
      <div v-if="showNotes" class="notes scroll">
        <button v-for="finding in findingList" :key="finding.id" class="finding" @click="focusFinding(finding)">
          <span class="kind" :class="finding.kind">{{ t(`studio.kinds.${finding.kind}`) }}</span>
          <span class="finding-title">{{ finding.title }}</span>
          <span class="num meta">{{ findingRange(finding) }}</span>
          <span class="meta body-text">{{ finding.body }}</span>
        </button>
        <p v-for="(item, i) in limitationList" :key="`l${i}`" class="meta limitation">⚠ {{ item }}</p>
      </div>
    </footer>
  </section>
</template>

<style scoped lang="scss">
.lab {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  border: 1px solid var(--border);
  border-radius: var(--radius-l);
  background: var(--panel-1);
  overflow: hidden;

  &.active {
    border-color: var(--border-strong);
  }
}

.head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--border);
}

.titles {
  flex: 1 1 180px;
  min-width: 0;
}

.question {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.tools .segmented {
  flex-wrap: wrap;
  max-width: 100%;
}

.tools {
  display: flex;
  min-width: 0;
  max-width: 100%;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-left: auto;
}

.body {
  position: relative;
  flex: 1;
  min-height: 0;
  padding: var(--space-3);
}

.busy {
  position: absolute;
  top: 6px;
  right: 12px;
}

.foot {
  flex: none;
  max-height: 40%;
  display: flex;
  flex-direction: column;
  padding: var(--space-1) var(--space-2);
  border-top: 1px solid var(--border);
  background: var(--panel-2);
}

.notes {
  display: grid;
  gap: 2px;
  padding: var(--space-1) 0;
}

.finding {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 2px var(--space-2);
  align-items: center;
  padding: 4px 6px;
  border: 0;
  border-radius: var(--radius-s);
  background: none;
  text-align: left;
  cursor: pointer;

  &:hover {
    background: var(--raised);
  }
}

.finding-title {
  font-weight: 600;
}

.body-text {
  grid-column: 1 / -1;
}

.limitation {
  padding: 2px 6px;
}
</style>
