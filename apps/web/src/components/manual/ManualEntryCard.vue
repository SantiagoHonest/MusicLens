<script setup lang="ts">
import { Cable, Wrench } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { findEntry } from '@/manual/content'
import { hasTool } from '@/manual/tools'
import type { ManualEntry } from '@/manual/types'

const props = defineProps<{ entry: ManualEntry; projectId: string | null }>()
const emit = defineEmits<{ openTool: [entry: ManualEntry] }>()
const { t, te, tm, rt } = useI18n()

const shotMissing = ref(false)

const base = computed(() => `manual.entries.${props.entry.id}`)
const title = computed(() => t(`${base.value}.title`))
const body = computed(() => (te(`${base.value}.body`) ? t(`${base.value}.body`) : ''))
const steps = computed(() => {
  const key = `${base.value}.steps`
  return te(key) ? (tm(key) as unknown as Parameters<typeof rt>[0][]).map((message) => rt(message)) : []
})
/** Labelled fields (charts, controls, answers); body and steps read as plain prose. */
const fields = computed(() =>
  props.entry.fields
    .filter((field) => field !== 'body' && field !== 'steps' && te(`${base.value}.${field}`))
    .map((field) => ({ field, label: t(`manual.fields.${field}`), text: t(`${base.value}.${field}`) })),
)
const related = computed(() =>
  (props.entry.related ?? []).filter((id) => findEntry(id)).map((id) => ({ id, title: t(`manual.entries.${id}.title`) })),
)
const toolAvailable = computed(() => hasTool(props.entry))
const shotSource = computed(() => (props.entry.shot ? `/manual/shots/${props.entry.shot}.jpg` : null))
</script>

<template>
  <article :id="entry.id" class="entry" :class="entry.kind" :aria-labelledby="`${entry.id}-title`">
    <header>
      <h3 :id="`${entry.id}-title`">{{ title }}</h3>
      <span v-if="entry.synthmate" class="badge"><Cable :size="12" aria-hidden="true" />{{ t('manual.synthmateOnly') }}</span>
    </header>
    <p class="short">{{ t(`${base}.short`) }}</p>
    <p v-if="body" class="body">{{ body }}</p>
    <ol v-if="steps.length" class="steps">
      <li v-for="step in steps" :key="step">{{ step }}</li>
    </ol>
    <dl v-if="fields.length" class="fields">
      <template v-for="item in fields" :key="item.field">
        <dt>{{ item.label }}</dt>
        <dd>{{ item.text }}</dd>
      </template>
    </dl>
    <p v-if="entry.keys?.length" class="keys">
      <span class="label">{{ t('manual.keys') }}</span>
      <kbd v-for="key in entry.keys" :key="key">{{ key }}</kbd>
    </p>
    <figure v-if="shotSource" class="shot">
      <img v-if="!shotMissing" :src="shotSource" :alt="t('manual.shotAlt', { title })" loading="lazy" @error="shotMissing = true" />
      <figcaption v-else class="meta">{{ t('manual.shotMissing') }}</figcaption>
    </figure>
    <footer v-if="related.length || toolAvailable">
      <button
        v-if="toolAvailable" class="btn small" :disabled="!projectId" :title="projectId ? undefined : t('manual.openToolNeedsProject')"
        @click="emit('openTool', entry)"
      >
        <Wrench :size="13" aria-hidden="true" />{{ t('manual.openTool') }}
      </button>
      <span v-if="related.length" class="related">
        <span class="label">{{ t('manual.related') }}</span>
        <RouterLink v-for="item in related" :key="item.id" :to="{ hash: `#${item.id}`, query: $route.query }">{{ item.title }}</RouterLink>
      </span>
    </footer>
  </article>
</template>

<style scoped lang="scss">
.entry {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-m);
  background: var(--panel);
  scroll-margin-top: var(--space-4);

  &:target {
    border-color: var(--accent);
    box-shadow: 0 0 0 2px var(--accent-soft);
  }
}

header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

h3 {
  margin: 0;
  font-size: var(--text-panel);
}

p,
dl,
ol {
  margin: 0;
}

.short {
  color: var(--text);
  font-weight: 500;
}

.body,
.steps,
dd {
  color: var(--text-2);
  line-height: 1.5;
}

.steps {
  display: grid;
  gap: var(--space-1);
  padding-left: var(--space-4);
}

.fields {
  display: grid;
  grid-template-columns: minmax(140px, 180px) 1fr;
  gap: var(--space-1) var(--space-3);

  dt {
    color: var(--text-3);
    font-size: var(--text-small);
  }

  dd {
    margin: 0;
  }
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0 var(--space-1);
  border-radius: var(--radius-s);
  background: var(--accent-soft);
  font-size: var(--text-micro);
}

.keys,
.related {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1);
}

kbd {
  padding: 0 var(--space-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-s);
  font-family: var(--font-mono);
  font-size: var(--text-micro);
}

.shot {
  margin: 0;

  img {
    width: 100%;
    max-width: 960px;
    border: 1px solid var(--border);
    border-radius: var(--radius-s);
  }
}

footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.related a {
  color: var(--accent-strong);
  font-size: var(--text-small);
}

@media (max-width: 720px) {
  .fields {
    grid-template-columns: 1fr;
  }
}
</style>
