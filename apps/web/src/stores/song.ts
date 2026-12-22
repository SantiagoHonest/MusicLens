/** Everything about the open song: analysis results, notes and corrections. */
import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'
import { api, layerSpec } from '@/api/client'
import type {
  Annotation, BeatMap, Chord, CorrectionState, Harmony, Manifest, Motif, Note, Peaks, Project, Section,
  SongEvent, Track,
} from '@/api/types'

export const useSongStore = defineStore('song', () => {
  const project = ref<Project | null>(null)
  const tracks = ref<Track[]>([])
  const beatMap = shallowRef<BeatMap | null>(null)
  const harmony = shallowRef<Harmony | null>(null)
  const sections = ref<Section[]>([])
  const events = ref<SongEvent[]>([])
  const motifs = ref<Motif[]>([])
  const manifest = shallowRef<Manifest | null>(null)
  const annotations = ref<Annotation[]>([])
  const questions = ref<string[]>([])
  const notes = shallowRef(new Map<string, Note[]>())
  const peaks = shallowRef(new Map<string, Peaks>())
  const history = ref<CorrectionState>({ active: 0, canUndo: false, canRedo: false })
  const loadedRun = ref<string | null>(null)
  const error = ref<string | null>(null)

  const id = computed(() => project.value?.id ?? '')
  const duration = computed(() => project.value?.duration ?? 0)
  const beats = computed(() => beatMap.value?.beats ?? [])
  const hasBars = computed(() => Boolean(beatMap.value?.meterRegions.length))
  const chords = computed<Chord[]>(() => harmony.value?.chords ?? [])
  const original = computed(() => tracks.value.find((t) => t.key === 'original') ?? null)
  const stems = computed(() => tracks.value.filter((t) => t.hasAudio && t.key !== 'original'))
  const layers = computed(() => tracks.value.filter((t) => t.key !== 'original'))
  const isSynthetic = computed(() => project.value?.sourceType === 'midi')

  function audioUrl(trackKey: string, rate = 1): string {
    const query = rate === 1 ? '' : `?rate=${rate}`
    return `/api/v1/projects/${id.value}/audio/${encodeURIComponent(trackKey)}${query}`
  }

  async function open(projectId: string): Promise<void> {
    if (project.value?.id !== projectId) reset()
    error.value = null
    project.value = await api.get<Project>(`/projects/${projectId}`)
    void api.post(`/projects/${projectId}/open`)
    await refresh()
  }

  function reset(): void {
    layerSpec.value = ''
    project.value = null
    tracks.value = []
    beatMap.value = harmony.value = manifest.value = null
    sections.value = events.value = motifs.value = annotations.value = questions.value = []
    notes.value = new Map()
    peaks.value = new Map()
    loadedRun.value = null
  }

  /** Reload results, for example when a stage finishes or after a correction. */
  let refreshId = 0
  async function refresh(): Promise<void> {
    const request = ++refreshId
    const base = `/projects/${id.value}`
    const next = await api.get<Project>(base)
    if (request !== refreshId || next.id !== id.value) return
    if (next.activeRunId !== loadedRun.value) layerSpec.value = ''
    project.value = next
    const [loadedTracks, loadedBeats, loadedHarmony, loadedSections, loadedEvents, loadedMotifs, loadedManifest, loadedHistory] =
      await Promise.all([
        api.get<Track[]>(`${base}/tracks`), api.get<BeatMap>(`${base}/beats`), api.get<Harmony>(`${base}/chords`),
        api.get<Section[]>(`${base}/sections`), api.get<SongEvent[]>(`${base}/events`), api.get<Motif[]>(`${base}/motifs`),
        api.get<Manifest>(`${base}/manifest`), api.get<CorrectionState>(`${base}/corrections`),
      ])
    if (request !== refreshId || next.id !== id.value) return
    tracks.value = loadedTracks
    beatMap.value = loadedBeats
    harmony.value = loadedHarmony
    sections.value = loadedSections
    events.value = loadedEvents
    motifs.value = loadedMotifs
    manifest.value = loadedManifest
    history.value = loadedHistory
    // A run keeps its id from the first stage to the last. Publish it only with final data.
    const run = loadedManifest.run
    loadedRun.value = run && run.id === next.activeRunId && ['succeeded', 'partial'].includes(run.status)
      && ['succeeded', 'partial'].includes(next.analysisStatus) ? run.id : null
    await Promise.all([loadNotes(), loadPeaks(), loadAnnotations(), loadQuestions()])
  }

  async function loadNotes(): Promise<void> {
    const withNotes = tracks.value.filter((t) => t.activeSource || t.corrected || (layerSpec.value && t.key !== 'original'))
    const entries = await Promise.all(
      withNotes.map(async (t) => [t.key, await api.get<Note[]>(`/projects/${id.value}/notes`, { track: t.key })] as const),
    )
    notes.value = new Map(entries)
  }

  async function loadPeaks(): Promise<void> {
    const next = new Map(peaks.value)
    await Promise.all(
      tracks.value.filter((t) => t.hasAudio && !next.has(t.key)).map(async (t) => {
        try {
          next.set(t.key, await api.get<Peaks>(`/projects/${id.value}/peaks/${encodeURIComponent(t.key)}`))
        } catch {
          // Waveforms appear when their stage has written them; the next refresh tries again.
        }
      }),
    )
    peaks.value = next
  }

  async function loadAnnotations(): Promise<void> {
    annotations.value = await api.get<Annotation[]>('/annotations', { projectId: id.value })
  }

  async function loadQuestions(): Promise<void> {
    questions.value = await api.get<string[]>(`/projects/${id.value}/questions`)
  }

  // --- Corrections --------------------------------------------------------------------

  async function correct(kind: string, payload: Record<string, unknown>): Promise<void> {
    if (layerSpec.value) {
      layerSpec.value = ''
      await refresh()
      throw new Error('Vuelves a tus correcciones. Comprueba el material antes de editarlo.')
    }
    history.value = await api.post<CorrectionState>(`/projects/${id.value}/corrections`, { kind, payload })
    await refreshAfterCorrection(kind)
  }

  async function moveHistory(direction: 'undo' | 'redo'): Promise<void> {
    layerSpec.value = ''
    history.value = await api.post<CorrectionState>(`/projects/${id.value}/corrections/${direction}`)
    await refresh()
  }

  async function refreshAfterCorrection(kind: string): Promise<void> {
    const base = `/projects/${id.value}`
    if (kind.startsWith('note.')) await loadNotes()
    else if (kind.startsWith('chord.')) harmony.value = await api.get<Harmony>(`${base}/chords`)
    else if (kind.startsWith('section.')) sections.value = await api.get<Section[]>(`${base}/sections`)
    else if (kind.startsWith('beat.')) beatMap.value = await api.get<BeatMap>(`${base}/beats`)
    else await refresh()
  }

  function setTrackSource(trackKey: string, activeSource: string): Promise<void> {
    return correct('track.update', { trackKey, activeSource })
  }

  // --- Annotations --------------------------------------------------------------------

  async function addAnnotation(start: number, end: number | null, body: string, trackKey: string | null): Promise<void> {
    await api.post('/annotations', { projectId: id.value, start, end, body, trackKey })
    await loadAnnotations()
  }

  async function editAnnotation(annotationId: string, body: string): Promise<void> {
    await api.patch(`/annotations/${annotationId}`, { body })
    await loadAnnotations()
  }

  async function removeAnnotation(annotationId: string): Promise<void> {
    await api.remove(`/annotations/${annotationId}`)
    await loadAnnotations()
  }

  return {
    project, tracks, beatMap, harmony, sections, events, motifs, manifest, annotations, questions, notes, peaks,
    history, loadedRun, error, id, duration, beats, hasBars, chords, original, stems, layers, isSynthetic,
    audioUrl, open, reset, refresh, loadNotes, loadPeaks, correct, moveHistory, setTrackSource, addAnnotation,
    editAnnotation, removeAnnotation,
  }
})
