<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useWorkspaceStore, type SideTab } from '@/stores/workspace'
import InspectorPanel from './InspectorPanel.vue'
import MentorPanel from './MentorPanel.vue'
import StudyPanel from './StudyPanel.vue'

const workspace = useWorkspaceStore()
const { t } = useI18n()
const TABS: SideTab[] = ['inspector', 'study', 'mentor']
</script>

<template>
  <aside class="side" :aria-label="t('workspace.mentorOpen')">
    <div class="tabs segmented" role="tablist">
      <button v-for="tab in TABS" :key="tab" role="tab" :aria-selected="workspace.sideTab === tab" @click="workspace.sideTab = tab">{{ t(`inspector.tabs.${tab}`) }}</button>
    </div>
    <div class="body" role="tabpanel">
      <InspectorPanel v-if="workspace.sideTab === 'inspector'" />
      <StudyPanel v-else-if="workspace.sideTab === 'study'" />
      <MentorPanel v-show="workspace.sideTab === 'mentor'" />
    </div>
  </aside>
</template>

<style scoped lang="scss">
.side {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--surface);
}

.tabs {
  display: flex;
  flex: none;
  margin: 10px 12px 0;

  button {
    flex: 1;
  }
}

.body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;

  > :deep(.mentor) {
    height: 100%;
  }
}
</style>
