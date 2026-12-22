<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useSongStore } from '@/stores/song'
import { usePlayerStore } from '@/stores/player'
import { useExplorationStore } from '@/stores/exploration'
import { audition, limits, renderExample, type Block, type Interactive, type Played } from '@/studio/interactive'
import type { Presentation } from '@/studio/types'

const props = defineProps<{ scene: Presentation; data: Interactive }>()
const emit = defineEmits<{ status: [state: string] }>()
const song = useSongStore()
const player = usePlayerStore()
const exploration = useExplorationStore()
const v = reactive<Record<string, number>>({ step: 0, voice: -1, gain: 1, tempo: props.data.example?.tempo ?? 100, ...props.data.variables })
const range = computed(() => props.scene.region ?? { start: 0, end: song.duration })
const steps = computed(() => [...new Set(props.data.blocks.map(b => b.step ?? 0))].sort((a,b) => a-b))
const visible = computed(() => props.data.blocks.filter(b => b.step == null || b.step === v.step))
const names = 'Do Do♯ Re Re♯ Mi Fa Fa♯ Sol Sol♯ La La♯ Si'.split(' ')
const keyOffsets = [0,1,1,2,2,3,4,4,5,5,6,6,7]
const keys = keyOffsets.map((left,i) => ({pitch:36+i,left:left*12.5+'%',black:names[i%12]!.includes('♯')}))
const fixedRange = computed(() => {
  const tones = props.data.example?.notes.flatMap(n=>n.pitches) ?? []
  const keyboard = props.data.blocks.some(b=>b.type==='PianoKeyboard')
  return keyboard ? [36,48,...tones] : tones
})
const example = computed(() => props.data.example ? renderExample(props.data.example, v) : [])
const contextNotes = computed(() => [...song.notes.entries()].flatMap(([key,notes],voice) => notes
  .filter(n => n.end > range.value.start && n.start < range.value.end)
  .map(n => ({...n, key, voice, role: null, start: Math.max(n.start-range.value.start,0), end: n.end-range.value.start }))))
function notes(b: Block): Played[] {
  return props.data.example && !b.trackKey ? example.value : contextNotes.value.filter(n => !b.trackKey || n.key === b.trackKey).slice(0,1000)
}
const duration = computed(() => props.data.example ? Math.max(.1,...example.value.map(n => n.end)) : range.value.end-range.value.start)
const time = ref(0)
const running = ref(false)
const sourceLabel = (b: Block) => {
  const track = song.tracks.find(t=>t.key===b.trackKey)
  if (!track && b.type==='MidiPlayer') return 'Reconstrucción MIDI'
  if (!track || track.key==='original') return song.isSynthetic ? 'Proyecto MIDI' : 'Mezcla original'
  return (b.type==='MidiPlayer' || !track.hasAudio ? 'Reconstrucción MIDI · ' : 'Fuente separada · ')+track.label
}
let ctx: AudioContext | undefined
let silence: (() => void) | undefined
let frame = 0
function stop() {
  cancelAnimationFrame(frame)
  silence?.()
  silence = undefined
  if (running.value) emit('status','opened')
  running.value = false
  time.value = 0
}
async function play(original = false) {
  if (!props.data.example) return
  player.pause()
  stop()
  ctx ??= new AudioContext()
  const current = ctx
  await ctx.resume()
  if (current.state !== 'running') return
  const vars = original ? {} : {...v}
  const material = renderExample(props.data.example,vars)
  if (!material.length) return
  silence = audition(ctx,material,vars,props.data.example)
  running.value = true
  emit('status','playing')
  const start = ctx.currentTime
  const end = Math.max(...material.map(n => n.end)) + (vars.delay ?? 0) + .38
  function tick() {
    time.value = ctx!.currentTime-start
    if (time.value < end) frame = requestAnimationFrame(tick)
    else if (v.loop) void play(original)
    else stop()
  }
  tick()
}
async function hear(b: Block) {
  stop()
  const track = song.tracks.find(t => t.key === b.trackKey)
  player.listening = b.type==='MidiPlayer' ? 'midi' : track && track.key !== 'original' ? track.hasAudio ? 'stems' : 'midi' : 'original'
  player.soloKeys(track ? [track.key] : [])
  await player.setLoop(v.loop ? range.value : null)
  exploration.onceUntil = v.loop ? null : range.value.end
  await player.play(range.value.start)
  if (player.playing) emit('status','playing')
}
watch(() => player.playing,playing => { if (playing) stop() })
onBeforeUnmount(() => { stop(); void ctx?.close() })
function change(b: Block, value: number) {
  if (b.type === 'PianoKeyboard' && v.voice !== 0) v.voice = -1
  const key = b.bind ?? 'bass'
  const [lo,hi] = limits[key] ?? [0,1]
  v[key] = Math.min(hi!,Math.max(lo!,value))
  if (b.audition || running.value) void play()
}
function explain(text = '') {
  return text.replace(/\{(\w+)\}/g,(_,key) => key === 'bass' && v.bass != null ? names[v.bass%12]! : String(v[key] ?? '—'))
}
function points(values: number[]) {
  const min = Math.min(...values)
  const scale = Math.max(...values)-min || 1
  return values.map((x,i) => [i*100/Math.max(1,values.length-1),95-90*(x-min)/scale])
}
function roll(b: Block) {
  const list = notes(b)
  const pitches = [...list.map(n => n.pitch), ...(b.trackKey ? [] : fixedRange.value)]
  const min = Math.min(...pitches)
  const height = Math.max(12, Math.max(...pitches)-min+1)
  const voices = [...new Set(list.map(n=>n.voice))]
  return list.map(n => ({x: n.start/duration.value*100, width: (n.end-n.start)/duration.value*100,
    y: ['RhythmGrid','LayerBlocks'].includes(b.type) ? 5 + 90*voices.indexOf(n.voice)/voices.length : 92-88*(n.pitch-min)/height, voice:n.voice, pitch:n.pitch }))
}
const playhead = computed(() => (props.data.example ? time.value : player.position-range.value.start)*100/duration.value)
</script>

<template>
  <div class="controls">
    <template v-if="data.example">
      <button class="primary" @click="running ? stop() : play()">{{ running ? 'Detener' : '▶ Oír ejemplo' }}</button>
      <span>Ejemplo pedagógico · síntesis MIDI</span>
    </template>
    <button v-if="scene.region" @click="player.playing ? player.pause() : hear({type:'AudioPlayer'})">{{ player.playing ? 'Pausa' : song.isSynthetic ? '▶ Proyecto MIDI' : '▶ Mezcla original' }}</button>
    <button v-for="s in steps.length > 1 ? steps : []" :key="s" :aria-pressed="v.step===s" @click="v.step=s">Paso {{ s+1 }}</button>
  </div>
  <div class="blocks" :class="data.layout">
    <section v-for="(b,i) in visible" :key="i" :class="{wide:b.span===2}">
      <strong v-if="b.title && b.type!=='ParameterSlider'">{{ explain(b.title) }}</strong>
      <p v-if="b.text">{{ explain(b.text) }}</p>
      <div v-if="b.type==='PianoKeyboard'" class="keyboard">
        <button v-for="k in keys" :key="k.pitch" :style="{left:k.left}" :class="{black:k.black}" :aria-label="k.pitch===48?'Do superior':names[k.pitch%12]" :aria-pressed="v[b.bind ?? 'bass']===k.pitch" @click="change(b,k.pitch)">{{ names[k.pitch%12] }}</button>
      </div>
      <div v-else-if="['ScaleMap','ChordDiagram'].includes(b.type)" class="controls">
        <b v-for="k in new Set(notes(b).map(n=>n.pitch%12))" :key="k" class="tone" :class="{support:v.bass!=null && k===v.bass%12}">{{ names[k] }}</b>
      </div>
      <label v-else-if="b.type==='ParameterSlider' && b.bind">
        {{ b.title ?? b.bind }} · {{ v[b.bind] ?? limits[b.bind]?.[0] }}
        <input type="range" :min="limits[b.bind]?.[0]" :max="limits[b.bind]?.[1]" :step="limits[b.bind]?.[2] ?? 1" :value="v[b.bind] ?? limits[b.bind]?.[0]" @input="change(b,Number(($event.target as HTMLInputElement).value))">
      </label>
      <div v-else-if="b.type==='ChoiceSelector' && b.bind" class="controls">
        <button v-for="(choice,j) in b.choices" :key="j" :aria-pressed="v[b.bind]===j" @click="change(b,j)">{{ choice }}</button>
        <button v-if="b.bind==='voice'" :aria-pressed="v.voice===-1" @click="change(b,-1)">Juntas</button>
      </div>
      <button v-else-if="b.type==='Toggle' || b.type==='LoopControl'" :aria-pressed="!!v[b.bind ?? 'loop']" @click="change({...b,bind:b.bind ?? 'loop'},Number(!v[b.bind ?? 'loop']))">{{ b.title ?? 'Repetir' }}</button>
      <button v-else-if="b.type==='AudioPlayer' || (b.type==='MidiPlayer' && !data.example)" @click="hear(b)">▶ {{ sourceLabel(b) }}</button>
      <button v-else-if="b.type==='MidiPlayer'" @click="play()">▶ Ejemplo MIDI</button>
      <div v-else-if="b.type==='ABComparison'" class="controls"><button @click="play(true)">A · Ejemplo inicial</button><button @click="play()">B · Variación</button></div>
      <div v-else-if="['CompositionTimeline','HarmonicTimeline'].includes(b.type)" class="timeline">
        <button v-for="r in b.type==='HarmonicTimeline' ? song.chords : song.sections" :key="r.id" :style="{flexGrow:r.end-r.start}" :aria-pressed="player.position>=r.start && player.position<r.end" @click="player.seek(r.start)">{{ r.label }}</button>
      </div>
      <template v-else-if="!['TextExplanation','ExerciseCard'].includes(b.type)">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" :aria-label="b.title ?? b.type">
          <path v-for="y in [20,40,60,80]" :key="y" :d="'M0 '+y+'h100'" stroke="var(--border)" stroke-width=".4" />
          <template v-if="b.values?.length || b.points?.length">
            <template v-if="['BarChart','Heatmap','FrequencySpectrum'].includes(b.type)">
              <rect v-for="([,y],j) in points(b.values ?? [])" :key="j" :x="100*j/(b.values?.length || 1)" :y="b.type==='Heatmap'?0:y" :width="90/(b.values?.length || 1)" :height="b.type==='Heatmap'?100:100-y!" :opacity="b.type==='Heatmap'?1-y!/100:1" />
            </template>
            <template v-else-if="b.type==='XYPlot'">
              <circle v-for="(point,j) in b.points" :key="j" :cx="point[0]" :cy="100-point[1]" r="1" />
            </template>
            <polyline v-else :points="points(b.values ?? []).join(' ')" fill="none" stroke="currentColor" vector-effect="non-scaling-stroke" stroke-width="2" />
          </template>
          <template v-else-if="b.type!=='AnnotationLayer'">
            <polyline v-if="['MotifContour','VoiceRelationshipMap','MotifComparison'].includes(b.type)" :points="roll(b).map(n=>[n.x,n.y]).join(' ')" fill="none" stroke="currentColor" stroke-width=".4" />
            <rect v-for="(n,j) in roll(b)" :key="j" :x="n.x" :y="n.y" :width="Math.max(.4,n.width-.3)" height="5" :style="{fill:n.voice%2?'var(--accent)':'#cf873b'}"><title>{{ names[n.pitch%12] }} · MIDI {{ n.pitch }}</title></rect>
          </template>
          <g v-for="(g,j) in b.graphics" :key="j">
            <circle v-if="g.kind==='point'" :cx="g.x" :cy="g.y" r="1.5" />
            <rect v-else-if="['rect','band'].includes(g.kind)" :x="g.x" :y="g.y" :width="Math.abs(g.x2-g.x)" :height="g.kind==='band'?100:Math.abs(g.y2-g.y)" opacity=".5" />
            <text v-else-if="g.kind==='label'" :x="g.x" :y="g.y" font-size="5">{{ g.label }}</text>
            <path v-else :d="'M'+g.x+' '+g.y+(g.kind==='curve'?' Q50 0 ':' L')+g.x2+' '+g.y2" stroke="currentColor" fill="none" />
            <path v-if="g.kind==='arrow'" :transform="'translate('+g.x2+' '+g.y2+') rotate('+Math.atan2(g.y2-g.y,g.x2-g.x)*180/Math.PI+')'" d="M0 0L-3 -3V3Z" />
          </g>
          <line v-if="running || player.playing" :x1="playhead" :x2="playhead" y2="100" stroke="var(--text)" stroke-width=".35" />
        </svg>
      </template>
    </section>
  </div>
</template>

<style scoped>
.blocks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:16px 0}
.main{grid-template-columns:2fr 1fr}.rows{display:block}.wide{grid-column:1/-1}
section{padding:16px;border:1px solid var(--border);border-radius:10px;min-width:0}
svg{display:block;height:145px;width:100%;fill:var(--accent);color:var(--accent);margin-top:10px}
.timeline{display:flex;overflow:auto;gap:2px;margin-top:12px}
.keyboard{position:relative;margin-top:10px;height:86px}
.keyboard button{position:absolute;width:calc(12.5% - 1px);background:#f6f5f4;color:#222;top:0;padding:0 0 6px;height:100%;font-size:12px;display:grid;align-items:end;white-space:nowrap}
.keyboard .black{background:#242732;color:white;height:60%;width:8%;transform:translateX(-50%);z-index:1;font-size:clamp(9px,1vw,11px)}
.keyboard button:focus-visible{outline:2px solid var(--accent);outline-offset:1px;z-index:2}
.keyboard button:hover{background:#c9bffa;color:#171514}
.keyboard button[aria-pressed=true],.tone.support{background:#e8a354;color:#171514}
.tone{padding:10px;border-radius:4px;background:color-mix(in srgb,var(--accent) 25%,var(--surface));margin-top:10px}
input{width:100%;accent-color:var(--accent)}
p{margin:0;line-height:1.55}
@media(max-height:780px){section{padding:10px 14px}svg{height:98px}.blocks{gap:8px;margin:10px 0}.keyboard{height:74px}}
@media(max-width:760px){.blocks{display:block}section{margin-bottom:8px}}
</style>
