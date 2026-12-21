<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { EmbedSource } from '@/utils/embed'

defineProps<{ embed: EmbedSource }>()

const { t } = useI18n()
</script>

<template>
  <!-- Third-party player, loaded only after the user pastes a link from a known provider. -->
  <iframe
    class="player"
    :class="{ wide: embed.height === null }"
    :style="embed.height ? { height: `${embed.height}px` } : undefined"
    :src="embed.url"
    :title="t('record.embeddedTitle')"
    allow="autoplay; encrypted-media; fullscreen"
    sandbox="allow-scripts allow-same-origin allow-presentation"
    referrerpolicy="no-referrer"
    data-testid="embedded-source"
  />
</template>

<style scoped lang="scss">
.player {
  width: 100%;
  margin-bottom: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--panel);

  &.wide {
    aspect-ratio: 16 / 9;
  }
}
</style>
