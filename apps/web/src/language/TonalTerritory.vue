<script setup lang="ts">
/** Twelve pitch classes under one weighting at a time: what is frequent is not always what is important. */
import { computed, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { PitchClassViews, Weighting } from '@/composition/types'

const props = defineProps<{ views: PitchClassViews }>()

const { t } = useI18n()

const WEIGHTINGS: Weighting[] = ['count', 'duration', 'accent', 'phraseEnd']
const weighting = ref<Weighting>('duration')

const values = computed(() => props.views[weighting.value])
const max = computed(() => Math.max(...values.value, 0.001))
const ranked = computed(() => props.views.names.map((name, index) => ({ name, value: values.value[index] ?? 0 }))
  .filter(item => item.value > 0).sort((a, b) => b.value - a.value).slice(0, 3).map((item) => item.name))
const help = computed(() => (weighting.value === 'accent' ? t(`language.accentBasis.${props.views.accentBasis}`) : t(`language.weightingHelp.${weighting.value}`)))
// Centres measured in white-key widths, with the two natural semitone gaps.
const centres = [0.5, 1, 1.5, 2, 2.5, 3.5, 4, 4.5, 5, 5.5, 6, 6.5]
const selected = ref<number | null>(null)
const hover = ref<number | null>(null)
const active = computed(() => hover.value ?? selected.value)
const percent = new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: 1 })
const keys = computed(() => centres.map((centre, i) => ({
  name: (props.views.names[i] ?? '').replace('b', '♭').replace('#', '♯'),
  black: Number.isInteger(centre),
  left: centre / 7 * 100 + '%',
  height: (values.value[i] ?? 0) / max.value * 100 + '%',
  rare: (values.value[i] ?? 0) > 0 && (values.value[i] ?? 0) < max.value * 0.05,
  share: (values.value[i] ?? 0) > 0 && (values.value[i] ?? 0) < 0.001 ? '< 0,1 %' : percent.format(values.value[i] ?? 0),
})))

let audio: AudioContext | undefined
onUnmounted(() => { void audio?.close() })
function play(index: number) {
  selected.value = index
  audio ??= new AudioContext()
  if (audio.state === 'suspended') void audio.resume()
  const tone = audio.createOscillator()
  tone.frequency.value = 440 * 2 ** ((index - 9) / 12)
  const gain = audio.createGain()
  const now = audio.currentTime
  gain.gain.setValueAtTime(0, now)
  gain.gain.linearRampToValueAtTime(0.1, now + 0.015)
  gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.85)
  tone.connect(gain).connect(audio.destination)
  tone.start(now)
  tone.stop(now + 0.86)
}
</script>

<template>
  <div class="territory">
    <div class="segmented" role="radiogroup" :aria-label="t('language.weighting')">
      <button v-for="w in WEIGHTINGS" :key="w" role="radio" :aria-checked="weighting === w" @click="weighting = w">{{ t(`language.weightings.${w}`) }}</button>
    </div>
    <div class="readout">
      <span class="meta">{{ help }}</span>
      <strong v-if="active !== null">{{ keys[active]?.name }} · {{ keys[active]?.share }}</strong>
      <span v-else class="meta">Pulsa una tecla para oír su nota.</span>
    </div>
    <div class="instrument" @mouseleave="hover = null">
      <div class="bars" aria-hidden="true">
        <span
          v-for="(key,i) in keys" :key="i" class="bar" :class="{ active: active === i, rare: key.rare }"
          :style="{ left: key.left, height: key.height }" @mouseenter="hover = i" @click="play(i)"
        />
      </div>
      <div class="keyboard" role="group" aria-label="Piano de referencia · una octava">
        <button
          v-for="(key,i) in keys" :key="i" class="note" :class="{ black: key.black, active: active === i }"
          :style="{ left: key.left }" :aria-label="`Oír ${key.name}, ${key.share}`"
          @mouseenter="hover = i" @focus="hover = i" @blur="hover = null" @click="play(i)"
        >
          {{ key.name }}
        </button>
      </div>
    </div>
    <span v-if="keys.some(key => key.rare)" class="meta hint">El punto indica una presencia muy baja. Sin barra ni punto, el valor es cero.</span>
    <p class="readout">
      <span v-if="ranked.length">Destacan <strong>{{ ranked.join(' · ') }}</strong></span>
      <span class="meta">{{ t('language.basedOn', { notes: views.notes, phrases: views.phrases }) }}</span>
    </p>
  </div>
</template>

<style scoped lang="scss">
.territory { display: grid; gap: 12px; min-width: 0; p { margin: 0; } }
.segmented { justify-self: start; flex-wrap: wrap; }
.segmented button { padding: 5px 12px; cursor: pointer; }
.segmented button[aria-checked=true] { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.readout { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; flex-wrap: wrap; min-height: 20px; }
.instrument { background: var(--ws); padding: 16px 8px 8px; border-radius: 12px; }
.bars, .keyboard { position: relative; }
.bars { height: clamp(90px, 15vh, 156px); margin-bottom: 5px; }
.bar, .note { position: absolute; transform: translateX(-50%); cursor: pointer; }
.bar { bottom: 0; width: 5.5%; background: var(--accent); border-radius: 6px 6px 0 0; }
.bar.rare::after, .hint::before { content: ''; display: inline-block; border-radius: 50%; width: 7px; height: 7px; background: var(--accent); }
.bar.rare::after { position: absolute; bottom: calc(100% + 4px); left: 50%; transform: translateX(-50%); background: inherit; }
.hint::before { margin-right: 6px; }
.bar.active { background: var(--text); }
.keyboard { height: clamp(106px, 15vh, 150px); }
.note { top: 0; width: calc(100% / 7 - 2px); height: 100%; background: #fafbff; color: #242937;
  border: 1px solid #c8cdd8; border-radius: 5px 5px 9px 9px; display: grid; align-items: end;
  padding: 0 0 10px; font-size: 15px; font-weight: 600; }
.black { z-index: 1; background: #252837; color: white; width: 8%; height: 62%; border-color: #121420; font-size: 13px; }
.note.active { background: #6650d9; color: white; border-color: #5842c5; }
.note:focus-visible { outline: 3px solid var(--focus); outline-offset: -4px; }
</style>
