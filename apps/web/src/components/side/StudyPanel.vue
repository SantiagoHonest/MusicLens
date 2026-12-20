<script setup lang="ts">
/**
 * Guided listening in six steps. The explanation is built only from measured differences
 * between two sections, and stays hidden until the user has written a hypothesis or asks for it.
 */
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'
import type { CompareItem, Comparison, Range, Section, Technique } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatRange } from '@/utils/time'

const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const router = useRouter()
const { t, tm, rt } = useI18n()
const step = ref(0)
const sectionA = ref('')
const sectionB = ref('')
const hypothesis = ref('')
const revealed = ref(false)
const comparison = ref<Comparison | null>(null)
const technique = ref<Technique>('layering')

const steps = computed(() => (tm('study.steps') as unknown as Parameters<typeof rt>[0][]).map((item) => rt(item)))
const a = computed(() => song.sections.find((item) => item.id === sectionA.value) ?? null)
const b = computed(() => song.sections.find((item) => item.id === sectionB.value) ?? null)
const layersWithAudio = computed(() => song.layers.filter((track) => track.hasAudio || song.notes.get(track.key)?.length))
const explanation = computed(() => (comparison.value ? explain(comparison.value) : []))

/** Default pair: the first change of section family, where most songs teach something. */
function pickDefaultPair(): void {
  const sections = song.sections
  const first = sections[0]
  const change = sections.find((item) => first && item.label.replace(/'+$/, '') !== first.label.replace(/'+$/, ''))
  sectionA.value = first?.id ?? ''
  sectionB.value = change?.id ?? sections[1]?.id ?? ''
}

function names(items: CompareItem[], kind: CompareItem['kind']): string {
  return items.filter((item) => item.kind === kind).map((item) => item.label).join(', ')
}

function explain(result: Comparison): string[] {
  const lines: string[] = []
  const added = names(result.added, 'track')
  const removed = names(result.removed, 'track')
  const chordsChange = result.added.some((item) => item.kind === 'chord') || result.removed.some((item) => item.kind === 'chord')
  if (added || removed) {
    lines.push(t('study.techniques.layers', {
      added: added || '—', removed: removed || '—', chords: chordsChange ? t('study.techniques.changes') : t('study.techniques.keeps'),
    }))
  }
  const density = result.modified.find((item) => item.ref === 'onsetsPerSecond')
  if (density) lines.push(t('study.techniques.density', { before: result.a.measures.onsetsPerSecond ?? '—', after: result.b.measures.onsetsPerSecond ?? '—' }))
  const register = result.modified.filter((item) => item.kind === 'track')
  if (register.length) lines.push(t('study.techniques.register', { detail: register.map((item) => `${item.label}: ${item.detail}`).join('; ') }))
  const newChords = names(result.added, 'chord')
  if (newChords) lines.push(t('study.techniques.harmony', { chords: newChords }))
  return lines.length ? lines : [t('study.techniques.same')]
}

async function loadComparison(): Promise<void> {
  if (!a.value || !b.value) return
  comparison.value = await api.post<Comparison>('/compare', { projectId: song.id, a: range(a.value), b: range(b.value) })
}

function range(section: Section): Range {
  return { start: section.start, end: section.end }
}

async function listen(section: Section | null): Promise<void> {
  if (!section) return
  workspace.reveal(section, song.duration)
  await player.setLoop(range(section))
  await player.play(section.start)
}

function goCompare(): void {
  if (!a.value || !b.value) return
  workspace.compareA = range(a.value)
  workspace.compareB = range(b.value)
  workspace.detailTab = 'compare'
}

async function saveHypothesis(): Promise<void> {
  if (!hypothesis.value.trim() || !a.value || !b.value) return
  await song.addAnnotation(a.value.start, b.value.end, hypothesis.value.trim(), null)
  Notify.create({ message: t('notes.title') })
}

async function createExercise(): Promise<void> {
  try {
    await api.post('/exercises', { projectId: song.id, technique: technique.value, start: a.value?.start ?? null, end: b.value?.end ?? null })
    Notify.create({ message: t('exercises.created'), actions: [{ label: t('app.exercises'), color: 'white', handler: () => void router.push('/exercises') }] })
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

watch(() => song.sections, pickDefaultPair, { immediate: true })
watch([sectionA, sectionB], () => {
  comparison.value = null
  revealed.value = false
})
watch(step, (value) => value >= 4 && !comparison.value && void loadComparison())
</script>

<template>
  <div class="study">
    <p v-if="!song.sections.length" class="meta">{{ t('study.noSections') }}</p>
    <template v-else>
      <p class="meta">{{ t('study.intro') }}</p>
      <div class="pair">
        <label class="field"><span>A</span>
          <select v-model="sectionA" class="input"><option v-for="item in song.sections" :key="item.id" :value="item.id">{{ item.label }} · {{ formatRange(item) }}</option></select>
        </label>
        <label class="field"><span>B</span>
          <select v-model="sectionB" class="input"><option v-for="item in song.sections" :key="item.id" :value="item.id">{{ item.label }} · {{ formatRange(item) }}</option></select>
        </label>
      </div>

      <ol class="steps" :aria-label="t('study.title')">
        <li v-for="(name, index) in steps" :key="index" :class="{ current: index === step, done: index < step }">
          <button :aria-current="index === step ? 'step' : undefined" @click="step = index"><span class="num">{{ index + 1 }}</span>{{ name }}</button>
        </li>
      </ol>

      <section class="step">
        <template v-if="step === 0">
          <p>{{ t('study.observe') }}</p>
        </template>
        <template v-else-if="step === 1">
          <p>{{ t('study.listenLayer') }}</p>
          <div class="list">
            <button v-for="track in layersWithAudio" :key="track.key" class="btn small" :aria-pressed="player.soloed.has(track.key) && player.soloed.size === 1" @click="player.soloKeys([track.key]); listen(a)">
              {{ track.label }}
            </button>
            <button class="btn small quiet" @click="player.soloKeys([]); player.listening = 'original'">{{ t('track.original') }}</button>
          </div>
        </template>
        <template v-else-if="step === 2">
          <p>{{ t('study.hypothesis', { a: a?.label ?? 'A', b: b?.label ?? 'B' }) }}</p>
          <textarea v-model="hypothesis" class="input" rows="4" :placeholder="t('study.hypothesisPlaceholder')" />
          <button class="btn small" :disabled="!hypothesis.trim()" @click="saveHypothesis">{{ t('study.saveHypothesis') }}</button>
        </template>
        <template v-else-if="step === 3">
          <p>{{ t('study.compareText', { a: a?.label ?? 'A', b: b?.label ?? 'B' }) }}</p>
          <div class="list">
            <button class="btn small" @click="listen(a)">{{ t('compare.listenA') }}</button>
            <button class="btn small" @click="listen(b)">{{ t('compare.listenB') }}</button>
            <button class="btn small quiet" @click="goCompare">{{ t('compare.title') }}</button>
          </div>
        </template>
        <template v-else-if="step === 4">
          <button v-if="!revealed" class="btn small" @click="revealed = true">{{ t('study.reveal') }}</button>
          <template v-else>
            <p v-if="!comparison" class="meta">{{ t('common.loading') }}</p>
            <ul v-else class="explanation">
              <li v-for="line in explanation" :key="line">{{ line }}</li>
            </ul>
            <p class="meta">{{ t('common.measured') }} · {{ formatRange(a ?? { start: 0, end: 0 }) }} → {{ formatRange(b ?? { start: 0, end: 0 }) }}</p>
            <button class="btn quiet small" @click="revealed = false">{{ t('study.hide') }}</button>
          </template>
        </template>
        <template v-else>
          <p>{{ t('study.practise') }}</p>
          <label class="field"><span>{{ t('exercises.technique') }}</span>
            <select v-model="technique" class="input">
              <option v-for="name in (['layering', 'motif', 'pulse', 'voice_leading'] as const)" :key="name" :value="name">{{ t(`exercises.techniques.${name}`) }}</option>
            </select>
          </label>
          <button class="btn primary small" @click="createExercise">{{ t('exercises.create') }}</button>
        </template>
      </section>

      <div class="nav">
        <button class="btn quiet small" :disabled="step === 0" @click="step--">{{ t('study.previous') }}</button>
        <button class="btn small" :disabled="step === steps.length - 1" @click="step++">{{ t('study.next') }}</button>
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
.study {
  display: grid;
  align-content: start;
  gap: 12px;
  padding: 14px 16px 24px;
}

.pair {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.steps {
  display: grid;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;

  button {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    min-height: 30px;
    padding: 0 8px;
    border: 0;
    border-radius: var(--radius-s);
    background: none;
    color: var(--text-2);
    text-align: left;
    cursor: pointer;

    .num {
      display: grid;
      place-items: center;
      width: 20px;
      height: 20px;
      border: 1px solid var(--border-strong);
      border-radius: 50%;
      font-size: 11px;
    }
  }

  .done button .num {
    border-color: var(--accent);
    background: var(--accent);
    color: var(--on-accent);
  }

  .current button {
    background: var(--panel);
    color: var(--text);
    font-weight: 600;
  }
}

.step {
  display: grid;
  gap: 10px;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--bg);
}

.list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.explanation {
  display: grid;
  gap: 6px;
  margin: 0;
  padding-left: 18px;
}

.nav {
  display: flex;
  justify-content: space-between;
}
</style>
