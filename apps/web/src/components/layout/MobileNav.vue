<script setup lang="ts">
/** Bottom navigation for windows too narrow for the sidebar. */
import { BookOpen, Dumbbell, Library, Settings } from '@lucide/vue'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <nav class="mobile-nav" :aria-label="t('app.name')">
    <RouterLink to="/" class="link"><Library :size="18" aria-hidden="true" /><span>{{ t('app.library') }}</span></RouterLink>
    <RouterLink to="/exercises" class="link"><Dumbbell :size="18" aria-hidden="true" /><span>{{ t('app.exercises') }}</span></RouterLink>
    <RouterLink to="/manual" class="link"><BookOpen :size="18" aria-hidden="true" /><span>{{ t('app.manual') }}</span></RouterLink>
    <RouterLink to="/settings" class="link"><Settings :size="18" aria-hidden="true" /><span>{{ t('app.settings') }}</span></RouterLink>
  </nav>
</template>

<style scoped lang="scss">
.mobile-nav {
  display: flex;
  flex: none;
  border-top: 1px solid var(--border);
  background: var(--panel-1);
}

.link {
  display: grid;
  flex: 1;
  justify-items: center;
  gap: 2px;
  padding: 8px 4px;
  color: var(--text-2);
  font-size: var(--text-small);
  text-decoration: none;

  &.router-link-active {
    color: var(--accent);
    font-weight: 600;
  }
}
</style>
