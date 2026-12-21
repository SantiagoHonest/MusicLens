/**
 * The musical actions every context menu offers when they make sense: «¿Qué es esto?», listen, isolate, compare,
 * investigate, ask the mentor and save a finding. Each one runs through the existing stores, so sound only starts
 * because the user chose an action, and every scene opened here has its «Volver».
 */
import { Bot, CircleHelp, Crosshair, Ear, GitCompare, Headphones, Save } from '@lucide/vue'
import { Notify } from 'quasar'
import { i18n } from '@/i18n'
import { findEntry } from '@/manual/content'
import { useHelpStore } from '@/stores/help'
import { useInsightsStore } from '@/stores/insights'
import { useLibraryStore } from '@/stores/library'
import { useListeningStore } from '@/stores/listening'
import { useNotebookStore } from '@/stores/notebook'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import { useStudioStore } from '@/stores/studio'
import { useWorkspaceStore } from '@/stores/workspace'
import { insightScene } from '@/studio/insightScene'
import { applyScene } from '@/studio/orchestrator'
import type { Range, Track } from '@/api/types'
import { formatRange } from '@/utils/time'
import { registerContextAction, type Availability } from './actions'
import { regionOf, type MusicalContext } from './context'

const t = (key: string, values: Record<string, unknown> = {}) => i18n.global.t(key, values)

// --- What the context points at ---------------------------------------------------------------------------------

function trackOf(context: MusicalContext): Track | null {
  return context.trackKey ? useSongStore().tracks.find((track) => track.key === context.trackKey) ?? null : null
}

function insightOf(context: MusicalContext) {
  return context.insightId ? useInsightsStore().byId(context.insightId) ?? null : null
}

/** The region an action works on: the declared one, the insight's, or the selection. */
function regionFor(context: MusicalContext): Range | null {
  const insight = insightOf(context)
  return regionOf(context) ?? (insight ? { start: insight.start, end: insight.end } : null) ?? useWorkspaceStore().selection
}

function describe(context: MusicalContext): string {
  const region = regionFor(context)
  return context.label ?? trackOf(context)?.label ?? (region ? formatRange(region) : '')
}

function needsProject(): Availability {
  return useSongStore().id ? true : 'manual.help.reasons.noProject'
}

/** A track can be isolated when some source has it on its own: a stem or transcribed notes. */
function canIsolate(track: Track): boolean {
  return track.key !== 'original' && (track.hasAudio || Boolean(useSongStore().notes.get(track.key)?.length))
}

function isolatedAlone(track: Track): boolean {
  const player = usePlayerStore()
  return player.soloed.size === 1 && player.soloed.has(track.key)
}

// --- Actions ----------------------------------------------------------------------------------------------------

async function listen(context: MusicalContext): Promise<void> {
  const region = regionFor(context)
  const track = trackOf(context)
  const listening = useListeningStore()
  const solo = track && canIsolate(track) ? [track.key] : undefined
  listening.prepare([{ label: describe(context), region, solo }], describe(context))
  await listening.start()
}

async function compare(context: MusicalContext): Promise<void> {
  const region = regionFor(context)
  const track = trackOf(context)
  if (!region) return
  if (track && canIsolate(track)) {
    // A layer against the mix it lives in: mix → layer → mix.
    const listening = useListeningStore()
    const label = describe(context)
    listening.prepare([{ label, region }, { label, region, solo: [track.key] }, { label, region }], label)
    await listening.start()
    return
  }
  const workspace = useWorkspaceStore()
  if (!workspace.compareA || workspace.compareB) {
    workspace.compareA = region
    workspace.compareB = null
    Notify.create({ message: t('manual.help.compareA'), timeout: 3000 })
    return
  }
  workspace.compareB = region
  workspace.detailTab = 'compare'
}

async function investigate(context: MusicalContext): Promise<void> {
  const song = useSongStore()
  const insight = insightOf(context)
  if (insight) {
    await applyScene(insightScene(song.id, insight))
    return
  }
  const region = regionFor(context)
  const track = trackOf(context)
  const keys = track ? [track.key] : []
  await applyScene({
    projectId: song.id, title: describe(context), region,
    panes: track ? [{ visualization: 'weave', mode: null }] : [{ visualization: 'insights', mode: null }, { visualization: 'x-ray', mode: null }],
    split: track ? 'single' : 'horizontal',
    selection: keys.length ? { trackKeys: keys } : undefined,
    highlights: region ? [{ ...region, trackKeys: keys, label: describe(context), tone: 'focus' }] : [],
    dimOthers: keys.length > 0,
  })
}

function mentorQuestion(context: MusicalContext): string {
  const insight = insightOf(context)
  if (insight) return `${t('manual.help.askInsight')}«${insight.title}» (${formatRange(insight)}).`
  const track = trackOf(context)
  const region = regionFor(context)
  const where = region ? ` (${formatRange(region)})` : ''
  if (track) return `${t('manual.help.askTrack')}«${track.label}»${where}?`
  if (region) return `${t('manual.help.askRegion')}${context.label ? `«${context.label}» ` : ''}${formatRange(region)}?`
  const entry = context.help ? findEntry(context.help) : null
  return `${t('manual.help.askTopic')}${entry ? `«${t(`manual.entries.${entry.id}.title`)}»` : ''}`
}

function askMentor(context: MusicalContext): void {
  useHelpStore().mentorDraft = mentorQuestion(context)
  useStudioStore().inspectorTab = 'mentor'
}

async function saveFinding(context: MusicalContext): Promise<void> {
  const song = useSongStore()
  const insight = insightOf(context)
  if (insight) await useInsightsStore().save(insight.id)
  else {
    const region = regionFor(context)
    if (!region) return
    const track = trackOf(context)
    await useNotebookStore().add(song.id, {
      title: context.label ?? `${t('manual.help.findingTitle')}${formatRange(region)}`, kind: 'interpretation', start: region.start,
      end: region.end, elements: track ? [track.key] : [], body: '',
    })
  }
  Notify.create({ type: 'positive', message: t('manual.help.saved'), timeout: 2000 })
}

// --- Registration -------------------------------------------------------------------------------------------------

export function registerBuiltinActions(): void {
  registerContextAction({
    id: 'what-is', icon: CircleHelp, order: 0, label: () => 'manual.help.actions.whatIs',
    applies: (context) => Boolean(context.help && findEntry(context.help)),
    run: (context, origin) => useHelpStore().showTopic(context.help!, origin),
  })
  registerContextAction({
    id: 'listen', icon: Headphones, order: 10, label: () => 'manual.help.actions.listen',
    applies: (context) => Boolean(regionFor(context) || context.insightId),
    available: () => needsProject(),
    run: listen,
  })
  registerContextAction({
    id: 'isolate', icon: Ear, order: 20,
    label: (context) => { const track = trackOf(context); return track && isolatedAlone(track) ? 'manual.help.actions.unisolate' : 'manual.help.actions.isolate' },
    applies: (context) => Boolean(trackOf(context)),
    available: (context) => (canIsolate(trackOf(context)!) ? true : 'manual.help.reasons.noIsolation'),
    run: (context) => usePlayerStore().toggleSolo(trackOf(context)!, true),
  })
  registerContextAction({
    id: 'compare', icon: GitCompare, order: 30,
    label: (context) => { const track = trackOf(context); return track && canIsolate(track) ? 'manual.help.actions.compareMix' : 'manual.help.actions.compare' },
    applies: (context) => Boolean(regionFor(context)),
    available: () => needsProject(),
    run: compare,
  })
  registerContextAction({
    id: 'investigate', icon: Crosshair, order: 40, label: () => 'manual.help.actions.investigate',
    applies: (context) => Boolean(context.insightId || context.trackKey || regionOf(context)),
    available: () => needsProject(),
    run: investigate,
  })
  registerContextAction({
    id: 'ask-mentor', icon: Bot, order: 50, label: () => 'manual.help.actions.askMentor',
    applies: () => Boolean(useSongStore().id),
    available: () => (useLibraryStore().preferences.mentorEnabled === false ? 'manual.help.reasons.mentorOff' : true),
    run: askMentor,
  })
  registerContextAction({
    id: 'save-finding', icon: Save, order: 60, label: () => 'manual.help.actions.saveFinding',
    applies: (context) => Boolean(context.insightId || regionOf(context)),
    available: () => needsProject(),
    run: saveFinding,
  })
}
