/**
 * Contextual listening on top of the one audio engine: hear an element, an appearance, a region or a comparison
 * without touching the mixer. Every focused listening saves the context first (exploration snapshot), so the
 * transport can offer «Volver al contexto anterior».
 *
 * Sources are never faked: an element without isolated audio offers its MIDI reconstruction (labelled as such) or
 * only the mix. `options()` says which ones exist and why the others do not.
 */
import { useI18n } from 'vue-i18n'
import type { MusicalElement, Span } from '@/composition/types'
import { useExplorationStore } from '@/stores/exploration'
import { useListeningStore } from '@/stores/listening'
import { usePlayerStore } from '@/stores/player'
import { useSongStore } from '@/stores/song'
import type { ListenStep } from '@/studio/types'

export type FocusSource = 'context' | 'isolated' | 'reconstruction'

export interface SourceOption {
  source: FocusSource
  available: boolean
  /** Why it is not available, or what exactly will sound. */
  detail: string
}

const MIN_SPAN = 2

export function usePlaybackFocus() {
  const player = usePlayerStore()
  const song = useSongStore()
  const exploration = useExplorationStore()
  const listening = useListeningStore()
  const { t } = useI18n()

  function hasNotes(key: string | null): boolean {
    return Boolean(key && song.notes.get(key)?.length)
  }

  function options(elements: MusicalElement[]): SourceOption[] {
    const audio = elements.every((e) => e.audioKey)
    const notes = elements.every((e) => hasNotes(e.notesKey))
    const kinds = [...new Set(elements.map((e) => e.audioKind))]
    return [
      { source: 'context', available: true, detail: t('focus.detail.context') },
      {
        source: 'isolated', available: audio && player.canUseStems,
        detail: audio ? t(`focus.detail.${kinds.length === 1 && kinds[0] === 'native' ? 'native' : 'stem'}`) : t('focus.unavailable.isolated'),
      },
      { source: 'reconstruction', available: notes, detail: notes ? t('focus.detail.reconstruction') : t('focus.unavailable.reconstruction') },
    ]
  }

  /** The best way to hear these elements on their own: real audio first, then the reconstruction, then the mix. */
  function bestSource(elements: MusicalElement[]): FocusSource {
    const available = options(elements).filter((o) => o.available).map((o) => o.source)
    return available.includes('isolated') ? 'isolated' : available.includes('reconstruction') ? 'reconstruction' : 'context'
  }

  function widen(span: Span): Span {
    if (span.end - span.start >= MIN_SPAN) return span
    const middle = (span.start + span.end) / 2
    return { start: Math.max(0, middle - MIN_SPAN / 2), end: Math.min(song.duration, middle + MIN_SPAN / 2) }
  }

  function applySource(source: FocusSource, elements: MusicalElement[]): void {
    player.setFilter(null)
    player.muted = new Set()
    if (source === 'isolated') {
      player.listening = 'stems'
      player.soloKeys(elements.map((e) => e.audioKey!).filter(Boolean))
    } else if (source === 'reconstruction') {
      player.listening = 'midi'
      player.soloKeys(elements.map((e) => e.notesKey!).filter(Boolean))
    } else {
      player.listening = 'original'
      player.soloKeys([])
    }
  }

  /** Play a span with the chosen source, once or in a loop. Selecting never calls this: only a listen button does. */
  async function listen(span: Span, options_: { elements?: MusicalElement[]; source?: FocusSource; loop?: boolean; label: string }): Promise<void> {
    const elements = options_.elements ?? []
    const source = options_.source ?? (elements.length ? bestSource(elements) : 'context')
    const target = widen(span)
    listening.cancel()
    exploration.begin(options_.label, 'listen')
    applySource(source, elements)
    await player.setLoop(target)
    if (Boolean(options_.loop) !== player.loopEnabled) await player.toggleLoop()
    exploration.onceUntil = options_.loop ? null : target.end
    await player.play(target.start)
  }

  /** A then B (each once), through the guided-listening sequence so a pause cancels it cleanly. */
  async function compare(a: Span, b: Span, labels: [string, string], elements: MusicalElement[] = []): Promise<void> {
    const source = elements.length ? bestSource(elements) : 'context'
    const solo = source === 'isolated' ? elements.map((e) => e.audioKey!) : source === 'reconstruction' ? elements.map((e) => e.notesKey!) : []
    const step = (span: Span, label: string): ListenStep => ({
      label, region: widen(span), source: source === 'isolated' ? 'stems' : source === 'reconstruction' ? 'midi' : 'original',
      solo, mute: [], repeat: 1, rate: 1,
    })
    exploration.begin(`${labels[0]} → ${labels[1]}`, 'listen')
    listening.prepare([step(a, labels[0]), step(b, labels[1])], `${labels[0]} → ${labels[1]}`)
    await listening.start()
  }

  return { options, bestSource, listen, compare }
}
