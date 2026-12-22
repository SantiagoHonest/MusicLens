<script setup lang="ts">
/**
 * «Composición»: the default view. Map on the left, shared inspector on the right, and the deeper level (notes or
 * evidence) under the map when the user asks for it. Selecting never starts or stops playback.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import CompositionMap from './CompositionMap.vue'
import ElementNotes from './ElementNotes.vue'
import EvidencePanel from './EvidencePanel.vue'
import { ChevronLeft, ChevronRight, Headphones, X } from '@lucide/vue'
import { usePlaybackFocus } from '@/composables/usePlaybackFocus'
import { useSongStore } from '@/stores/song'
import MapToolbar from './MapToolbar.vue'
import MusicalInspector from './MusicalInspector.vue'
import { useCompanionStore } from '@/stores/companion'
import { useCompositionStore } from '@/stores/composition'
import { useExplorationStore, type Depth } from '@/stores/exploration'
import { usePlayerStore } from '@/stores/player'
import { useWidth } from '@/studio/useLab'
import { formatRange, formatTime } from '@/utils/time'

const composition = useCompositionStore()
const exploration = useExplorationStore()
const player = usePlayerStore()
const companion = useCompanionStore()
const { t } = useI18n()

const host = ref<HTMLElement>()
const width = useWidth(host)

const element = computed(() => composition.element(exploration.elementId))
const region = computed(() => composition.region(exploration.regionId))
/** Span for level 4: the chosen appearance, else the selected region, else the first appearance. */
const focusSpan = computed(() => {
  const e = element.value
  if (!e) return null
  if (exploration.appearance !== null && e.appearances[exploration.appearance]) return e.appearances[exploration.appearance]!
  return region.value ?? e.appearances[0] ?? null
})
const song = useSongStore()
const focus = usePlaybackFocus()
const summary = ref(false)
const selected = computed(() => Boolean(element.value || region.value || exploration.ideaId || exploration.compare))
const inspecting = computed(() => selected.value || summary.value)
watch(selected, () => { summary.value = false })
function closeInspector() {
  summary.value = false
  exploration.clearSelection()
}

// Start with one audible transition, leaving enough time to hear both sides.
const changeIndex = ref<number | null>(null)
const transitionIndex = computed(() => {
  const regions = composition.regions
  if (changeIndex.value && regions[changeIndex.value]) return changeIndex.value
  const i = regions.findIndex((r, index) => index > 0 && regions[index - 1]!.elements.length && r.changes.added.length)
  return Math.max(1, i)
})
const transition = computed(() => composition.regions[transitionIndex.value])
const question = computed(() => {
  const changes = transition.value?.changes
  if (changes?.added.length && !changes.removed.length) return '¿Qué sonido se suma a los que ya estaban?'
  if (changes?.removed.length && !changes.added.length) return '¿Qué dejas de oír en la siguiente parte?'
  return '¿Qué sigue sonando y qué cambia?'
})
watch(() => song.loadedRun, () => { changeIndex.value = null })
function listenAcross() {
  const at = transition.value?.start
  if (at === undefined) return
  void focus.listen({ start: Math.max(0, at - 5), end: Math.min(song.duration, at + 7) },
    { source: 'context', label: 'Cambio de parte · ' + formatTime(at) })
}
const showDeep = computed(() => Boolean(element.value && exploration.depth >= 4))
const crumbs = computed(() => {
  const list: { label: string; depth: Depth }[] = [{ label: t('composition.crumbs.piece'), depth: 1 }]
  if (region.value) list.push({ label: [[region.value.letter, region.value.variant ? region.value.variant + 1 : null].filter(Boolean).join('·'), region.value.name].filter(Boolean).join(' · ') || formatRange(region.value), depth: 2 })
  if (element.value) list.push({ label: element.value.name, depth: 3 })
  if (showDeep.value) list.push({ label: t(exploration.depth === 4 ? 'composition.crumbs.notes' : 'composition.crumbs.evidence'), depth: exploration.depth })
  return list
})
const cues = computed(() => companion.cues.map((cue) => ({
  time: cue.phenomenon.start, active: companion.direction.cue?.id === cue.id, selected: companion.browsing === cue.id,
})))

function goCrumb(depth: Depth): void {
  if (depth === 1) exploration.clearSelection()
  else if (depth === 2) exploration.applyNavigation({ elementId: null, appearance: null, depth: 2 })
  else exploration.goDepth(depth)
}

function selectElement(id: string, appearance: number | null): void {
  exploration.selectElement(exploration.elementId === id && appearance === null && exploration.appearance === null ? null : id, appearance)
}

function selectRegion(id: string): void {
  if (exploration.regionId === id && !element.value && !exploration.compare) closeInspector()
  else exploration.applyNavigation({ regionId: id, elementId: null, ideaId: null, appearance: null, compare: null, depth: 2 })
}

function selectEvent(id: string): void {
  const event = composition.events.find((e) => e.id === id)
  if (!event) return
  if (event.elements[0]) exploration.selectElement(event.elements[0])
  else if (event.regionId) exploration.selectRegion(event.regionId)
}
</script>

<template>
  <div class="composition-view" :class="{ inspecting }">
    <div class="main">
      <nav v-if="selected" class="crumbs" :aria-label="t('composition.crumbs.label')">
        <template v-for="(crumb, index) in crumbs" :key="crumb.depth">
          <span v-if="index" class="sep" aria-hidden="true">›</span>
          <button class="crumb" :aria-current="index === crumbs.length - 1 ? 'location' : undefined" @click="goCrumb(crumb.depth)">{{ crumb.label }}</button>
        </template>
      </nav>
      <MapToolbar v-if="composition.map" :summary="summary" :selected="selected" @summary="selected ? closeInspector() : summary = !summary" />
      <div ref="host" class="map-host" data-testid="composition-map">
        <p v-if="composition.loading && !composition.map" class="meta pad">{{ t('composition.loading') }}</p>
        <p v-else-if="composition.error" class="notice error pad" role="alert">{{ composition.error }}</p>
        <p v-else-if="!song.loadedRun && ['running','queued'].includes(song.project?.analysisStatus ?? '')" class="meta pad" role="status">El mapa aparecerá al terminar el análisis.</p>
        <CompositionMap
          v-else-if="composition.map && width" :map="composition.map" :elements="composition.visibleElements" :width="width" :cues="cues"
          :emphasis="exploration.emphasis" :transition-time="!selected ? transition?.start : undefined"
          :frame="player.loopEnabled ? player.loop : null"
          @select-element="selectElement" @select-region="selectRegion" @select-event="selectEvent" @seek="(time) => player.seek(time)"
        />
      </div>
      <div v-if="composition.map && !selected" class="guide">
        <template v-if="transition">
          <div class="prompt">
            <span class="meta">Escucha guiada · {{ formatTime(transition.start) }}</span>
            <strong>{{ question }}</strong>
          </div>
          <button class="btn primary" @click="listenAcross"><Headphones :size="16" /> Escuchar el cambio</button>
          <button class="btn quiet" @click="selectRegion(transition.id)">Ver qué cambia</button>
          <div v-if="composition.regions.length > 2" class="steps">
            <button class="btn quiet small icon" aria-label="Cambio anterior" :disabled="transitionIndex <= 1" @click="changeIndex = transitionIndex - 1"><ChevronLeft :size="16" /></button>
            <button class="btn quiet small icon" aria-label="Cambio siguiente" :disabled="transitionIndex >= composition.regions.length - 1" @click="changeIndex = transitionIndex + 1"><ChevronRight :size="16" /></button>
          </div>
        </template>
        <span v-else>Sin divisiones claras. Sigue las entradas y salidas de cada sonido.</span>
      </div>
      <p v-if="composition.map && !composition.visibleElements.length" class="meta pad">No se distinguen elementos principales. Consulta el resumen para revisar las fuentes.</p>
      <div v-if="showDeep && element" class="deep">
        <ElementNotes v-if="exploration.depth === 4 && focusSpan" :element="element" :span="focusSpan" />
        <EvidencePanel v-else-if="exploration.depth === 5" :element="element" />
      </div>
    </div>
    <div v-if="inspecting" class="inspector">
      <button class="btn quiet small close" aria-label="Cerrar detalle" @click="closeInspector"><X :size="15" /> Volver al mapa</button>
      <MusicalInspector />
    </div>
  </div>
</template>

<style scoped lang="scss">
.composition-view {
  display: grid; grid-template-columns: minmax(0, 1fr); flex: 1; min-height: 0; min-width: 0; background: var(--ws);
  &.inspecting { grid-template-columns: minmax(0, 1fr) minmax(280px, 340px); }
}
.guide { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin: 14px 18px; padding: 16px 18px; border-radius: 10px; background: var(--panel); }
.prompt { display: grid; gap: 4px; margin-right: auto; }
.prompt strong { font-size: 15px; font-weight: 550; }
.steps { display: flex; border-left: 1px solid var(--border); padding-left: 8px; }
.close { margin: 10px 12px 0; }
.main { display: flex; flex-direction: column; min-width: 0; min-height: 0; overflow: auto; padding: clamp(4px, 1.8vw, 36px); }
.crumbs { display: flex; align-items: center; gap: 4px; padding: var(--space-2) var(--space-3) 0; font-size: var(--text-small); }
.crumb { padding: 2px 4px; border: none; border-radius: var(--radius-s); background: none; color: var(--text-3); cursor: pointer;
  &[aria-current='location'] { color: var(--text); font-weight: 600; } &:hover { color: var(--text); } }
.sep { color: var(--text-3); }
.crumbs, .map-host, .deep { flex: none; }
.map-host { padding: var(--space-3) var(--space-3) 0; min-height: 120px; }
.pad { padding: var(--space-3); }
.deep { margin: var(--space-2) var(--space-3) var(--space-3); padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-l); background: var(--panel); }
.inspector { overflow: auto; border-left: 1px solid var(--border); background: var(--panel); }

@media (width <= 1100px) {
  .main { padding: 0; }
  .composition-view.inspecting { grid-template-columns: minmax(0,1fr); grid-template-rows: minmax(0,1fr) minmax(0,42%); }
  .inspector { border-top: 1px solid var(--border); border-left: none; }
}
</style>
