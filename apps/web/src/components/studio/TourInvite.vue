<script setup lang="ts">
/**
 * A discreet invitation, shown once a project has its first analysis and no guided session yet. «Ahora no» hides
 * it for this project; the tour stays one click away in the tool rail and in the «Aprender» tab.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLearningStore } from '@/stores/learning'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'

const DISMISSED_KEY = 'musiclens.tourInvite.dismissed'

const song = useSongStore()
const learning = useLearningStore()
const studio = useStudioStore()
const { t } = useI18n()

const dismissed = ref<string[]>(JSON.parse(localStorage.getItem(DISMISSED_KEY) ?? '[]') as string[])
const sessionsLoadedFor = ref<string | null>(null)

const visible = computed(() =>
  Boolean(song.id && song.loadedRun) &&
  sessionsLoadedFor.value === song.id &&
  !learning.sessions.length &&
  !learning.session &&
  !dismissed.value.includes(song.id),
)

async function start(pathId: string): Promise<void> {
  studio.inspectorTab = 'learning'
  await learning.startPath(song.id, pathId)
}

function later(): void {
  dismissed.value = [...dismissed.value, song.id].slice(-200)
  localStorage.setItem(DISMISSED_KEY, JSON.stringify(dismissed.value))
}

async function loadSessions(): Promise<void> {
  if (!song.id || !song.loadedRun) return
  await learning.loadSessions(song.id)
  sessionsLoadedFor.value = song.id
}

watch(() => [song.id, song.loadedRun], loadSessions, { immediate: true })
</script>

<template>
  <aside v-if="visible" class="invite" role="complementary" :aria-label="t('learning.invite.restore')">
    <div class="text">
      <strong>{{ t('learning.invite.title') }}</strong>
      <span class="meta">{{ t('learning.invite.body') }}</span>
    </div>
    <div class="actions">
      <button class="btn primary small" data-testid="tour-start" @click="start('recorrido')">{{ t('learning.invite.tour') }}</button>
      <button class="btn small" @click="start('estudio-breve')">{{ t('learning.invite.short') }}</button>
      <button class="btn quiet small" @click="later">{{ t('learning.invite.later') }}</button>
    </div>
  </aside>
</template>

<style scoped lang="scss">
.invite {
  display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2) var(--space-3); margin: var(--space-2) var(--space-2) 0;
  padding: var(--space-2) var(--space-3); border: 1px solid var(--accent); border-radius: var(--radius-m); background: var(--accent-soft);
}
.text { display: grid; gap: 2px; flex: 1 1 260px; }
.actions { display: flex; flex-wrap: wrap; gap: 4px; }
</style>
