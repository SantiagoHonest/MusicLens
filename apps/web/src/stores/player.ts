/** Transport: one engine, listening mode, mute, solo, levels, loop and speed. */
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { AudioEngine, type LayerContent } from '@/audio/engine'
import type { Note, Range, Track } from '@/api/types'
import type { FilterSpec } from '@/studio/types'
import { mainRole } from '@/utils/music'
import { useSongStore } from './song'

export type Listening = 'original' | 'stems' | 'midi'

export const usePlayerStore = defineStore('player', () => {
  const song = useSongStore()
  const playing = ref(false)
  const position = ref(0)
  const listening = ref<Listening>('original')
  const muted = ref(new Set<string>())
  const soloed = ref(new Set<string>())
  const levels = ref<Record<string, number>>({})
  const master = ref(0.9)
  const loop = ref<Range | null>(null)
  const loopEnabled = ref(false)
  const rate = ref(1)
  const preparingRate = ref(false)
  const metronome = ref(false)
  const error = ref<string | null>(null)
  const filter = ref<FilterSpec | null>(null)
  /** Experiment variants: notes that replace a track's notes while the variant is heard. The song is untouched. */
  const noteOverrides = ref(new Map<string, Note[]>())
  let engine: AudioEngine | null = null
  let frame = 0

  const canUseStems = computed(() => song.stems.length > 0)
  const canUseMidi = computed(() => song.layers.some((t) => song.notes.get(t.key)?.length))
  const canUseMetronome = computed(() => song.beats.length > 0 && Boolean(song.beatMap?.pulse?.clear))

  /** Tracks this listening mode can play; solo and mute then choose among them. */
  function playable(track: Track): boolean {
    if (listening.value === 'original') return track.key === 'original'
    if (listening.value === 'stems') return track.hasAudio && track.key !== 'original'
    return Boolean(song.notes.get(track.key)?.length) && track.key !== 'original'
  }

  function levelOf(track: Track): number {
    if (!playable(track) || muted.value.has(track.key)) return 0
    const soloInMode = song.tracks.some((t) => soloed.value.has(t.key) && playable(t))
    if (soloInMode && !soloed.value.has(track.key)) return 0
    return levels.value[track.key] ?? 0.85
  }

  function ensureEngine(): AudioEngine {
    if (!engine) {
      engine = new AudioEngine(new AudioContext({ sampleRate: 44100, latencyHint: 'interactive' }))
      engine.onEnded = () => {
        playing.value = false
        position.value = 0
      }
      engine.onError = (message) => (error.value = message)
      engine.setFilter(filter.value)
    }
    return engine
  }

  /** Rebuild layers whenever tracks or notes change. */
  function syncLayers(): void {
    const target = ensureEngine()
    target.duration = song.duration
    const contents = new Map<string, LayerContent>()
    for (const track of song.tracks) {
      if (track.hasAudio) contents.set(`audio:${track.key}`, { type: 'audio', url: (r) => song.audioUrl(track.key, r) })
      const notes = noteOverrides.value.get(track.key) ?? song.notes.get(track.key)
      if (notes?.length && track.key !== 'original') {
        contents.set(`notes:${track.key}`, { type: 'notes', notes, role: mainRole(track), isDrum: track.isDrum })
      }
    }
    target.setLayers(contents)
    applyLevels()
  }

  function applyLevels(): void {
    if (!engine) return
    for (const track of song.tracks) {
      const level = levelOf(track)
      engine.setLevel(`audio:${track.key}`, listening.value !== 'midi' ? level : 0)
      engine.setLevel(`notes:${track.key}`, listening.value === 'midi' ? level : 0)
    }
    engine.setMasterLevel(master.value)
    engine.setMetronome(metronome.value && canUseMetronome.value, song.beats)
  }

  function tick(): void {
    if (!engine) return
    position.value = engine.position
    playing.value = engine.isPlaying
    if (playing.value) frame = requestAnimationFrame(tick)
  }

  async function play(from?: number): Promise<void> {
    error.value = null
    const target = ensureEngine()
    await target.play(from ?? position.value)
    playing.value = true
    cancelAnimationFrame(frame)
    frame = requestAnimationFrame(tick)
  }

  function pause(): void {
    engine?.pause()
    playing.value = false
    position.value = engine?.position ?? position.value
  }

  function toggle(): Promise<void> | void {
    return playing.value ? pause() : play()
  }

  function stop(): void {
    pause()
    void seek(0)
  }

  async function seek(time: number): Promise<void> {
    position.value = Math.max(0, Math.min(time, song.duration))
    await engine?.seek(position.value)
  }

  /** Arm or clear the loop. Playback starts only when the user asks. */
  async function setLoop(range: Range | null): Promise<void> {
    loop.value = range
    loopEnabled.value = Boolean(range)
    await engine?.setLoop(range)
  }

  async function toggleLoop(): Promise<void> {
    loopEnabled.value = !loopEnabled.value && Boolean(loop.value)
    await engine?.setLoop(loopEnabled.value ? loop.value : null)
  }

  async function setRate(next: number): Promise<void> {
    preparingRate.value = next !== 1
    try {
      await ensureEngine().setRate(next)
      rate.value = next
    } finally {
      preparingRate.value = false
    }
  }

  function toggleSet(set: Set<string>, key: string): Set<string> {
    const next = new Set(set)
    if (!next.delete(key)) next.add(key)
    return next
  }

  /** Solo on a stem switches to stems; on a MIDI-only track it switches to MIDI. */
  function toggleSolo(track: Track, exclusive = false): void {
    if (!playable(track)) listening.value = track.hasAudio ? (track.key === 'original' ? 'original' : 'stems') : 'midi'
    soloed.value = exclusive ? new Set(soloed.value.has(track.key) && soloed.value.size === 1 ? [] : [track.key]) : toggleSet(soloed.value, track.key)
  }

  function soloKeys(keys: string[]): void {
    const tracks = song.tracks.filter((t) => keys.includes(t.key))
    if (tracks.length && !tracks.some(playable)) listening.value = tracks.some((t) => t.hasAudio) ? 'stems' : 'midi'
    soloed.value = new Set(keys)
  }

  function toggleMute(track: Track): void {
    muted.value = toggleSet(muted.value, track.key)
  }

  function setLevel(track: Track, level: number): void {
    levels.value = { ...levels.value, [track.key]: level }
  }

  function setNoteOverrides(next: Map<string, Note[]>): void {
    noteOverrides.value = next
    if (song.project) syncLayers()
  }

  function setFilter(next: FilterSpec | null): void {
    filter.value = next
    engine?.setFilter(next)
  }

  function resetForSong(): void {
    pause()
    position.value = 0
    listening.value = 'original'
    muted.value = new Set()
    soloed.value = new Set()
    loop.value = null
    loopEnabled.value = false
    if (engine) void engine.setLoop(null)
  }

  async function dispose(): Promise<void> {
    cancelAnimationFrame(frame)
    await engine?.dispose()
    engine = null
    playing.value = false
  }

  watch([listening, muted, soloed, levels, master, metronome], applyLevels)
  watch(() => [song.tracks, song.notes], () => song.project && syncLayers())

  return {
    playing, position, listening, muted, soloed, levels, master, loop, loopEnabled, rate, preparingRate, metronome, error,
    canUseStems, canUseMidi, canUseMetronome, playable, levelOf, play, pause, toggle, stop, seek, setLoop, toggleLoop,
    setRate, toggleSolo, soloKeys, toggleMute, setLevel, syncLayers, resetForSong, dispose, filter, setFilter, noteOverrides, setNoteOverrides,
  }
})
