<script setup lang="ts">
/** Exploded View: the song taken apart, mix → families → tracks → voices/patterns, with what can be heard alone. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import LabFrame from './LabFrame.vue'
import type { PaneState } from '@/studio/types'
import { useAnalysis } from '@/studio/useAnalysis'
import { useLab } from '@/studio/useLab'
import { familyColor, type Family } from '@/utils/music'

interface AnatomyNode {
  id: string
  kind: 'mix' | 'family' | 'track' | 'voice' | 'pattern'
  label: string
  family?: Family
  trackKey?: string
  separability?: 'audio' | 'midi' | 'none'
  energyShare?: number
  warnings?: string[]
  children?: AnatomyNode[]
}
interface AnatomyData { root: AnatomyNode; counts: Record<string, number>; legend: Record<string, string> }

const props = defineProps<{ pane: PaneState; index: number }>()
const lab = useLab()
const { t } = useI18n()

const collapsed = ref(new Set<string>())
const anatomy = useAnalysis<AnatomyData>('anatomy', lab.regionParams)

const depth = computed(() => Number(props.pane.params?.depth ?? 3))
/** Columns of the exploded view: each level of the hierarchy, cut at the requested depth and at collapsed nodes. */
const columns = computed(() => {
  const root = anatomy.data.value?.root
  if (!root) return []
  const levels: AnatomyNode[][] = [[root]]
  for (let level = 0; level < depth.value; level++) {
    const next = levels[level]!.flatMap((node) => (collapsed.value.has(node.id) ? [] : node.children ?? []))
    if (!next.length) break
    levels.push(next)
  }
  return levels
})
/** Tree mode flattens the hierarchy with an indent level. */
const rows = computed(() => {
  const out: { node: AnatomyNode; level: number }[] = []
  const walk = (node: AnatomyNode, level: number) => {
    out.push({ node, level })
    if (level < depth.value && !collapsed.value.has(node.id)) (node.children ?? []).forEach((child) => walk(child, level + 1))
  }
  if (anatomy.data.value) walk(anatomy.data.value.root, 0)
  return out
})

function toggle(node: AnatomyNode): void {
  const next = new Set(collapsed.value)
  if (next.has(node.id)) next.delete(node.id)
  else next.add(node.id)
  collapsed.value = next
}

function nodeColor(node: AnatomyNode): string {
  return node.trackKey ? lab.color(node.trackKey, node.family) : familyColor(node.family ?? null)
}

function pick(node: AnatomyNode): void {
  if (node.trackKey) lab.selectTracks([node.trackKey])
}

function listen(node: AnatomyNode): void {
  void lab.listen(lab.region.value, node.trackKey ? [node.trackKey] : [])
}

function audible(node: AnatomyNode): boolean {
  return node.kind === 'mix' || (node.kind === 'track' && node.separability === 'audio')
}
</script>

<template>
  <LabFrame
    :pane="pane" :index="index" :loading="anatomy.loading.value" :error="anatomy.error.value"
    :findings="anatomy.findings.value" :limitations="anatomy.limitations.value" @retry="anatomy.reload"
  >
    <template v-if="anatomy.data.value">
      <p class="meta legend">
        <span v-for="(text, key) in anatomy.data.value.legend" :key="key" class="chip"><span class="sep" :class="key" />{{ text }}</span>
      </p>
      <div v-if="pane.mode !== 'tree'" class="columns">
        <div v-for="(column, level) in columns" :key="level" class="column">
          <article
            v-for="node in column" :key="node.id" class="node" :class="[node.kind, { faded: node.trackKey && lab.faded(node.trackKey), emph: node.trackKey && lab.emphasised(node.trackKey) }]"
            :style="{ '--node': nodeColor(node) }" tabindex="0" @click="pick(node)" @keydown.enter="pick(node)"
          >
            <header>
              <span class="family-dot" :style="{ background: nodeColor(node) }" />
              <strong>{{ node.label }}</strong>
              <span v-if="node.separability" class="sep" :class="node.separability" :title="anatomy.data.value.legend[node.separability]" />
            </header>
            <div class="meta">
              {{ t(`studio.anatomy.kinds.${node.kind}`) }}
              <span v-if="node.energyShare !== undefined" class="num"> · {{ Math.round(node.energyShare * 100) }} %</span>
            </div>
            <p v-for="warning in node.warnings ?? []" :key="warning" class="meta warn">{{ warning }}</p>
            <div class="actions">
              <button v-if="node.children?.length" class="btn quiet small" @click.stop="toggle(node)">
                {{ collapsed.has(node.id) ? t('studio.anatomy.expand') : t('studio.anatomy.collapse') }}
              </button>
              <button v-if="audible(node)" class="btn quiet small" @click.stop="listen(node)">{{ t('studio.lab.listen') }}</button>
            </div>
          </article>
        </div>
      </div>
      <ul v-else class="tree">
        <li v-for="row in rows" :key="row.node.id" :style="{ paddingLeft: `${row.level * 18}px` }">
          <button v-if="row.node.children?.length" class="btn quiet small icon" :aria-expanded="!collapsed.has(row.node.id)" @click="toggle(row.node)">
            {{ collapsed.has(row.node.id) ? '▸' : '▾' }}
          </button>
          <span v-else class="spacer" />
          <span class="family-dot" :style="{ background: nodeColor(row.node) }" />
          <button class="link" @click="pick(row.node)">{{ row.node.label }}</button>
          <span class="meta">{{ t(`studio.anatomy.kinds.${row.node.kind}`) }}</span>
          <span v-if="row.node.separability" class="sep" :class="row.node.separability" />
        </li>
      </ul>
    </template>
  </LabFrame>
</template>

<style scoped lang="scss">
.legend { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: var(--space-3); }
.columns { display: flex; gap: var(--space-4); align-items: flex-start; overflow-x: auto; }
.column { display: grid; gap: var(--space-2); min-width: 170px; }
.node {
  padding: var(--space-2);
  border: 1px solid var(--border);
  border-left: 3px solid var(--node);
  border-radius: var(--radius-m);
  background: var(--panel-2);
  cursor: pointer;
  transition: opacity var(--motion), border-color var(--motion);
  header { display: flex; align-items: center; gap: 6px; }
  &.faded { opacity: 0.3; }
  &.emph { border-color: var(--accent); }
  &:focus-visible { outline: 2px solid var(--focus); }
}
.warn { color: var(--warning); }
.actions { display: flex; gap: 4px; margin-top: 4px; }
.sep {
  display: inline-block; width: 8px; height: 8px; border-radius: 50%;
  &.audio { background: var(--success); }
  &.midi { border: 1.5px solid var(--kind-inference); }
  &.none { border: 1.5px dashed var(--text-3); }
}
.tree { margin: 0; padding: 0; list-style: none; li { display: flex; align-items: center; gap: 6px; min-height: 26px; } }
.spacer { width: 24px; }
.link { padding: 0; border: 0; background: none; color: var(--text); cursor: pointer; &:hover { color: var(--accent); } }
</style>
