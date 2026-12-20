<script setup lang="ts">
import { Notify } from 'quasar'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Chord } from '@/api/types'
import { useFocusRange } from '@/composables/useFocusRange'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useWorkspaceStore } from '@/stores/workspace'
import { pitchName, prettyChord } from '@/utils/music'
import { formatRange } from '@/utils/time'

const song = useSongStore()
const player = usePlayerStore()
const workspace = useWorkspaceStore()
const { t, tm, rt } = useI18n()
const focus = useFocusRange()
const draft = ref('')
const correcting = ref(false)

const PITCH_CLASSES = ['C', 'C♯', 'D', 'E♭', 'E', 'F', 'F♯', 'G', 'A♭', 'A', 'B♭', 'B']

const chord = computed<Chord | null>(() => song.chords.find((item) => item.id === workspace.selectedChordId) ?? null)
const progression = computed(() => song.chords.filter((item) => item.end > focus.value.start && item.start < focus.value.end))
const localKeys = computed(() => song.harmony?.localKeys ?? [])
const inversionText = computed(() => {
  const inversion = chord.value?.inversion
  const names = tm('harmony.inversions') as unknown as Parameters<typeof rt>[0][]
  const name = inversion == null ? undefined : names[inversion]
  return name ? rt(name) : inversion == null ? '—' : String(inversion)
})
const chroma = computed(() => {
  const values = chord.value?.evidence.chroma ?? []
  const top = Math.max(...values, 1e-6)
  return values.map((value, index) => ({ name: PITCH_CLASSES[index]!, share: value / top }))
})
const motion = computed(() => chord.value?.motionFromPrevious ?? null)

watch(chord, (value) => {
  draft.value = value?.label ?? ''
  correcting.value = false
})

function select(item: Chord): void {
  workspace.selectedChordId = item.id
  void player.seek(item.start)
}

async function saveCorrection(): Promise<void> {
  if (!chord.value || !draft.value.trim()) return
  try {
    await song.correct('chord.set', { start: chord.value.start, end: chord.value.end, label: draft.value.trim() })
    correcting.value = false
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}
</script>

<template>
  <div class="harmony">
    <section class="current">
      <template v-if="chord">
        <header>
          <h3 class="music">{{ prettyChord(chord.label) }}</h3>
          <span class="meta num">{{ formatRange(chord) }}</span>
          <span v-if="chord.numeral" class="numeral music">{{ chord.numeral }}</span>
        </header>
        <p v-if="chord.corrected" class="meta">{{ t('harmony.corrected', { label: chord.detectedLabel ?? '—' }) }}</p>
        <dl class="facts">
          <div><dt>{{ t('harmony.bass') }}</dt><dd class="music">{{ chord.bass ? prettyChord(chord.bass) : '—' }}</dd></div>
          <div><dt>{{ t('harmony.inversion') }}</dt><dd>{{ inversionText }}</dd></div>
          <div v-if="chord.score != null" :title="t('harmony.scoreHint')"><dt>{{ t('detail.confidence') }}</dt><dd class="num">{{ t('harmony.score', { score: chord.score.toFixed(2) }) }}</dd></div>
        </dl>
        <div v-if="chord.alternatives.length" class="alternatives">
          <span class="label">{{ t('harmony.alternatives') }}</span>
          <span v-for="alternative in chord.alternatives" :key="alternative.label" class="chip music">{{ prettyChord(alternative.label) }} <span class="num">{{ alternative.score.toFixed(2) }}</span></span>
        </div>
        <div v-if="chord.evidence.pitches.length" class="evidence">
          <span class="label">{{ t('harmony.evidence') }}</span>
          <span class="num">{{ chord.evidence.pitches.map(pitchName).join(' · ') }}</span>
          <span v-if="chord.evidence.source" class="meta">({{ chord.evidence.source }})</span>
        </div>
        <div v-if="chroma.length" class="chroma" role="img" :aria-label="t('harmony.chroma')">
          <span class="label">{{ t('harmony.chroma') }}</span>
          <div class="bars">
            <span v-for="item in chroma" :key="item.name" :title="`${item.name}: ${item.share.toFixed(2)}`">
              <i :style="{ transform: `scaleY(${item.share})` }" /><em>{{ item.name }}</em>
            </span>
          </div>
        </div>
        <div v-if="motion" class="motion">
          <span class="label">{{ t('harmony.motion') }}</span>
          <span>{{ t('harmony.common') }}: <span class="num">{{ motion.common.map(pitchName).join(', ') || '—' }}</span></span>
          <span>{{ t('harmony.moves') }}: <span class="num">{{ motion.moves.map((move) => `${pitchName(move.from)}→${pitchName(move.to)}`).join(', ') || '—' }}</span></span>
        </div>
        <form v-if="correcting" class="correct" @submit.prevent="saveCorrection">
          <input v-model="draft" class="input" maxlength="12" :aria-label="t('harmony.correct')" :placeholder="t('harmony.labelHint')" autofocus />
          <button class="btn primary small" type="submit">{{ t('common.save') }}</button>
          <button class="btn quiet small" type="button" @click="correcting = false">{{ t('common.cancel') }}</button>
        </form>
        <button v-else class="btn small" @click="correcting = true">{{ t('harmony.correct') }}</button>
      </template>
      <p v-else class="meta">{{ t('harmony.selectChord') }}</p>
    </section>

    <section class="side">
      <h4 class="label">{{ t('harmony.progression') }} · <span class="num">{{ formatRange(focus) }}</span></h4>
      <ol class="progression">
        <li v-for="item in progression" :key="item.id">
          <button :class="{ active: item.id === chord?.id }" @click="select(item)">
            <span class="music">{{ prettyChord(item.label) }}</span>
            <span v-if="item.numeral" class="meta music">{{ item.numeral }}</span>
          </button>
        </li>
      </ol>
      <template v-if="localKeys.length">
        <h4 class="label">{{ t('harmony.keys') }}</h4>
        <ul class="keys">
          <li v-for="key in localKeys" :key="key.start">
            <span class="num meta">{{ formatRange(key) }}</span>
            <span class="music">{{ key.label ?? '—' }}</span>
            <span v-if="key.ambiguous" class="meta">{{ t('workspace.ambiguous') }}</span>
          </li>
        </ul>
      </template>
    </section>
  </div>
</template>

<style scoped lang="scss">
.harmony {
  display: grid;
  grid-template-columns: minmax(280px, 1.3fr) minmax(220px, 1fr);
  gap: 24px;
  height: 100%;
  padding: 12px 16px;
  overflow: auto;
}

.current {
  display: grid;
  align-content: start;
  gap: 10px;

  header {
    display: flex;
    align-items: baseline;
    gap: 12px;
  }

  h3 {
    font-size: 28px;
    font-weight: 600;
  }
}

.numeral {
  font-size: 18px;
  font-style: italic;
}

.facts {
  display: flex;
  gap: 24px;
  margin: 0;

  dt {
    color: var(--text-2);
    font-size: 11px;
  }

  dd {
    margin: 0;
  }
}

.alternatives,
.evidence,
.motion {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
}

.chroma .bars {
  display: grid;
  grid-template-columns: repeat(12, 1fr);
  gap: 3px;
  max-width: 360px;
  margin-top: 4px;

  span {
    display: grid;
    justify-items: center;
  }

  i {
    width: 100%;
    height: 36px;
    border-radius: 2px;
    background: var(--accent);
    transform-origin: bottom;
  }

  em {
    color: var(--text-2);
    font-size: 10px;
    font-style: normal;
  }
}

.correct {
  display: flex;
  gap: 6px;

  .input {
    width: 160px;
  }
}

.side {
  display: grid;
  align-content: start;
  gap: 8px;
}

.progression {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;

  button {
    display: grid;
    min-width: 44px;
    padding: 4px 8px;
    border: 1px solid var(--border);
    border-radius: var(--radius-s);
    background: var(--surface);
    text-align: center;
    cursor: pointer;

    &.active {
      border-color: var(--accent);
      background: var(--accent-soft);
    }
  }
}

.keys {
  display: grid;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;

  li {
    display: flex;
    gap: 10px;
  }
}
</style>
