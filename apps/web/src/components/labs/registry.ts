/**
 * Visualization registry (frontend half): catalog id → lab component. The catalog itself (titles, modes, params,
 * actions) comes from the API (GET /studio/catalog), so the mentor and the UI share one source of truth.
 */
import { defineAsyncComponent, type Component } from 'vue'

export const LAB_COMPONENTS: Record<string, Component> = {
  'x-ray': defineAsyncComponent(() => import('./XRayLab.vue')),
  exploded: defineAsyncComponent(() => import('./ExplodedLab.vue')),
  weave: defineAsyncComponent(() => import('./WeaveLab.vue')),
  harmony: defineAsyncComponent(() => import('./HarmonyLab.vue')),
  'voice-flow': defineAsyncComponent(() => import('./VoiceFlowLab.vue')),
  rhythm: defineAsyncComponent(() => import('./RhythmLab.vue')),
  'motif-dna': defineAsyncComponent(() => import('./MotifLab.vue')),
  'sound-lab': defineAsyncComponent(() => import('./SoundLab.vue')),
  'frequency-habitat': defineAsyncComponent(() => import('./HabitatLab.vue')),
  evolution: defineAsyncComponent(() => import('./EvolutionLab.vue')),
  transition: defineAsyncComponent(() => import('./TransitionLab.vue')),
  energy: defineAsyncComponent(() => import('./EnergyLab.vue')),
  'negative-space': defineAsyncComponent(() => import('./NegativeSpaceLab.vue')),
  'piano-roll': defineAsyncComponent(() => import('./PianoRollLab.vue')),
}
