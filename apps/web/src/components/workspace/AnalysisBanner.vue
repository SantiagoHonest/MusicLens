<script setup lang="ts">
import { CircleAlert, LoaderCircle, TriangleAlert } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLibraryStore } from '@/stores/library'
import { useSongStore } from '@/stores/song'

const emit = defineEmits<{ retry: [stages: string[]]; analyse: [] }>()
const song = useSongStore()
const library = useLibraryStore()
const { t } = useI18n()

const job = computed(() => library.jobFor(song.id))
const stages = computed(() => (job.value?.stages && Object.keys(job.value.stages).length ? job.value.stages : song.project?.stages ?? {}))
const running = computed(() => job.value && ['queued', 'running'].includes(job.value.status))
const problems = computed(() =>
  Object.entries(stages.value).filter(([, stage]) => stage.message && ['degraded', 'skipped', 'failed'].includes(stage.status)),
)
const failed = computed(() => !running.value && ['failed', 'interrupted', 'cancelled'].includes(song.project?.analysisStatus ?? ''))
const RETRYABLE = ['features', 'beats', 'separation', 'transcription', 'harmony', 'structure', 'motifs']
</script>

<template>
  <section v-if="song.project?.analysisStatus === 'none'" class="banner">
    <p>{{ t('workspace.noAnalysis') }}</p>
    <button class="btn primary small" @click="emit('analyse')">{{ t('workspace.analyse') }}</button>
  </section>

  <section v-else-if="running" class="banner running" aria-live="polite">
    <LoaderCircle :size="15" class="spin" aria-hidden="true" />
    <ol class="stages">
      <li v-for="(stage, name) in stages" :key="name" :class="stage.status">
        {{ t(`stages.${name}`) }}
        <span v-if="stage.status === 'running'" class="num">{{ Math.round(stage.progress * 100) }} % · {{ Math.round(stage.seconds) }} s</span>
      </li>
    </ol>
    <span class="meta">{{ t('workspace.partialHint') }}</span>
    <button class="btn quiet small" @click="library.cancel(job!.id)">{{ t('library.cancelAnalysis') }}</button>
  </section>

  <section v-else-if="failed" class="banner error" role="alert">
    <CircleAlert :size="15" aria-hidden="true" />
    <p>{{ t('workspace.failedHint', { message: job?.message ?? song.project?.latestJob?.message ?? t(`status.${song.project?.analysisStatus}`) }) }}</p>
    <button class="btn small" @click="emit('retry', [])">{{ t('common.retry') }}</button>
  </section>

  <details v-else-if="problems.length" class="banner warning">
    <summary><TriangleAlert :size="15" aria-hidden="true" />{{ t('status.partial') }} · {{ problems.map(([name]) => t(`stages.${name}`)).join(', ') }}</summary>
    <ul>
      <li v-for="[name, stage] in problems" :key="name">
        <strong>{{ t(`stages.${name}`) }}:</strong> {{ stage.message }}
        <button v-if="RETRYABLE.includes(name)" class="btn quiet small" @click="emit('retry', [name])">{{ t('workspace.retryStage') }}</button>
      </li>
    </ul>
  </details>
</template>

<style scoped lang="scss">
.banner {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 12px;
  border-bottom: 1px solid var(--border);
  background: var(--surface);
  font-size: 12px;

  &.error {
    background: color-mix(in srgb, var(--danger) 8%, var(--surface));
    color: var(--danger);
  }

  &.warning {
    display: block;
    background: var(--warning-soft);
    color: var(--warning);

    summary {
      display: flex;
      align-items: center;
      gap: 8px;
      cursor: pointer;
    }

    ul {
      margin: 6px 0 2px;
      padding-left: 22px;
      color: var(--text);
    }
  }
}

.stages {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin: 0;
  padding: 0;
  list-style: none;

  li {
    color: var(--text-2);

    &.running {
      color: var(--text);
      font-weight: 600;
    }

    &.succeeded::before {
      color: var(--accent);
      content: '✓ ';
    }

    &.degraded::before,
    &.skipped::before {
      color: var(--warning);
      content: '! ';
    }
  }
}

.spin {
  animation: spin 1.1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
