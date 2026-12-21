<script setup lang="ts">
/** Contextual inspector: element, scene, experiment, learning, notebook, study and (when enabled) the mentor. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import ExperimentPanel from '@/components/studio/ExperimentPanel.vue'
import LearningPanel from '@/components/studio/LearningPanel.vue'
import NotebookPanel from '@/components/studio/NotebookPanel.vue'
import ScenePanel from '@/components/studio/ScenePanel.vue'
import { useLibraryStore } from '@/stores/library'
import { useStudioStore, type InspectorTab } from '@/stores/studio'
import InspectorPanel from './InspectorPanel.vue'
import MentorPanel from './MentorPanel.vue'
import StudyPanel from './StudyPanel.vue'

const studio = useStudioStore()
const library = useLibraryStore()
const { t } = useI18n()

const tabs = computed<InspectorTab[]>(() => [
  'element', 'explanations', 'experiment', 'learning', 'notebook', 'study', ...(library.preferences.mentorEnabled === false ? [] : ['mentor' as const]),
])
/** Scenes may ask for "relationships" or "evidence": they live in the element and notebook tabs. */
const active = computed<InspectorTab>(() => {
  const tab = studio.inspectorTab === 'relationships' ? 'element' : studio.inspectorTab === 'evidence' ? 'notebook' : studio.inspectorTab
  return tabs.value.includes(tab) ? tab : 'element'
})
</script>

<template>
  <aside class="side" :aria-label="t('inspector.title')">
    <div class="tabs" role="tablist">
      <button v-for="tab in tabs" :key="tab" role="tab" class="tab" :aria-selected="active === tab" @click="studio.inspectorTab = tab">{{ t(`studio.inspector.${tab}`) }}</button>
    </div>
    <div class="body scroll" role="tabpanel">
      <InspectorPanel v-if="active === 'element'" />
      <ScenePanel v-else-if="active === 'explanations'" />
      <ExperimentPanel v-else-if="active === 'experiment'" />
      <LearningPanel v-else-if="active === 'learning'" />
      <NotebookPanel v-else-if="active === 'notebook'" />
      <StudyPanel v-else-if="active === 'study'" />
      <MentorPanel v-if="tabs.includes('mentor')" v-show="active === 'mentor'" />
    </div>
  </aside>
</template>

<style scoped lang="scss">
.side { display: flex; flex-direction: column; height: 100%; min-height: 0; border-left: 1px solid var(--border); background: var(--panel-1); }
.tabs { display: flex; flex: none; flex-wrap: wrap; gap: 2px; padding: var(--space-2) var(--space-2) 0; border-bottom: 1px solid var(--border); }
.tab {
  padding: 4px 8px 6px; border: 0; border-bottom: 2px solid transparent; background: none; color: var(--text-2); font-size: var(--text-small); cursor: pointer;
  &[aria-selected='true'] { border-bottom-color: var(--accent); color: var(--text); }
  &:hover { color: var(--text); }
}
.body { flex: 1; min-height: 0; > :deep(.mentor) { height: 100%; } }
</style>
