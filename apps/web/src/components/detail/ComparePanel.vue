<script setup lang="ts">
import { ArrowLeftRight, Play } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { CompareItem, Comparison, Range } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange, snapToBeat } from '@/utils/time'

const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const result = ref<Comparison | null>(null)
const loading = ref(false)
const alternating = ref(false)
const alignment = ref<'beats' | 'seconds'>('beats')
let alternateTimer: ReturnType<typeof setInterval> | undefined

const ready = computed(() => Boolean(workspace.compareA && workspace.compareB))
const categories = computed(() => {
  const data = result.value
  if (!data) return []
  return (['common', 'added', 'removed', 'modified'] as const).map((key) => ({ key, items: data[key] as CompareItem[] }))
})

function labelFor(range: Range | null): string {
  if (!range) return '—'
  const section = song.sections.find((item) => Math.abs(item.start - range.start) < 0.05 && Math.abs(item.end - range.end) < 0.05)
  return section ? `${section.label} · ${formatRange(range)}` : formatRange(range)
}

function useSection(slot: 'A' | 'B', id: string): void {
  const section = song.sections.find((item) => item.id === id)
  if (!section) return
  const range = { start: section.start, end: section.end }
  if (slot === 'A') workspace.compareA = range
  else workspace.compareB = range
}

function sectionIdFor(range: Range | null): string {
  return song.sections.find((item) => range && Math.abs(item.start - range.start) < 0.05 && Math.abs(item.end - range.end) < 0.05)?.id ?? ''
}

/** With "beats", both regions start and end on the nearest beat so bars are compared with bars. */
function aligned(range: Range): Range {
  if (alignment.value === 'seconds' || !song.beats.length) return range
  const start = snapToBeat(song.beats, range.start, 1)
  const end = snapToBeat(song.beats, range.end, 1)
  return end > start ? { start, end } : range
}

async function compare(): Promise<void> {
  if (!workspace.compareA || !workspace.compareB) return
  loading.value = true
  try {
    const a = aligned(workspace.compareA)
    const b = aligned(workspace.compareB)
    result.value = await api.post<Comparison>('/compare', { projectId: song.id, a, b })
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  } finally {
    loading.value = false
  }
}

async function listen(range: Range | null): Promise<void> {
  if (!range) return
  const target = aligned(range)
  await player.setLoop(target)
  await player.play(target.start)
}

/** Alternate A and B each time the loop would restart, for direct listening comparison. */
async function toggleAlternate(): Promise<void> {
  if (alternating.value) {
    stopAlternate()
    return
  }
  if (!workspace.compareA || !workspace.compareB) return
  alternating.value = true
  let current: 'A' | 'B' = 'A'
  await listen(workspace.compareA)
  const length = Math.max(1, Math.min(workspace.compareA.end - workspace.compareA.start, workspace.compareB.end - workspace.compareB.start))
  alternateTimer = setInterval(() => {
    current = current === 'A' ? 'B' : 'A'
    void listen(current === 'A' ? workspace.compareA : workspace.compareB)
  }, (length / player.rate) * 1000)
}

function stopAlternate(): void {
  clearInterval(alternateTimer)
  alternating.value = false
  player.pause()
}

// Leaving the panel stops the alternation; the region already playing finishes on its own.
onBeforeUnmount(() => clearInterval(alternateTimer))

watch(() => [workspace.compareA, workspace.compareB, alignment.value], () => {
  // The alternation was timed for the previous pair of regions.
  if (alternating.value) stopAlternate()
  result.value = null
  if (ready.value) void compare()
}, { immediate: true })
watch(() => player.playing, (playing) => !playing && alternating.value && stopAlternate())
</script>

<template>
  <div class="compare">
    <section class="pickers">
      <div v-for="slot in (['A', 'B'] as const)" :key="slot" class="slot">
        <span class="badge">{{ slot }}</span>
        <div class="choice">
          <strong class="num">{{ labelFor(slot === 'A' ? workspace.compareA : workspace.compareB) }}</strong>
          <div class="row">
            <select class="input" :value="sectionIdFor(slot === 'A' ? workspace.compareA : workspace.compareB)" :aria-label="slot === 'A' ? t('compare.sectionA') : t('compare.sectionB')" @change="useSection(slot, ($event.target as HTMLSelectElement).value)">
              <option value="">{{ slot === 'A' ? t('compare.sectionA') : t('compare.sectionB') }}</option>
              <option v-for="section in song.sections" :key="section.id" :value="section.id">{{ section.label }} · {{ formatRange(section) }}</option>
            </select>
            <button class="btn small" :disabled="!workspace.selection" @click="slot === 'A' ? (workspace.compareA = workspace.selection) : (workspace.compareB = workspace.selection)">
              {{ slot === 'A' ? t('compare.pickA') : t('compare.pickB') }}
            </button>
            <button class="btn small icon" :disabled="!(slot === 'A' ? workspace.compareA : workspace.compareB)" :aria-label="slot === 'A' ? t('compare.listenA') : t('compare.listenB')" :title="slot === 'A' ? t('compare.listenA') : t('compare.listenB')" @click="listen(slot === 'A' ? workspace.compareA : workspace.compareB)">
              <Play :size="13" />
            </button>
          </div>
        </div>
      </div>
      <div class="segmented" role="radiogroup" :aria-label="t('compare.align')" :title="t('compare.align')">
        <button role="radio" :aria-checked="alignment === 'beats'" :aria-pressed="alignment === 'beats'" :disabled="!song.beats.length" @click="alignment = 'beats'">{{ t('compare.alignBeats') }}</button>
        <button role="radio" :aria-checked="alignment === 'seconds'" :aria-pressed="alignment === 'seconds'" @click="alignment = 'seconds'">{{ t('compare.alignSeconds') }}</button>
      </div>
      <button class="btn small" :aria-pressed="alternating" :disabled="!ready" @click="toggleAlternate"><ArrowLeftRight :size="14" />{{ t('compare.alternate') }}</button>
    </section>

    <p v-if="!ready" class="meta">{{ t('compare.empty') }}</p>
    <p v-else-if="loading" class="meta">{{ t('common.loading') }}</p>
    <section v-else-if="result" class="result">
      <div v-for="category in categories" :key="category.key" class="category" :class="category.key">
        <h4 class="label">{{ t(`compare.${category.key}`) }}</h4>
        <ul v-if="category.items.length">
          <li v-for="item in category.items" :key="`${item.kind}-${item.ref}`">
            <span class="kind">{{ t(`compare.kinds.${item.kind}`) }}</span>
            <strong :class="{ music: item.kind === 'chord' }">{{ item.label }}</strong>
            <span v-if="item.detail" class="meta num">{{ item.detail }}</span>
          </li>
        </ul>
        <p v-else class="meta">{{ t('compare.nothing') }}</p>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.compare {
  display: grid;
  align-content: start;
  gap: 12px;
  height: 100%;
  padding: 12px 16px;
  overflow: auto;
}

.pickers {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 16px;
}

.slot {
  display: flex;
  gap: 10px;
}

.badge {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--text);
  color: var(--bg);
  font: italic 600 14px var(--font-music);
}

.choice {
  display: grid;
  gap: 4px;

  .row {
    display: flex;
    gap: 4px;
  }

  .input {
    width: 180px;
    min-height: 26px;
    padding: 2px 26px 2px 8px;
  }
}

.result {
  display: grid;
  grid-template-columns: repeat(4, minmax(160px, 1fr));
  gap: 16px;
}

.category {
  padding-top: 6px;
  border-top: 3px solid var(--border);

  &.added { border-color: var(--accent); }
  &.removed { border-color: var(--danger); }
  &.modified { border-color: var(--role-pulso); }

  ul {
    display: grid;
    gap: 6px;
    margin: 6px 0 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: grid;
    font-size: 12px;
  }

  .kind {
    color: var(--text-2);
    font-size: 10px;
    text-transform: uppercase;
  }
}

@media (max-width: 1100px) {
  .result {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
