<script setup lang="ts">
import { Headphones, Layers, Split } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { RegionFacts } from '@/api/types'
import FormStrip from '@/components/common/FormStrip.vue'
import { useRangeLoader } from '@/composables/useFocusRange'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { prettyChord } from '@/utils/music'
import { formatRange, formatTime } from '@/utils/time'

const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()

const selection = computed(() => workspace.selection ?? { start: 0, end: 0 })
const { data: facts, loading } = useRangeLoader(selection, (range) =>
  range.end > range.start
    ? api.get<RegionFacts>(`/projects/${song.id}/region`, { start: range.start.toFixed(2), end: range.end.toFixed(2) })
    : Promise.resolve(null),
  200)

const section = computed(() => {
  const range = workspace.selection
  if (!range) return null
  return song.sections.find((item) => Math.abs(item.start - range.start) < 0.05 && Math.abs(item.end - range.end) < 0.05) ?? null
})
const layers = computed(() =>
  Object.entries(facts.value?.layers ?? {}).map(([key, layer]) => ({ key, ...layer })).sort((a, b) => b.activeShare - a.activeShare),
)
const measures = computed(() => Object.entries(facts.value?.measures ?? {}))
const events = computed(() => {
  const range = workspace.selection
  return range ? song.events.filter((event) => event.type !== 'section' && event.time >= range.start && event.time <= range.end) : []
})
const motifs = computed(() => {
  const ids = facts.value?.motifs ?? []
  return song.motifs.filter((motif) => ids.includes(motif.id)).map((motif) => ({
    id: motif.id, label: `${t('compare.kinds.motif')} ${motif.id.split('#').at(-1)} · ${song.tracks.find((track) => track.key === motif.trackKey)?.label ?? motif.trackKey}`,
    count: motif.occurrences.length,
  }))
})
const models = computed(() => song.manifest?.models ?? [])
const UNITS: Record<string, string> = { loudnessDb: 'dB', centroidHz: 'Hz', onsetsPerSecond: '/s', lowBandDb: 'dB', highBandDb: 'dB' }

async function listen(): Promise<void> {
  if (!workspace.selection) return
  await player.setLoop(workspace.selection)
  await player.play(workspace.selection.start)
}

function isolate(): void {
  const keys = workspace.selectedTrackKeys.length ? workspace.selectedTrackKeys : layers.value.filter((layer) => layer.activeShare > 0.3).map((layer) => layer.key)
  player.soloKeys(keys)
}

function compareWith(slot: 'A' | 'B'): void {
  if (slot === 'A') workspace.compareA = workspace.selection
  else workspace.compareB = workspace.selection
  workspace.detailTab = 'compare'
}
</script>

<template>
  <div class="inspector">
    <template v-if="workspace.selection">
      <header>
        <span class="label">{{ section ? `${t('inspector.section')} ${section.label}` : t('workspace.selection', { range: '' }) }}</span>
        <h3 class="num">{{ formatRange(workspace.selection) }}</h3>
        <p v-if="section?.interpretation" class="meta">{{ section.interpretation }}</p>
      </header>
      <div class="actions">
        <button class="btn small" @click="listen"><Headphones :size="14" />{{ t('inspector.listen') }}</button>
        <button class="btn small" @click="isolate"><Layers :size="14" />{{ t('inspector.isolate') }}</button>
        <button class="btn small" @click="compareWith(workspace.compareA ? 'B' : 'A')"><Split :size="14" />{{ t('inspector.compareWith') }} ({{ workspace.compareA ? 'B' : 'A' }})</button>
      </div>
      <p v-if="loading && !facts" class="meta">{{ t('common.loading') }}</p>
      <template v-if="facts">
        <section>
          <h4 class="label">{{ t('inspector.progression') }} <span class="tag">{{ t('common.inferred') }}</span></h4>
          <p class="music progression">{{ facts.progression.map(prettyChord).join(' – ') || '—' }}</p>
        </section>
        <section>
          <h4 class="label">{{ t('inspector.layers') }} <span class="tag">{{ t('common.measured') }}</span></h4>
          <p v-if="!layers.length" class="meta">{{ t('workspace.stemsMissing') }}</p>
          <ul class="bars">
            <li v-for="layer in layers" :key="layer.key">
              <span class="name">{{ layer.label }}</span>
              <span class="bar"><i :style="{ transform: `scaleX(${layer.activeShare})` }" /></span>
              <span class="num meta">{{ Math.round(layer.activeShare * 100) }} %</span>
            </li>
          </ul>
        </section>
        <section v-if="measures.length">
          <h4 class="label">{{ t('inspector.measures') }} <span class="tag">{{ t('common.measured') }}</span></h4>
          <dl class="measures">
            <div v-for="[name, value] in measures" :key="name">
              <dt>{{ t(`inspector.measures_.${name}`, name) }}</dt>
              <dd class="num">{{ value }} {{ UNITS[name] ?? '' }}</dd>
            </div>
          </dl>
        </section>
        <section v-if="events.length">
          <h4 class="label">{{ t('inspector.events') }}</h4>
          <ul class="events">
            <li v-for="event in events" :key="event.id"><button class="num" @click="player.seek(event.time)">{{ formatTime(event.time, 1) }}</button> {{ event.description }}</li>
          </ul>
        </section>
        <section v-if="motifs.length">
          <h4 class="label">{{ t('inspector.motifs') }}</h4>
          <ul class="events"><li v-for="motif in motifs" :key="motif.id">{{ motif.label }} · <span class="num">{{ motif.count }}×</span></li></ul>
        </section>
      </template>
    </template>

    <template v-else>
      <header>
        <span class="label">{{ t('inspector.song') }}</span>
        <h3 class="music">{{ song.project?.title }}</h3>
      </header>
      <FormStrip v-if="song.project" :form="song.project.form" :duration="song.duration" :height="24" />
      <p class="meta">{{ t('inspector.noSelection') }}</p>
      <section v-if="song.sections.length">
        <h4 class="label">{{ t('workspace.sections') }}</h4>
        <ul class="events">
          <li v-for="item in song.sections" :key="item.id">
            <button class="num" @click="workspace.select(item); workspace.reveal(item, song.duration)">{{ formatRange(item) }}</button>
            <strong class="music">{{ item.label }}</strong>
            <span v-if="item.interpretation" class="meta"> · {{ item.interpretation }}</span>
          </li>
        </ul>
      </section>
    </template>

    <details v-if="models.length" class="sources">
      <summary class="label">{{ t('inspector.sources') }}</summary>
      <ul>
        <li v-for="model in models" :key="`${model.stage}-${model.model}`">
          <strong>{{ model.name }} {{ model.version }}</strong>
          <span class="meta">{{ t(`stages.${model.stage}`) }}{{ model.device ? ` · ${model.device}` : '' }}{{ model.seconds ? ` · ${model.seconds.toFixed(1)} s` : '' }}{{ model.cached ? ' · caché' : '' }}</span>
          <span v-for="warning in model.warnings" :key="warning" class="meta warn">{{ warning }}</span>
        </li>
      </ul>
    </details>
  </div>
</template>

<style scoped lang="scss">
.inspector {
  display: grid;
  align-content: start;
  gap: 14px;
  padding: 14px 16px 24px;

  h3 {
    font-size: 20px;
    font-weight: 600;
  }

  section {
    display: grid;
    gap: 6px;
  }
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tag {
  margin-left: 4px;
  padding: 0 5px;
  border: 1px solid var(--border);
  border-radius: 3px;
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0;
  text-transform: none;
}

.progression {
  font-size: 16px;
  line-height: 1.5;
}

.bars {
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;

  li {
    display: grid;
    grid-template-columns: 1fr 90px 40px;
    gap: 8px;
    align-items: center;
    font-size: 12px;
  }

  .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .bar {
    height: 6px;
    overflow: hidden;
    border-radius: 3px;
    background: var(--panel);

    i {
      display: block;
      height: 100%;
      background: var(--accent);
      transform-origin: left;
    }
  }
}

.measures {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px 12px;
  margin: 0;

  dt {
    color: var(--text-2);
    font-size: 11px;
  }

  dd {
    margin: 0;
  }
}

.events {
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 0;
  font-size: 12px;
  list-style: none;

  li {
    display: flex;
    flex-wrap: wrap;
    gap: 0 8px;
  }

  button {
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent);
    cursor: pointer;
  }
}

.sources {
  border-top: 1px solid var(--border);
  padding-top: 10px;

  summary {
    cursor: pointer;
  }

  ul {
    display: grid;
    gap: 6px;
    margin: 8px 0 0;
    padding: 0;
    font-size: 12px;
    list-style: none;
  }

  li {
    display: grid;
  }

  .warn {
    color: var(--warning);
  }
}
</style>
