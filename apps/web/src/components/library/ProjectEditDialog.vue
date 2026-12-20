<script setup lang="ts">
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Project } from '@/api/types'
import { useLibraryStore } from '@/stores/library'

const props = defineProps<{ project: Project | null }>()
const emit = defineEmits<{ close: [] }>()
const library = useLibraryStore()
const { t } = useI18n()
const title = ref('')
const artist = ref('')
const tags = ref('')

const open = computed({ get: () => Boolean(props.project), set: (value) => !value && emit('close') })

watch(() => props.project, (project) => {
  title.value = project?.title ?? ''
  artist.value = project?.artist ?? ''
  tags.value = project?.tags.join(', ') ?? ''
})

async function save(): Promise<void> {
  if (!props.project || !title.value.trim()) return
  try {
    const tagList = tags.value.split(',').map((tag) => tag.trim()).filter(Boolean)
    await library.updateProject(props.project.id, { title: title.value.trim(), artist: artist.value.trim() || null, tags: tagList })
    emit('close')
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}
</script>

<template>
  <q-dialog v-model="open">
    <form class="dialog" @submit.prevent="save">
      <h2>{{ t('library.rename') }}</h2>
      <div class="fields">
        <label class="field"><span>{{ t('import.songTitle') }}</span><input v-model="title" class="input" required maxlength="300" /></label>
        <label class="field"><span>{{ t('import.artist') }}</span><input v-model="artist" class="input" maxlength="300" /></label>
        <label class="field"><span>{{ t('library.tags') }} · {{ t('library.tagsHint') }}</span><input v-model="tags" class="input" /></label>
      </div>
      <div class="actions">
        <button type="button" class="btn quiet" @click="emit('close')">{{ t('common.cancel') }}</button>
        <button type="submit" class="btn primary">{{ t('common.save') }}</button>
      </div>
    </form>
  </q-dialog>
</template>

<style scoped>
.fields {
  display: grid;
  gap: 12px;
}
</style>
