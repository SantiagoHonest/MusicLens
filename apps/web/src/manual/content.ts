/**
 * Structure of the integrated manual (/manual): sections, entries, relations, tools and screenshots.
 * Texts live in i18n/manual.ts under the same ids. Bump MANUAL_VERSION when the structure changes.
 */
import {
  Bot, BookOpen, Cable, ChartLine, FileAudio, FlaskConical, GraduationCap, Headphones, Keyboard, Languages,
  LayoutDashboard, LifeBuoy,
} from '@lucide/vue'
import type { ManualEntry, ManualSection, Shortcut } from './types'

export const MANUAL_VERSION = '1'

const CHART_FIELDS = ['phenomenon', 'axes', 'use', 'interpret', 'lookFor', 'dontConclude', 'listen'] as const

function guide(id: string, extra: Partial<ManualEntry> = {}): ManualEntry {
  return { id: `guide.${id}`, kind: 'guide', fields: ['body', 'steps'], ...extra }
}

function control(id: string, keys: string[] = [], extra: Partial<ManualEntry> = {}): ManualEntry {
  return { id: `control.${id}`, kind: 'control', fields: ['does', 'gesture'], keys, ...extra }
}

function chart(visualization: string, workspace: string | null, extra: Partial<ManualEntry> = {}): ManualEntry {
  return {
    id: `chart.${visualization}`, kind: 'chart', fields: CHART_FIELDS, visualization,
    ...(workspace ? { workspace } : {}), ...extra,
  }
}

function faq(id: string): ManualEntry {
  return { id: `faq.${id}`, kind: 'faq', fields: ['answer'] }
}

export const SECTIONS: readonly ManualSection[] = [
  {
    id: 'start', icon: BookOpen, kind: 'entries',
    entries: [guide('what'), guide('uses', { related: ['guide.tour', 'guide.companion', 'guide.mcp'] }), guide('install'),
      guide('models'), guide('privacy')],
  },
  {
    id: 'audio', icon: FileAudio, kind: 'entries',
    entries: [guide('import', { shot: 'library' }), guide('analysis'), guide('open', { shot: 'workspace' }),
      guide('next', { related: ['guide.tour', 'chart.insights', 'guide.companion'] }), guide('save', { related: ['guide.notebook'] })],
  },
  {
    id: 'synthmate', icon: Cable, kind: 'entries',
    entries: [guide('native', { synthmate: true }), guide('pair', { synthmate: true, shot: 'settings-connect' }),
      guide('live', { synthmate: true }), guide('native-experiments', { synthmate: true, related: ['guide.experiments'] })],
  },
  {
    id: 'workspace', icon: LayoutDashboard, kind: 'entries',
    entries: [
      control('transport', ['Espacio', 'Inicio']), control('loop', ['L']), control('rate'), control('source', ['1', '2', '3']),
      control('cues', [], { related: ['guide.companion'] }), control('selection', ['Esc']), control('zoom', ['+', '−', '0']),
      control('sections'), control('chords'), control('track'), control('functions'), control('rail'), control('inspector'),
      control('context-menu', ['Clic derecho', '⇧F10'], { shot: 'context-menu' }), control('help-mode', ['?', 'F1'], { shot: 'help-mode' }),
      control('history', ['⌘Z', '⇧⌘Z'], { related: ['guide.corrections'] }),
    ],
  },
  {
    id: 'charts', icon: ChartLine, kind: 'entries',
    entries: [
      chart('insights', 'discover', { shot: 'insights', related: ['guide.notebook'] }),
      chart('composition-story', 'story', { shot: 'story' }),
      chart('relationships', 'relationships', { shot: 'relationships' }),
      chart('x-ray', 'overview', { shot: 'x-ray' }),
      chart('exploded', 'anatomy'),
      chart('weave', 'layers', { shot: 'weave' }),
      chart('harmony', 'harmony', { shot: 'harmony' }),
      chart('voice-flow', 'voices'),
      chart('rhythm', 'rhythm', { shot: 'rhythm' }),
      chart('motif-dna', 'motifs'),
      chart('sound-lab', 'sound', { shot: 'sound' }),
      chart('frequency-habitat', 'sound'),
      chart('evolution', 'compare'),
      chart('transition', 'energy'),
      chart('energy', 'energy'),
      chart('negative-space', 'arrangement'),
      chart('piano-roll', 'notes'),
      chart('composition-blueprint', 'live', { synthmate: true }),
      chart('layer-ecology', 'live-learning', { synthmate: true }),
      chart('loop-evolution', 'live-performance', { synthmate: true }),
      chart('scene-architecture', 'live-scenes', { synthmate: true }),
      chart('synth-anatomy', 'live-sound', { synthmate: true }),
      chart('composition-history', 'live-learning', { synthmate: true }),
      chart('reference-bridge', null, { synthmate: true }),
    ],
  },
  {
    id: 'learn', icon: GraduationCap, kind: 'entries',
    entries: [guide('tour', { shot: 'tour' }), guide('step'), guide('recognition'), guide('short'), guide('paths'),
      guide('notebook', { related: ['chart.insights'] })],
  },
  {
    id: 'listen', icon: Headphones, kind: 'entries',
    entries: [guide('companion', { shot: 'companion' }), guide('styles'), guide('flow-focus', { shot: 'companion-focus' }),
      guide('continue'), guide('narration')],
  },
  {
    id: 'mentor', icon: Bot, kind: 'entries',
    entries: [guide('mentor-role'), guide('mcp'), guide('ollama'), guide('prompts'), guide('playback')],
  },
  {
    id: 'tools', icon: FlaskConical, kind: 'entries',
    entries: [guide('experiments'), guide('corrections'), guide('compare'), guide('reference'), guide('export')],
  },
  { id: 'shortcuts', icon: Keyboard, kind: 'shortcuts', entries: [] },
  { id: 'glossary', icon: Languages, kind: 'glossary', entries: [] },
  {
    id: 'faq', icon: LifeBuoy, kind: 'entries',
    entries: ['models-missing', 'no-stems', 'wrong-chords', 'no-sound', 'mentor-offline', 'synthmate-offline', 'slow'].map(faq),
  },
]

export const SHORTCUTS: readonly Shortcut[] = [
  { id: 'play', keys: ['Espacio'], scope: 'workspace' },
  { id: 'loop', keys: ['L'], scope: 'workspace' },
  { id: 'clear', keys: ['Esc'], scope: 'workspace' },
  { id: 'zoom', keys: ['+', '−', '0'], scope: 'workspace' },
  { id: 'nudge', keys: ['←', '→'], scope: 'workspace' },
  { id: 'nudgeBar', keys: ['⇧←', '⇧→'], scope: 'workspace' },
  { id: 'home', keys: ['Inicio'], scope: 'workspace' },
  { id: 'views', keys: ['1', '2', '3'], scope: 'workspace' },
  { id: 'undo', keys: ['⌘Z', '⇧⌘Z'], scope: 'workspace' },
  { id: 'help', keys: ['?'], scope: 'global' },
  { id: 'helpFocused', keys: ['F1'], scope: 'global' },
  { id: 'menu', keys: ['⇧F10'], scope: 'global' },
  { id: 'nativeMenu', keys: ['⇧ + clic derecho'], scope: 'global' },
  { id: 'noteAdd', keys: ['Doble clic'], scope: 'piano' },
  { id: 'noteDelete', keys: ['Supr'], scope: 'piano' },
  { id: 'notePitch', keys: ['↑', '↓'], scope: 'piano' },
]

export const GLOSSARY: readonly string[] = [
  'bar', 'beat', 'tempo', 'subdivision', 'syncopation', 'section', 'chord', 'inversion', 'degree', 'cadence', 'key',
  'modulation', 'pedal', 'motif', 'variation', 'texture', 'layer', 'stem', 'register', 'contrary-motion', 'parallels',
  'timbre', 'centroid', 'envelope', 'masking', 'dynamic-range', 'transcription', 'provenance', 'confidence',
  'recontextualization', 'mcp',
]

export const ENTRIES: ReadonlyMap<string, { entry: ManualEntry; section: ManualSection }> = new Map(
  SECTIONS.flatMap((section) => section.entries.map((entry) => [entry.id, { entry, section }] as const)),
)

export function findEntry(id: string): ManualEntry | null {
  return ENTRIES.get(id)?.entry ?? null
}

/** Help topic of a rail button: the chart its workspace shows first, or the rail itself. */
export function helpForWorkspace(workspaceId: string): string {
  for (const { entry } of ENTRIES.values()) if (entry.workspace === workspaceId) return entry.id
  return 'control.rail'
}
