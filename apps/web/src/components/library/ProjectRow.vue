<script setup lang="ts">
import { Ellipsis, FileAudio, Mic, Music, Radio } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import type { Job, Project } from '@/api/types'
import FormStrip from '@/components/common/FormStrip.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { formatDate, formatTime } from '@/utils/time'

const props = defineProps<{ project: Project; job?: Job }>()
defineEmits<{ edit: []; remove: []; reanalyse: []; cancel: [jobId: string] }>()
const { t } = useI18n()
const router = useRouter()

const running = computed(() => props.job && ['queued', 'running'].includes(props.job.status))
const status = computed(() => (running.value ? props.job!.status : props.project.analysisStatus))
const icon = computed(() => ({ midi: Music, recording: Mic, audio: FileAudio, synthmate: Radio })[props.project.sourceType])
const native = computed(() => props.project.native ?? null)
const staleRevision = computed(() => native.value && native.value.analysedRevision !== native.value.latestRevision)
const stageLabel = computed(() => (props.job?.stage && running.value ? t(`stages.${props.job.stage}`) : null))

function open(): void {
  void router.push(`/song/${props.project.id}`)
}
</script>

<template>
  <div class="row" role="row" tabindex="0" @click="open" @keydown.enter="open">
    <span class="title" role="cell">
      <component :is="icon" :size="16" class="kind" aria-hidden="true" />
      <span>
        <strong class="music">{{ project.displayTitle }}</strong>
        <span v-if="native" class="meta">
          <span class="chip">{{ t('connect.library.badge', { revision: native.latestRevision }) }}</span>
          <span v-if="staleRevision && native.analysedRevision !== null"> {{ t('connect.library.stale', { revision: native.analysedRevision }) }}</span>
        </span>
        <span v-else class="meta">{{ project.artist || t('library.noArtist') }}</span>
      </span>
    </span>
    <span role="cell" class="form"><FormStrip :form="project.form" :duration="project.duration" /></span>
    <span role="cell" class="num right">{{ project.duration ? formatTime(project.duration) : '—' }}</span>
    <span role="cell" class="state">
      <StatusBadge :status="status" :progress="running ? job?.progress : null" />
      <span v-if="stageLabel" class="meta">{{ stageLabel }}</span>
    </span>
    <span role="cell" class="meta">{{ formatDate(project.openedAt) }}</span>
    <span role="cell" @click.stop>
      <button class="btn quiet small icon" :aria-label="t('library.actionsFor', { title: project.displayTitle })">
        <Ellipsis :size="16" />
        <q-menu auto-close anchor="bottom right" self="top right">
          <div class="menu">
            <button class="menu-item" @click="$emit('edit')">{{ t('library.rename') }}</button>
            <button v-if="running" class="menu-item" @click="$emit('cancel', job!.id)">{{ t('library.cancelAnalysis') }}</button>
            <button v-else class="menu-item" @click="$emit('reanalyse')">{{ t('library.reanalyse') }}</button>
            <button class="menu-item danger" @click="$emit('remove')">{{ t('common.delete') }}</button>
          </div>
        </q-menu>
      </button>
    </span>
  </div>
</template>

<style scoped lang="scss">
.row {
  display: grid;
  grid-template-columns: minmax(170px, 2.2fr) minmax(90px, 1.6fr) 64px 120px 120px 40px;
  gap: 16px;
  align-items: center;
  min-height: 56px;
  padding: 6px 12px;
  border-bottom: 1px solid var(--border);
  cursor: pointer;
  transition: background 100ms;

  &:hover {
    background: var(--surface);
  }
}

.title {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;

  > span {
    display: grid;
    min-width: 0;
  }

  strong {
    overflow: hidden;
    font-size: 15px;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.kind {
  flex: none;
  color: var(--text-2);
}

.right {
  text-align: right;
}

.state {
  display: grid;
}

.menu {
  min-width: 190px;
  padding: 4px 0;
}

@media (max-width: 900px) {
  .row {
    grid-template-columns: 1fr auto 40px;

    > :nth-child(2),
    > :nth-child(5) {
      display: none;
    }

    > :nth-child(4) {
      grid-column: 1;
    }
  }
}
</style>
