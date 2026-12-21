<script setup lang="ts">
import { BookOpen, Wrench, X } from '@lucide/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { findEntry } from '@/manual/content'
import { hasTool, openTool } from '@/manual/tools'
import { useHelpStore } from '@/stores/help'
import { useSongStore } from '@/stores/song'

const help = useHelpStore()
const song = useSongStore()
const router = useRouter()
const { t } = useI18n()

const WIDTH = 300

const entry = computed(() => (help.topic ? findEntry(help.topic.id) : null))
const base = computed(() => (entry.value ? `manual.entries.${entry.value.id}` : ''))
const detail = computed(() => {
  const value = entry.value
  if (!value) return ''
  const field = value.kind === 'chart' ? 'interpret' : value.kind === 'control' ? 'gesture' : value.kind === 'faq' ? 'answer' : 'body'
  return t(`${base.value}.${field}`)
})
const canOpenTool = computed(() => Boolean(entry.value && hasTool(entry.value) && song.id))
const position = computed(() => {
  const origin = help.topic?.origin ?? { x: 0, y: 0 }
  return {
    left: `${Math.max(8, Math.min(origin.x, window.innerWidth - WIDTH - 8))}px`,
    top: `${Math.max(8, Math.min(origin.y + 12, window.innerHeight - 220))}px`,
  }
})

function openManual(): void {
  const id = entry.value?.id
  help.hideTopic()
  help.toggleHelpMode(false)
  void router.push({ path: '/manual', query: song.id ? { project: song.id } : {}, hash: id ? `#${id}` : '' })
}

function useTool(): void {
  if (entry.value) openTool(entry.value)
  help.hideTopic()
}
</script>

<template>
  <aside v-if="entry" class="help-popover" role="dialog" :aria-label="t(`${base}.title`)" :style="position" data-testid="help-popover">
    <header>
      <strong>{{ t(`${base}.title`) }}</strong>
      <button v-if="help.topic?.pinned" class="btn quiet small icon" :aria-label="t('manual.help.close')" @click="help.hideTopic()"><X :size="14" /></button>
    </header>
    <p class="short">{{ t(`${base}.short`) }}</p>
    <p class="meta">{{ detail }}</p>
    <p v-if="entry.keys?.length" class="keys"><kbd v-for="key in entry.keys" :key="key">{{ key }}</kbd></p>
    <footer>
      <button class="btn small" @click="openManual"><BookOpen :size="13" aria-hidden="true" />{{ t('manual.help.openManual') }}</button>
      <button v-if="canOpenTool" class="btn quiet small" @click="useTool"><Wrench :size="13" aria-hidden="true" />{{ t('manual.openTool') }}</button>
    </footer>
  </aside>
</template>

<style scoped lang="scss">
.help-popover {
  position: fixed;
  z-index: 9001;
  display: grid;
  gap: var(--space-2);
  width: 300px;
  padding: var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-m);
  background: var(--raised);
  box-shadow: var(--shadow);
  font-size: var(--text-small);
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}

p {
  margin: 0;
}

.short {
  color: var(--text);
}

.keys {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}

kbd {
  padding: 0 var(--space-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  font-family: var(--font-mono);
  font-size: var(--text-micro);
}

footer {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
</style>
