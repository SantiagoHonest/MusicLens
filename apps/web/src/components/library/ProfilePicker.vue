<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Profile } from '@/api/types'
import { useLibraryStore } from '@/stores/library'

const model = defineModel<Profile>({ required: true })
const library = useLibraryStore()
const { t } = useI18n()

const NEEDS: Record<Profile, string[]> = {
  light: ['beat-this', 'basic-pitch'],
  standard: ['beat-this', 'demucs', 'basic-pitch', 'yourmt3'],
  deep: ['beat-this', 'demucs', 'demucs-6s', 'basic-pitch', 'yourmt3'],
}

const missing = computed(() =>
  (library.capabilities?.models ?? []).filter((m) => NEEDS[model.value].includes(m.id) && !m.available).map((m) => m.name),
)
</script>

<template>
  <fieldset class="profiles">
    <legend class="field"><span>{{ t('import.profile') }}</span></legend>
    <label v-for="profile in (['light', 'standard', 'deep'] as const)" :key="profile" class="option" :class="{ checked: model === profile }">
      <input v-model="model" type="radio" name="profile" :value="profile" />
      <span>
        <strong>{{ t(`profiles.${profile}`) }}</strong>
        <span class="meta">{{ t(`profiles.${profile}Hint`) }}</span>
      </span>
    </label>
    <div v-if="missing.length" class="notice warning">
      <span>{{ t('import.missingModels', { models: missing.join(', ') }) }}
        <RouterLink to="/settings">{{ t('import.downloadModels') }}</RouterLink></span>
    </div>
  </fieldset>
</template>

<style scoped lang="scss">
.profiles {
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
  border: 0;
}

.option {
  display: flex;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  cursor: pointer;

  &.checked {
    border-color: var(--accent);
    background: var(--accent-soft);
  }

  input {
    margin-top: 3px;
    accent-color: var(--accent);
  }

  > span {
    display: grid;
  }
}
</style>
