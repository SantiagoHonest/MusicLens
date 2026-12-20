<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useWorkspaceStore, type DetailTab } from '@/stores/workspace'
import ComparePanel from './ComparePanel.vue'
import HarmonyPanel from './HarmonyPanel.vue'
import NotesPanel from './NotesPanel.vue'
import PianoRoll from './PianoRoll.vue'
import RhythmPanel from './RhythmPanel.vue'
import TexturePanel from './TexturePanel.vue'

const workspace = useWorkspaceStore()
const { t } = useI18n()
const TABS: DetailTab[] = ['piano', 'harmony', 'rhythm', 'texture', 'compare', 'notes']
const PANELS = { piano: PianoRoll, harmony: HarmonyPanel, rhythm: RhythmPanel, texture: TexturePanel, compare: ComparePanel, notes: NotesPanel }
const panel = computed(() => PANELS[workspace.detailTab])
</script>

<template>
  <section class="detail" :aria-label="t('workspace.detail')">
    <div class="tabs" role="tablist">
      <button
        v-for="tab in TABS" :id="`tab-${tab}`" :key="tab" role="tab" :aria-selected="workspace.detailTab === tab"
        :aria-controls="`panel-${tab}`" @click="workspace.detailTab = tab"
      >
        {{ t(`detail.tabs.${tab}`) }}
      </button>
    </div>
    <div :id="`panel-${workspace.detailTab}`" class="body" role="tabpanel" :aria-labelledby="`tab-${workspace.detailTab}`">
      <KeepAlive><component :is="panel" /></KeepAlive>
    </div>
  </section>
</template>

<style scoped lang="scss">
.detail {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--surface);
}

.tabs {
  display: flex;
  flex: none;
  gap: 2px;
  padding: 0 10px;
  border-bottom: 1px solid var(--border);
  background: var(--panel);

  button {
    min-height: 32px;
    padding: 0 12px;
    border: 0;
    border-bottom: 2px solid transparent;
    background: none;
    color: var(--text-2);
    font-weight: 500;
    cursor: pointer;

    &[aria-selected='true'] {
      border-color: var(--accent);
      color: var(--text);
    }
  }
}

.body {
  flex: 1;
  min-height: 0;
}
</style>
