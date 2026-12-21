<script setup lang="ts">
/** Where a value comes from: configured or played in SynthMate (facts), measured, or estimated by MusicLens. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ provenance: string | null | undefined }>()
const { t, te } = useI18n()

// Reuse the evidence badge styles: facts solid, estimates dashed, interpretations dotted.
const STYLE: Record<string, string> = {
  'native-configured': 'fact', 'native-performed': 'fact', 'native-rendered': 'measurement',
  'audio-measured': 'measurement', 'audio-inferred': 'inference', 'symbolic-inferred': 'inference',
  'manual-correction': 'user', 'pedagogical-interpretation': 'interpretation',
}

const known = computed(() => Boolean(props.provenance && te(`connect.provenance.${props.provenance}`)))
const style = computed(() => STYLE[props.provenance ?? ''] ?? 'inference')
</script>

<template>
  <span v-if="known" class="kind" :class="style" :title="t(`connect.provenanceHint.${provenance}`)">{{ t(`connect.provenance.${provenance}`) }}</span>
</template>
