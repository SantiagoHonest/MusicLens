<script setup lang="ts">
import { ArrowLeft, Search } from '@lucide/vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import ManualEntryCard from '@/components/manual/ManualEntryCard.vue'
import ManualReference from '@/components/manual/ManualReference.vue'
import { MANUAL_VERSION, SECTIONS } from '@/manual/content'
import { buildIndex, search } from '@/manual/search'
import type { ManualEntry } from '@/manual/types'
import { useLibraryStore } from '@/stores/library'
import { useSongStore } from '@/stores/song'

const library = useLibraryStore()
const song = useSongStore()
const route = useRoute()
const router = useRouter()
const { t, te, tm, rt } = useI18n()

const query = ref('')

/** The project the manual's tools open in: the one the user came from, or the one still loaded. */
const projectId = computed(() => (typeof route.query.project === 'string' ? route.query.project : song.id || null))
const projectTitle = computed(() => library.projects.find((project) => project.id === projectId.value)?.title ?? null)
const index = computed(() => buildIndex(textOf))
const results = computed(() => search(index.value, query.value))
const searching = computed(() => query.value.trim().length > 1)
const sections = computed(() => SECTIONS.map((section) => ({
  ...section, title: t(`manual.sections.${section.id}.title`), intro: t(`manual.sections.${section.id}.intro`),
})))

/** Plain text of a key for the search index; step lists are joined. */
function textOf(key: string): string {
  if (!te(key)) return ''
  const value = tm(key) as unknown
  return Array.isArray(value) ? value.map((message) => rt(message)).join(' ') : t(key)
}

function sectionTitle(id: string): string {
  return t(`manual.sections.${id}.title`)
}

function openTool(entry: ManualEntry): void {
  if (projectId.value) void router.push({ path: `/song/${projectId.value}`, query: { tool: entry.id } })
}

function back(): void {
  if (projectId.value) void router.push(`/song/${projectId.value}`)
}

async function scrollToHash(): Promise<void> {
  await nextTick()
  const id = decodeURIComponent(route.hash.slice(1))
  if (id) document.getElementById(id)?.scrollIntoView({ block: 'start' })
}

function choose(id: string): void {
  query.value = ''
  void router.replace({ hash: `#${id}`, query: route.query })
}

onMounted(scrollToHash)

watch(() => route.hash, scrollToHash)
</script>

<template>
  <div class="manual">
    <nav class="toc" :aria-label="t('manual.contents')">
      <h1>{{ t('manual.title') }}</h1>
      <button v-if="projectId" class="btn quiet small back" @click="back">
        <ArrowLeft :size="14" aria-hidden="true" />{{ projectTitle ? `${t('manual.back')} · ${projectTitle}` : t('manual.back') }}
      </button>
      <ul>
        <li v-for="section in sections" :key="section.id">
          <RouterLink :to="{ hash: `#${section.id}`, query: route.query }" class="link">
            <component :is="section.icon" :size="15" aria-hidden="true" /><span>{{ section.title }}</span>
          </RouterLink>
        </li>
      </ul>
      <p class="meta version">{{ t('manual.version') }} {{ MANUAL_VERSION }}</p>
    </nav>

    <main class="content">
      <header class="intro">
        <p class="lead">{{ t('manual.subtitle') }}</p>
        <label class="search">
          <Search :size="15" aria-hidden="true" />
          <input v-model="query" class="input" type="search" :placeholder="t('manual.search')" :aria-label="t('manual.search')" data-testid="manual-search" />
        </label>
        <p v-if="!searching" class="meta">{{ t('manual.searchHint') }}</p>
      </header>

      <section v-if="searching" class="results" :aria-label="t('manual.results')" aria-live="polite">
        <p v-if="!results.length" class="meta">{{ t('manual.noResults') }}</p>
        <ul v-else>
          <li v-for="result in results" :key="result.id">
            <button class="result" @click="choose(result.id)">
              <strong>{{ result.title }}</strong><span class="meta">{{ sectionTitle(result.sectionId) }}</span>
            </button>
          </li>
        </ul>
      </section>

      <section v-for="section in sections" v-show="!searching" :id="section.id" :key="section.id" class="section" :aria-labelledby="`${section.id}-heading`">
        <h2 :id="`${section.id}-heading`"><component :is="section.icon" :size="18" aria-hidden="true" />{{ section.title }}</h2>
        <p class="meta">{{ section.intro }}</p>
        <ManualReference v-if="section.kind !== 'entries'" :kind="section.kind" />
        <div v-else class="entries">
          <ManualEntryCard v-for="entry in section.entries" :key="entry.id" :entry="entry" :project-id="projectId" @open-tool="openTool" />
        </div>
      </section>
    </main>
  </div>
</template>

<style scoped lang="scss">
.manual {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  min-height: 100%;
}

.toc {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  height: 100vh;
  padding: var(--space-4) var(--space-2);
  overflow: auto;
  border-right: 1px solid var(--border);

  h1 {
    margin: 0;
    padding: 0 var(--space-2);
    font-family: var(--font-music);
    font-size: 20px;
  }

  ul {
    display: grid;
    gap: 2px;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .back {
    justify-content: flex-start;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .version {
    margin-top: auto;
    padding: 0 var(--space-2);
  }
}

.link {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 30px;
  padding: 0 var(--space-2);
  border-radius: var(--radius-s);
  color: var(--text);
  font-size: var(--text-small);
  text-decoration: none;

  &:hover {
    background: color-mix(in srgb, var(--text) 6%, transparent);
  }
}

.content {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  align-content: start;
  gap: var(--space-4);
  max-width: 1040px;
  padding: var(--space-4) var(--space-4) 30vh;
}

.intro {
  display: grid;
  gap: var(--space-2);

  .lead {
    margin: 0;
    font-size: var(--text-panel);
  }
}

.search {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  max-width: 520px;

  input {
    flex: 1;
  }
}

.results ul {
  display: grid;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.result {
  display: flex;
  justify-content: space-between;
  gap: var(--space-3);
  width: 100%;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  background: var(--panel);
  color: var(--text);
  font: inherit;
  text-align: left;
  cursor: pointer;

  &:hover,
  &:focus-visible {
    border-color: var(--accent);
  }
}

.section {
  display: grid;
  gap: var(--space-2);
  scroll-margin-top: var(--space-4);

  h2 {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin: var(--space-3) 0 0;
    font-size: 18px;
  }

  > .meta {
    margin: 0;
  }
}

.entries {
  display: grid;
  gap: var(--space-2);
}

@media (max-width: 900px) {
  .manual {
    grid-template-columns: minmax(0, 1fr);
  }

  .toc {
    position: static;
    height: auto;
    border-right: 0;
    border-bottom: 1px solid var(--border);

    ul {
      display: flex;
      overflow-x: auto;
    }

    .link span {
      white-space: nowrap;
    }

    .version {
      display: none;
    }
  }
}
</style>
