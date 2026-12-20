<script setup lang="ts">
import { Notify } from 'quasar'
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Profile } from '@/api/types'
import ProfilePicker from '@/components/library/ProfilePicker.vue'
import { useLibraryStore } from '@/stores/library'
import { useSongStore } from '@/stores/song'

const open = defineModel<boolean>({ required: true })
const song = useSongStore()
const library = useLibraryStore()
const { t } = useI18n()
const profile = ref<Profile>('standard')

watch(open, (value) => {
  if (value) profile.value = (song.project?.profile as Profile | null) ?? library.preferences.defaultProfile
})

async function start(): Promise<void> {
  try {
    await library.analyse(song.id, profile.value)
    open.value = false
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}
</script>

<template>
  <q-dialog v-model="open">
    <div class="dialog" role="dialog" aria-labelledby="analyse-title">
      <h2 id="analyse-title">{{ t('workspace.settings') }}</h2>
      <ProfilePicker v-model="profile" />
      <p class="meta hint">{{ t('library.reanalyseHint') }}</p>
      <div class="actions">
        <button class="btn quiet" @click="open = false">{{ t('common.cancel') }}</button>
        <button class="btn primary" @click="start">{{ t('workspace.analyse') }}</button>
      </div>
    </div>
  </q-dialog>
</template>

<style scoped>
.hint {
  margin-top: 12px;
}
</style>
