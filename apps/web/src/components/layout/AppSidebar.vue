<script setup lang="ts">
import { BookOpen, ChevronsLeft, ChevronsRight, CircleHelp, Dumbbell, Library, Moon, RefreshCw, Settings, Sun } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useTheme } from '@/composables/useTheme'
import { useAppUpdateStore } from '@/stores/appUpdate'
import { useHelpStore } from '@/stores/help'
import { useLibraryStore } from '@/stores/library'
import { useWorkspaceStore } from '@/stores/workspace'

defineProps<{ collapsed: boolean }>()
const library = useLibraryStore()
const appUpdate = useAppUpdateStore()
const workspace = useWorkspaceStore()
const help = useHelpStore()
const { choice, resolved } = useTheme()
const { t } = useI18n()

const updateLabel = computed(() => {
  if (appUpdate.updating) return t('app.update.updating')
  if (appUpdate.failed) return t('app.update.failed')
  const base = appUpdate.updateAvailable ? t('app.update.available') : t('app.update.action')
  return `${base}\n${t('app.update.version', { version: appUpdate.version })}`
})

function toggleTheme(): void {
  choice.value = resolved.value === 'dark' ? 'light' : 'dark'
}

onMounted(() => {
  appUpdate.load()
  window.addEventListener('focus', appUpdate.load) // Changes happen while the window is in the background.
})

onBeforeUnmount(() => window.removeEventListener('focus', appUpdate.load))
</script>

<template>
  <nav class="sidebar" :class="{ collapsed }" :aria-label="t('app.name')">
    <div class="brand">
      <svg viewBox="0 0 32 32" width="24" height="24" aria-hidden="true">
        <rect width="32" height="32" rx="7" fill="var(--accent)" />
        <path d="M6 11h9M6 16h20M18 21h8" stroke="var(--bg)" stroke-width="3" stroke-linecap="round" />
      </svg>
      <div v-if="!collapsed">
        <strong>{{ t('app.name') }}</strong>
        <span class="meta">{{ t('app.tagline') }}</span>
      </div>
    </div>

    <RouterLink to="/" class="link" :title="collapsed ? t('app.library') : undefined">
      <Library :size="16" aria-hidden="true" /><span>{{ t('app.library') }}</span>
    </RouterLink>
    <RouterLink to="/exercises" class="link" :title="collapsed ? t('app.exercises') : undefined">
      <Dumbbell :size="16" aria-hidden="true" /><span>{{ t('app.exercises') }}</span>
    </RouterLink>
    <RouterLink to="/manual" class="link" :title="collapsed ? t('app.manual') : undefined" data-testid="nav-manual">
      <BookOpen :size="16" aria-hidden="true" /><span>{{ t('app.manual') }}</span>
    </RouterLink>

    <section v-if="!collapsed && library.recent.length" class="recent">
      <h2 class="label">{{ t('app.recent') }}</h2>
      <RouterLink v-for="project in library.recent" :key="project.id" :to="`/song/${project.id}`" class="link song">
        <span class="music">{{ project.title }}</span>
      </RouterLink>
    </section>

    <div class="bottom">
      <RouterLink to="/settings" class="link" :title="collapsed ? t('app.settings') : undefined">
        <Settings :size="16" aria-hidden="true" /><span>{{ t('app.settings') }}</span>
      </RouterLink>
      <div class="tools">
        <button
          class="btn quiet small icon" :aria-label="t('manual.help.toggle')" :title="t('manual.help.toggle')" :aria-pressed="help.helpMode"
          data-help-toggle data-testid="help-toggle" @click="help.toggleHelpMode()"
        >
          <CircleHelp :size="15" />
        </button>
        <button class="btn quiet small icon" :aria-label="t('app.theme')" :title="t('app.theme')" @click="toggleTheme">
          <Moon v-if="resolved === 'light'" :size="15" /><Sun v-else :size="15" />
        </button>
        <button
          v-if="appUpdate.canUpdate" class="btn quiet small icon update"
          :class="{ pending: appUpdate.updateAvailable, spinning: appUpdate.updating }"
          :aria-label="t('app.update.action')" :title="updateLabel" :disabled="appUpdate.updating"
          @click="appUpdate.update"
        >
          <RefreshCw :size="15" />
        </button>
        <button
          class="btn quiet small icon" :aria-label="collapsed ? t('app.expand') : t('app.collapse')"
          @click="workspace.layout.sidebarCollapsed = !workspace.layout.sidebarCollapsed"
        >
          <ChevronsRight v-if="collapsed" :size="15" /><ChevronsLeft v-else :size="15" />
        </button>
      </div>
      <p v-if="!collapsed" class="meta local">{{ library.connected ? t('app.local') : t('app.offline') }}</p>
    </div>
  </nav>
</template>

<style scoped lang="scss">
.sidebar {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 216px;
  height: 100%;
  padding: 14px 10px;
  border-right: 1px solid var(--border);
  background: var(--panel);

  &.collapsed {
    width: 56px;
    align-items: center;

    .link span {
      display: none;
    }

    .tools {
      flex-direction: column;
    }
  }
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 6px 18px;

  strong {
    display: block;
    font-family: var(--font-music);
    font-size: 17px;
    line-height: 1.1;
  }
}

.link {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 32px;
  padding: 0 10px;
  border-radius: var(--radius-s);
  color: var(--text);
  text-decoration: none;

  &:hover {
    background: color-mix(in srgb, var(--text) 6%, transparent);
  }

  &.router-link-exact-active {
    background: var(--surface);
    font-weight: 600;
    box-shadow: inset 2px 0 0 var(--accent);
  }

  &.song span {
    overflow: hidden;
    font-size: 13px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.recent {
  margin-top: 18px;

  h2 {
    padding: 0 10px 4px;
  }
}

.bottom {
  display: grid;
  gap: 6px;
  margin-top: auto;
}

.tools {
  display: flex;
  gap: 2px;
  padding: 0 4px;
}

.local {
  padding: 0 10px;
  font-size: 11px;
}

.update {
  position: relative;

  // A quiet dot, only when there is something new to load.
  &.pending::after {
    position: absolute;
    top: 4px;
    right: 4px;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent);
    content: '';
  }

  &.spinning svg {
    animation: spin 1s linear infinite;
  }
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .update.spinning svg {
    animation: none;
  }
}
</style>
