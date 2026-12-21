<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Section } from '@/api/types'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange } from '@/utils/time'

const props = defineProps<{ sections: Section[] }>()
const emit = defineEmits<{ pick: [section: Section, event: MouseEvent] }>()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const families = computed(() => [...new Set(props.sections.map((s) => s.label.replace(/'+$/, '')))])
const visible = computed(() =>
  props.sections
    .filter((section) => section.end > workspace.viewStart && section.start < workspace.viewEnd)
    .map((section) => {
      const left = workspace.timeToX(section.start)
      return {
        section, left, width: workspace.timeToX(section.end) - left,
        shade: families.value.indexOf(section.label.replace(/'+$/, '')) % 4,
        selected: workspace.selection?.start === section.start && workspace.selection?.end === section.end,
      }
    }),
)
</script>

<template>
  <div class="band" role="list" :aria-label="t('workspace.sections')">
    <button
      v-for="item in visible" :key="item.section.id" role="listitem" class="section" :class="[`shade-${item.shade}`, { selected: item.selected }]"
      data-help="control.sections" :data-ctx-start="item.section.start" :data-ctx-end="item.section.end" :data-ctx-label="item.section.label"
      :style="{ transform: `translateX(${item.left}px)`, width: `${Math.max(item.width - 2, 2)}px` }"
      :title="`${item.section.label} · ${formatRange(item.section)}${item.section.interpretation ? ` · ${item.section.interpretation}` : ''}`"
      :aria-label="`${t('inspector.section')} ${item.section.label}, ${formatRange(item.section)}`"
      @click="emit('pick', item.section, $event)"
    >
      <strong>{{ item.section.label }}</strong>
      <span v-if="item.width > 120 && item.section.interpretation" class="interpretation">{{ item.section.interpretation }}</span>
      <span v-if="item.section.corrected" class="edited" :title="t('track.sources.user')">•</span>
    </button>
  </div>
</template>

<style scoped lang="scss">
.band {
  position: relative;
  height: 28px;
  overflow: hidden;
  border-bottom: 1px solid var(--border);
}

.section {
  position: absolute;
  top: 3px;
  left: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 22px;
  padding: 0 8px;
  overflow: hidden;
  border: 1px solid transparent;
  border-radius: 4px;
  color: var(--text);
  white-space: nowrap;
  cursor: pointer;

  strong {
    font: italic 600 13px var(--font-music);
  }

  &.selected {
    border-color: var(--focus);
  }
}

.interpretation {
  color: var(--text-2);
  font-size: 11px;
}

.edited {
  color: var(--accent);
}

.shade-0 { background: color-mix(in srgb, var(--accent) 22%, var(--surface)); }
.shade-1 { background: color-mix(in srgb, var(--role-pulso) 24%, var(--surface)); }
.shade-2 { background: color-mix(in srgb, var(--role-base) 22%, var(--surface)); }
.shade-3 { background: color-mix(in srgb, var(--role-ritmo) 24%, var(--surface)); }
</style>
