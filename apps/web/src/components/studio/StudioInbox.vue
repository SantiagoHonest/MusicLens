<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, layerSpec, followStudio } from '@/api/client'
import { useSongStore } from '@/stores/song'
import { usePlayerStore } from '@/stores/player'
import { useExplorationStore } from '@/stores/exploration'
import { applyScene, restoreScene } from '@/studio/orchestrator'
import { bassLab } from '@/studio/interactive'
import type { Presentation } from '@/studio/types'
import StudioCanvas from './StudioCanvas.vue'

interface Layer { id:string; revision:number; title:string; origin:string; author:string; stale:boolean; methodology:string; limitations:string[]; auditoryAccess:string; evidenceRefs:string[] }
interface Scene { canListen:boolean; id:string; title:string; status:string; saved:boolean; stale:boolean }
interface Inbox { scenes:Scene[]; layers:Layer[]; audio:{id:string;clientId:string;trackKey:string;start:number;end:number}[] }
interface Item { name?:string; annotation?:string; pitch?:number; start?:number; end?:number; label?:string; text?:string }
interface Diff { operations:{op:string;domain:string;targets:string[]}[]; changes:{id:string;domain:string;trackKey?:string;before?:Item;after?:Item}[] }
const song = useSongStore()
const player = usePlayerStore()
const exploration = useExplorationStore()
const { t } = useI18n()
const root = computed(() => '/projects/'+song.id+'/studio')
const dialog = ref<HTMLDialogElement>()
const inbox = ref<Inbox>({scenes:[],layers:[],audio:[]})
const scene = ref<Presentation>()
const layer = ref<Layer>()
const diff = ref<Diff>()
const chosen = ref<number[]>([])
const mode = ref('Paralelo')
const side = ref(false)
const error = ref('')
const busy = ref(false)
const actions: Record<string,string> = {add:'Añadir',remove:'Quitar',transpose:'Transportar',retime:'Cambiar duración o posición',replace:'Sustituir',merge:'Unir',split:'Dividir',relabel:'Renombrar',annotate:'Anotar'}
const pending = computed(() => inbox.value.scenes.filter(s=>!s.saved && ['prepared','delivered'].includes(s.status)).length + inbox.value.audio.length)
const token = (l:Layer) => l.id+'@'+l.revision
const active = computed(() => layerSpec.value.split(',').filter(Boolean))
const origin: Record<string,string> = { ai:'Propuesta IA',user:'Confirmada por ti',external:'Contexto externo',educational:'Ejemplo pedagógico' }
const launchHint = computed(() => pending.value ? t('studio.inbox.launchPending', { n: pending.value }, pending.value) : t('studio.inbox.launchHint'))
const label = computed(() => active.value.map(k=>k==='original'?'Original':inbox.value.layers.find(l=>token(l)===k)?.title ?? 'Capa').join(' + '))
let timer = 0
let applied = false
let previous = ''
const direct = new URLSearchParams(location.search).get('studio')
async function refresh() {
  const pid = song.id
  if (!pid) return
  const result = await api.get<Inbox>(root.value)
  if (song.id !== pid) return
  inbox.value = result
  for (const item of result.scenes.filter(s=>s.status==='prepared')) await state(item.id,'delivered')
}
async function state(id:string,status:string) {
  await api.post(root.value+'/state/'+id,{status})
}
async function report(status:string) {
  if (scene.value?.id && inbox.value.scenes.some(s=>s.id===scene.value?.id)) await state(scene.value.id,status)
}
async function decide(id:string,status:string) {
  await state(id,status)
  await refresh()
}
function show() {
  if (!dialog.value?.open) {
    error.value = ''
    previous = layerSpec.value
    dialog.value?.showModal()
  }
}
function receive(event:Event) {
  const value = (event as CustomEvent<Presentation>).detail
  if (value.projectId !== song.id) return
  show()
  applied = true
  scene.value = value
}
onMounted(async()=>{
  window.addEventListener('musiclens:studio',receive)
  timer = window.setInterval(()=>{ if (!document.hidden) void refresh().catch(fail) },12000)
  try {
    await refresh()
    const item = inbox.value.scenes.find(s=>s.id===direct)
    if (item && !item.stale) await open(item)
  } catch(e) { fail(e) }
})
onUnmounted(()=>{
  clearInterval(timer)
  window.removeEventListener('musiclens:studio',receive)
  layerSpec.value=''
  followStudio.value=false
})
watch(()=>song.loadedRun,()=>{ void refresh().catch(fail) })
watch(()=>player.playing,playing=>{
  if (!playing && scene.value) void report('opened').catch(fail)
})
function fail(e:unknown) { error.value=(e as Error).message }
async function open(item:Scene,listen=false) {
  try {
    const {presentation:p} = await api.get<{presentation:Presentation}>('/presentations/'+item.id)
    if (p.projectId!==song.id) return
    const validation=await api.post<{valid:boolean;errors:string[]}>('/presentations/validate',p)
    if (!validation.valid) throw new Error(validation.errors.join(' · '))
    await applyScene(p)
    await state(item.id,'opened')
    if (!p.interactive) dialog.value?.close()
    if (listen && p.region && !p.sequence?.length) {
      if (!p.mix?.source) player.listening='original'
      if (!p.loop) await player.setLoop(null)
      exploration.onceUntil=p.region.end
      await player.play(p.region.start)
      if (player.playing) await state(item.id,'playing')
    }
  } catch(e) { fail(e); await state(item.id,'error').catch(fail) }
}
async function save(id:string) { await api.post('/presentations/'+id+'/save'); await refresh() }
function demo() {
  scene.value={title:'¿Qué cambia si solo mueves el bajo?',projectId:song.id,interactive:bassLab}
}
async function inspect(l:Layer) {
  error.value=''
  try {
    diff.value=await api.get<Diff>(root.value+'/layers/'+l.id+'/'+l.revision)
    layer.value=l
    chosen.value=diff.value.operations.map((_,i)=>i)
    side.value=true
  } catch(e) { fail(e) }
}
async function activate(spec:string) {
  if (busy.value) return
  const before=layerSpec.value
  busy.value=true
  error.value=''
  try {
    layerSpec.value=spec
    await song.refresh()
  } catch(e) {
    fail(e)
    layerSpec.value=before
    await song.refresh()
  } finally { busy.value=false }
}
async function accept() {
  const l=layer.value!
  if (exploration.temporary?.label==='Comparar MIDI') await exploration.restore()
  try {
    const result=await api.post<Layer>(root.value+'/layers/'+l.id+'/'+l.revision,{indices:chosen.value})
    await refresh()
    await activate(token(result))
    previous=layerSpec.value
    layer.value=undefined
  } catch(e) { fail(e) }
}
const changedNotes = computed(()=>diff.value?.changes.filter(c=>c.domain==='notes') ?? [])
const bounds = computed(()=>{
  const notes=changedNotes.value.flatMap(c=>[c.before,c.after]).filter((n):n is Item=>!!n)
  const start=Math.max(0,Math.min(...notes.map(n=>n.start!),song.duration)-.5)
  return {start,end:Math.min(song.duration,Math.max(...notes.map(n=>n.end!),start)+.5),low:Math.min(...notes.map(n=>n.pitch!)),high:Math.max(...notes.map(n=>n.pitch!))}
})
async function audition(after:boolean) {
  player.pause()
  exploration.begin('Comparar MIDI','scene')
  side.value=after
  await activate(after?token(layer.value!):'')
  if (error.value) return
  player.listening='midi'
  player.soloKeys([...new Set(changedNotes.value.map(c=>c.trackKey!))])
  await player.setLoop(null)
  exploration.onceUntil=bounds.value.end
  await player.play(bounds.value.start)
}
function describe(n?:Item) {
  if (!n) return '—'
  return [n.pitch!=null?'MIDI '+n.pitch:'',n.name,n.label,n.text,n.annotation,n.start!=null?n.start+'–'+n.end+' s':''].filter(Boolean).join(' · ') || JSON.stringify(n)
}
async function back() {
  if (scene.value) {
    if (scene.value.id) await report('opened').catch(fail)
    scene.value=undefined
    if (applied) restoreScene()
    applied=false
  }
  if (layer.value) {
    if (exploration.temporary?.label==='Comparar MIDI') await exploration.restore()
    layer.value=undefined
    if (previous!==layerSpec.value) await activate(previous)
  }
  await refresh()
}
async function finish() {
  const id=scene.value?.id
  await back()
  if (id) await decide(id,'completed')
}
</script>

<template>
  <button class="launch" :title="launchHint" @click="show();refresh().catch(fail)">
    {{ t('studio.inbox.launch') }} <span v-if="pending" class="badge">{{ pending }}</span> <span v-if="label" class="layer">· {{ label }}</span>
  </button>
  <Teleport to="body">
    <dialog ref="dialog" :aria-label="t('studio.inbox.title')" @keydown.stop @keydown.esc.prevent="dialog?.close()" @close="back">
      <div class="controls studio-header">
        <button v-if="scene || layer" @click="back">← {{ t('studio.inbox.back') }}</button>
        <strong>{{ t('studio.inbox.title') }}</strong>
        <button class="close" @click="dialog?.close()">{{ t('studio.inbox.close') }} ×</button>
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
      <template v-if="scene?.interactive">
        <h2>{{ scene.title }}</h2>
        <p>{{ scene.objective }}</p>
        <StudioCanvas :key="scene.id ?? 'demo'" :scene="scene" :data="scene.interactive" @status="report" />
        <button v-if="scene.id" @click="finish">Completar experiencia</button>
      </template>
      <template v-else-if="layer && diff">
        <h2>{{ layer.title }}</h2>
        <p>{{ origin[layer.origin] }} · {{ layer.author }} · v{{ layer.revision }} · {{ layer.auditoryAccess==='client-declared-audio'?'El cliente declara haber analizado audio':layer.auditoryAccess==='structured'?'Solo datos':'Acceso auditivo desconocido' }}</p>
        <details><summary>Método, evidencia y límites</summary>{{ layer.methodology }} · {{ layer.evidenceRefs.join(', ') }} · {{ layer.limitations.join(' · ') }}</details>
        <div class="controls">
          <button v-for="name in ['A/B','Superponer','Paralelo']" :key="name" :aria-pressed="mode===name" @click="mode=name">{{ name }}</button>
          <button v-if="mode==='A/B'" @click="side=!side">Mostrar {{ side?'A':'B' }}</button>
          <template v-if="changedNotes.length">
            <button :disabled="busy" @click="audition(false)">▶ A · MIDI actual</button>
            <button :disabled="busy" @click="audition(true)">▶ B · MIDI propuesto</button>
            <button v-if="player.playing" @click="player.pause()">Pausa</button>
          </template>
        </div>
        <div v-if="changedNotes.length" class="rolls" :class="{overlay:mode==='Superponer'}">
          <template v-for="key in (['before','after'] as const)" :key="key">
            <svg v-if="mode!=='A/B'||side===(key==='after')" viewBox="0 0 100 100" preserveAspectRatio="none" :aria-label="key">
              <template v-for="c in changedNotes" :key="c.id">
                <rect v-if="c[key]" :x="100*(c[key]!.start!-bounds.start)/(bounds.end-bounds.start)" :y="4+87*(bounds.high-c[key]!.pitch!)/Math.max(1,bounds.high-bounds.low)" :width="100*(c[key]!.end!-c[key]!.start!)/(bounds.end-bounds.start)" height="6" :fill="key==='before'?'var(--warning)':'var(--accent)'" opacity=".8" />
              </template>
            </svg>
          </template>
        </div>
        <p>Solo cambios · A incluye tus correcciones. B es la propuesta. ¿Qué versión reconoces al escuchar?</p>
        <div v-for="c in diff.changes" :key="c.domain+c.trackKey+c.id" class="pair">
          <span v-if="mode!=='A/B'||!side">A · {{ describe(c.before) }}</span>
          <span v-if="mode!=='A/B'||side">B · {{ describe(c.after) }}</span>
        </div>
        <h3>Elige qué conservar en una capa personal</h3>
        <label v-for="(op,i) in diff.operations" :key="i"><input v-model="chosen" type="checkbox" :value="i"> {{ actions[op.op] }} · {{ op.domain==='notes'?'Notas':op.domain }} {{ op.targets.join(', ') }}</label>
        <button class="primary" :disabled="busy||!chosen.length" @click="accept">Aceptar selección ({{ chosen.length }})</button>
      </template>
      <template v-else>
        <h2>¿Qué quieres escuchar de otra manera?</h2>
        <div v-for="a in inbox.audio" :key="a.id" class="rowitem">
          <span>«{{ a.clientId }}» solicita {{ a.trackKey }} de {{ a.start }} a {{ a.end }} s. El audio podría salir del equipo.</span>
          <button @click="decide(a.id,'denied')">Denegar</button><button @click="decide(a.id,'approved')">Autorizar una entrega</button>
        </div>
        <div v-for="s in inbox.scenes" :key="s.id" class="rowitem">
          <strong>{{ s.title }}</strong>
          <span v-if="s.stale">Revisar tras reanálisis</span>
          <template v-else><button @click="open(s)">Abrir</button><button v-if="s.canListen" @click="open(s,true)">Escuchar</button></template>
          <button v-if="!s.saved" @click="save(s.id)">Guardar</button><button v-if="!s.saved" @click="decide(s.id,'discarded')">Descartar</button><span v-else>Guardada</span>
        </div>
        <div class="rowitem"><strong>Una melodía, distintos bajos</strong> Ejemplo local <button class="primary" @click="demo">Experimentar →</button></div>
        <h3>Lectura de la canción</h3>
        <label><input v-model="followStudio" type="checkbox"> Permitir al mentor cambiar la capa durante esta sesión</label>
        <div class="controls">
          <button :aria-pressed="layerSpec==='original'" :disabled="busy" @click="activate('original')">Original</button>
          <button :aria-pressed="!layerSpec" :disabled="busy" @click="activate('')">Con mis correcciones</button>
        </div>
        <p>Activa varias propuestas para combinarlas. Desactívalas para volver atrás. Las mediciones de audio y la armonía detectada conservan su fuente original.</p>
        <div v-for="l in inbox.layers" :key="token(l)" class="rowitem">
          <strong>{{ l.title }} · v{{ l.revision }}</strong>{{ origin[l.origin] }}
          <span v-if="l.stale">Requiere revisión</span>
          <template v-else>
            <button @click="previous=layerSpec;inspect(l)">Comparar</button>
            <button :disabled="busy" :aria-pressed="active.includes(token(l))" @click="activate((active.includes(token(l))?active.filter(k=>k!==token(l)):[...active.filter(k=>k!=='original'),token(l)]).join(','))">{{ active.includes(token(l))?'Desactivar':'Activar' }}</button>
          </template>
        </div>
      </template>
    </dialog>
  </Teleport>
</template>

<style scoped>
.launch{display:inline-flex;align-items:center;gap:var(--space-1);white-space:nowrap;max-width:23vw;overflow:hidden;color:var(--accent);border:0;border-radius:var(--radius-m);background:none;font-weight:650;cursor:pointer;padding:4px 6px}
.launch:hover{background:var(--raised)}
.launch .layer{overflow:hidden;text-overflow:ellipsis;font-weight:500;color:var(--text-2)}
.badge{min-width:18px;padding:0 5px;border-radius:9px;background:var(--accent);color:var(--on-accent);font-size:var(--text-micro);line-height:18px;text-align:center}
.close{margin-left:auto}
dialog{width:min(920px,94vw);max-height:94vh;overflow:auto;background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:var(--radius-l);padding:0 24px 24px;font:inherit;overflow-wrap:anywhere}
dialog::backdrop{background:color-mix(in srgb,var(--ws) 60%,transparent)}
.studio-header{position:sticky;top:0;background:var(--surface);z-index:2;padding:14px 0;border-bottom:1px solid var(--border)}
h2,h3{line-height:1.3;font-weight:620;letter-spacing:normal;margin:22px 0 12px}h2{font-size:24px}h3{font-size:18px}
dialog :deep(.controls),.rowitem{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.rowitem,.pair{padding:14px 0;border-bottom:1px solid var(--border)}.rowitem strong{margin-right:auto}
dialog :deep(button){border:1px solid var(--border);border-radius:var(--radius-m);cursor:pointer;background:var(--surface);color:var(--text);padding:7px 12px;font:inherit}
dialog :deep(button:hover),dialog :deep(button[aria-pressed=true]),dialog :deep(.primary){border-color:var(--accent);background:color-mix(in srgb,var(--accent) 17%,var(--surface))}
p{color:var(--text-2);margin:12px 0}label{display:block;margin:10px 0}details{margin:12px 0}
.pair,.rolls{display:flex;gap:12px}.pair span,.rolls svg{flex:1;min-width:0}
.rolls{margin-top:16px;background:color-mix(in srgb,var(--text) 5%,transparent)}.rolls svg{height:150px}.overlay{display:grid}.overlay svg{grid-area:1/1;width:100%}
@media(max-height:780px){h2{font-size:21px;margin:12px 0}.studio-header{padding:8px 0}dialog{padding-bottom:10px}}
</style>
