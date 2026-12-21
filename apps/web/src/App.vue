<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import HelpLayer from '@/components/help/HelpLayer.vue'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import MobileNav from '@/components/layout/MobileNav.vue'
import { useLibraryStore } from '@/stores/library'
import { useWorkspaceStore } from '@/stores/workspace'

const library = useLibraryStore()
const workspace = useWorkspaceStore()
const route = useRoute()
const width = useWindowWidth()

// The workspace needs the room: below 1280 px the global sidebar folds into icons.
const collapsed = computed(() => workspace.layout.sidebarCollapsed || (route.name === 'song' && width.value <= 1280))
const hideSidebar = computed(() => width.value < 700)

onMounted(async () => {
  library.watchJobs()
  await Promise.all([library.loadProjects(), library.loadSystem()])
})
</script>

<script lang="ts">
import { onBeforeUnmount, ref } from 'vue'

function useWindowWidth() {
  const width = ref(window.innerWidth)
  const update = () => (width.value = window.innerWidth)
  window.addEventListener('resize', update)
  onBeforeUnmount(() => window.removeEventListener('resize', update))
  return width
}
</script>

<template>
  <div class="shell" :class="{ stacked: hideSidebar }">
    <AppSidebar v-if="!hideSidebar" :collapsed="collapsed" />
    <main class="main">
      <RouterView />
    </main>
    <MobileNav v-if="hideSidebar" />
    <HelpLayer />
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  height: 100%;
}

.shell.stacked {
  flex-direction: column;
}

.shell.stacked .main {
  height: auto;
  min-height: 0;
}

.main {
  flex: 1;
  min-width: 0;
  height: 100%;
  overflow: auto;
}
</style>
