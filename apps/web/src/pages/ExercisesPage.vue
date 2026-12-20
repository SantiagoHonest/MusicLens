<script setup lang="ts">
import { Notify } from 'quasar'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Exercise } from '@/api/types'
import ExerciseCard from '@/components/exercises/ExerciseCard.vue'
import { confirmAction } from '@/composables/useConfirm'
import { useLibraryStore } from '@/stores/library'

const library = useLibraryStore()
const { t } = useI18n()
const exercises = ref<Exercise[]>([])
const loaded = ref(false)
const error = ref<string | null>(null)

const titles = computed(() => new Map(library.projects.map((project) => [project.id, project.title])))

async function load(): Promise<void> {
  try {
    exercises.value = await api.get<Exercise[]>('/exercises')
    error.value = null
  } catch (failure) {
    error.value = (failure as Error).message
  } finally {
    loaded.value = true
  }
}

async function toggle(exercise: Exercise): Promise<void> {
  const updated = await api.patch<Exercise>(`/exercises/${exercise.id}`, { done: !exercise.done })
  exercises.value = exercises.value.map((item) => (item.id === updated.id ? updated : item))
}

async function remove(exercise: Exercise): Promise<void> {
  if (!(await confirmAction(t('common.delete'), exercise.title, t('common.delete')))) return
  try {
    await api.remove(`/exercises/${exercise.id}`)
    exercises.value = exercises.value.filter((item) => item.id !== exercise.id)
  } catch (failure) {
    Notify.create({ type: 'negative', message: (failure as Error).message })
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <header>
      <h1 class="music">{{ t('exercises.title') }}</h1>
      <p class="meta">{{ t('exercises.subtitle') }}</p>
    </header>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
    <p v-else-if="loaded && !exercises.length" class="muted empty">{{ t('exercises.empty') }}</p>
    <div class="list">
      <ExerciseCard
        v-for="exercise in exercises" :key="exercise.id" :exercise="exercise" :song-title="exercise.projectId ? titles.get(exercise.projectId) ?? null : null"
        @toggle="toggle(exercise)" @remove="remove(exercise)"
      />
    </div>
    <p v-if="exercises.length" class="meta contract">{{ t('exercises.contract') }}</p>
  </div>
</template>

<style scoped lang="scss">
.page {
  max-width: 920px;
  padding: 32px 40px 48px;

  header {
    margin-bottom: 24px;
  }

  h1 {
    font-size: 28px;
    font-weight: 600;
  }
}

.list {
  display: grid;
  gap: 14px;
}

.empty {
  padding: 32px 0;
}

.contract {
  margin-top: 20px;
}

@media (max-width: 900px) {
  .page {
    padding: 20px 16px;
  }
}
</style>
