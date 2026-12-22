<script setup lang="ts">
import { Plus, X } from '@lucide/vue'
import { Notify } from 'quasar'
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Identity, IdentityPatch, Project } from '@/api/types'
import { useIdentityStore } from '@/stores/identity'
import { useLibraryStore } from '@/stores/library'
import { formatTime } from '@/utils/time'
import IdentityProposals from './IdentityProposals.vue'

const props = defineProps<{ project: Project | null }>()
const emit = defineEmits<{ close: [] }>()
const identity = useIdentityStore()
const library = useLibraryStore()
const { t } = useI18n()

interface Form {
  projectName: string; workTitle: string; artist: string; composer: string; album: string; year: string | number
  version: string; authorship: Identity['authorship']; tags: string; notes: string
  references: { label: string; url: string }[]
}

const TEXT_FIELDS = ['workTitle', 'artist', 'composer', 'album', 'version', 'notes'] as const
// Provenance is stored with the API's field names.
const PROVENANCE_KEY: Record<string, string> = { workTitle: 'work_title', references: 'external_refs' }

const loaded = ref<Identity | null>(null)
const loadError = ref('')
const form = reactive<Form>({
  projectName: '', workTitle: '', artist: '', composer: '', album: '', year: '', version: '', authorship: 'unknown',
  tags: '', notes: '', references: [],
})

const open = computed({ get: () => Boolean(props.project), set: (value) => !value && emit('close') })
const observed = computed(() => loaded.value?.observed)

watch(() => props.project?.id, async (id) => {
  loaded.value = null
  loadError.value = ''
  if (!id) return
  try {
    fillForm(await identity.load(id))
  } catch (error) {
    loadError.value = (error as Error).message
  }
}, { immediate: true })

function fillForm(data: Identity): void {
  loaded.value = data
  Object.assign(form, {
    projectName: data.projectName, workTitle: data.workTitle ?? '', artist: data.artist ?? '',
    composer: data.composer ?? '', album: data.album ?? '', year: data.year?.toString() ?? '',
    version: data.version ?? '', authorship: data.authorship, tags: data.tags.join(', '), notes: data.notes ?? '',
    references: data.references.map((reference) => ({ label: reference.label ?? '', url: reference.url ?? '' })),
  })
}

/** A value that was already stored without the user's confirmation. Text typed now will be confirmed on save. */
function unconfirmed(field: string): boolean {
  const stored = (loaded.value as unknown as Record<string, unknown> | null)?.[field]
  const typed = field === 'year' ? form.year : (form as unknown as Record<string, string>)[field]
  return Boolean(stored) && String(stored) === String(typed) && !loaded.value?.provenance[PROVENANCE_KEY[field] ?? field]
}

function tagList(): string[] {
  return form.tags.split(',').map((tag) => tag.trim()).filter(Boolean)
}

/** Only what changed is sent, so untouched values keep their provenance. */
function buildPatch(current: Identity): IdentityPatch {
  const patch: Record<string, unknown> = {}
  for (const field of TEXT_FIELDS) {
    if ((form[field].trim() || null) !== (current[field] ?? null)) patch[field] = form[field].trim() || null
  }
  // A number input hands back a number once it is edited, and an empty string when cleared.
  const rawYear = String(form.year ?? '').trim()
  const year = rawYear ? Number(rawYear) : null
  if (year !== current.year) patch.year = year
  if (form.authorship !== current.authorship) patch.authorship = form.authorship
  const references = form.references.filter((reference) => reference.url.trim())
    .map((reference) => ({ label: reference.label.trim(), url: reference.url.trim() }))
  if (JSON.stringify(references) !== JSON.stringify(current.references.map((r) => ({ label: r.label ?? '', url: r.url })))) {
    patch.references = references
  }
  return patch as IdentityPatch
}

async function save(): Promise<void> {
  if (!props.project || !loaded.value || !form.projectName.trim()) return
  try {
    const patch = buildPatch(loaded.value)
    if (Object.keys(patch).length) await identity.save(props.project.id, patch)
    const tags = tagList()
    const changedProject = form.projectName.trim() !== loaded.value.projectName || tags.join() !== loaded.value.tags.join()
    if (changedProject) await library.updateProject(props.project.id, { title: form.projectName.trim(), tags })
    Notify.create({ type: 'positive', message: t('identity.saved') })
    emit('close')
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

async function resolveProposal(proposalId: string, accept: boolean): Promise<void> {
  if (!props.project) return
  await identity.resolveProposal(props.project.id, proposalId, accept)
  if (identity.current) fillForm(identity.current)
}

function addReference(): void {
  if (form.references.length < 10) form.references.push({ label: '', url: '' })
}
</script>

<template>
  <q-dialog v-model="open">
    <!-- Quasar only enables pointer events on a div child, so the form lives inside a div. -->
    <div class="dialog" role="dialog" aria-labelledby="identity-title">
      <form @submit.prevent="save">
        <h2 id="identity-title">{{ t('identity.title') }}</h2>
        <p class="muted intro">{{ t('identity.subtitle') }}</p>

        <p v-if="loadError" class="load-error" role="alert">{{ t('identity.loadFailed', { reason: loadError }) }}</p>

        <div v-if="loaded" class="body">
          <IdentityProposals :proposals="loaded.proposals" @resolve="resolveProposal" />

          <div class="fields">
            <label class="field">
              <span>{{ t('identity.workTitle') }} <em v-if="unconfirmed('workTitle')" class="flag" :title="t('identity.unconfirmedHint')">{{ t('identity.unconfirmed') }}</em></span>
              <input v-model="form.workTitle" class="input" maxlength="300" data-testid="identity-work-title" />
            </label>
            <label class="field">
              <span>{{ t('identity.artist') }} <em v-if="unconfirmed('artist')" class="flag" :title="t('identity.unconfirmedHint')">{{ t('identity.unconfirmed') }}</em></span>
              <input v-model="form.artist" class="input" maxlength="300" data-testid="identity-artist" />
            </label>
            <div class="pair">
              <label class="field">
                <span>{{ t('identity.composer') }} <em v-if="unconfirmed('composer')" class="flag" :title="t('identity.unconfirmedHint')">{{ t('identity.unconfirmed') }}</em></span>
                <input v-model="form.composer" class="input" maxlength="300" />
              </label>
              <label class="field">
                <span>{{ t('identity.album') }} <em v-if="unconfirmed('album')" class="flag" :title="t('identity.unconfirmedHint')">{{ t('identity.unconfirmed') }}</em></span>
                <input v-model="form.album" class="input" maxlength="300" />
              </label>
            </div>
            <div class="pair">
              <label class="field">
                <span>{{ t('identity.year') }} <em v-if="unconfirmed('year')" class="flag">{{ t('identity.unconfirmed') }}</em></span>
                <input v-model="form.year" class="input" type="number" min="1000" max="2100" />
              </label>
              <label class="field">
                <span>{{ t('identity.version') }}</span>
                <input v-model="form.version" class="input" maxlength="300" :placeholder="t('identity.versionHint')" />
              </label>
            </div>
            <label class="field">
              <span>{{ t('identity.authorship') }}</span>
              <select v-model="form.authorship" class="input">
                <option value="unknown">{{ t('identity.authorshipUnknown') }}</option>
                <option value="own">{{ t('identity.authorshipOwn') }}</option>
                <option value="external">{{ t('identity.authorshipExternal') }}</option>
              </select>
            </label>

            <fieldset class="references">
              <legend>{{ t('identity.references') }}</legend>
              <div v-for="(reference, index) in form.references" :key="index" class="reference">
                <input v-model="reference.label" class="input" maxlength="100" :placeholder="t('identity.referenceLabel')" :aria-label="t('identity.referenceLabel')" />
                <input v-model="reference.url" class="input" type="url" maxlength="500" :placeholder="t('identity.referenceUrl')" aria-label="URL" />
                <button type="button" class="btn quiet small icon" :aria-label="t('identity.removeReference')" @click="form.references.splice(index, 1)"><X :size="14" /></button>
              </div>
              <button v-if="form.references.length < 10" type="button" class="btn quiet small" @click="addReference"><Plus :size="14" />{{ t('identity.addReference') }}</button>
            </fieldset>

            <label class="field"><span>{{ t('identity.notes') }}</span><textarea v-model="form.notes" class="input" rows="3" maxlength="4000" /></label>
            <label class="field"><span>{{ t('identity.projectName') }} · {{ t('identity.projectNameHint') }}</span><input v-model="form.projectName" class="input" required maxlength="300" /></label>
            <label class="field"><span>{{ t('identity.tags') }} · {{ t('identity.tagsHint') }}</span><input v-model="form.tags" class="input" /></label>
          </div>

          <section v-if="observed" class="observed" :aria-label="t('identity.observedTitle')">
            <h3>{{ t('identity.observedTitle') }} <span class="meta">· {{ t('identity.observedHint') }}</span></h3>
            <dl>
              <div><dt>{{ t('identity.duration') }}</dt><dd class="num">{{ observed.durationSeconds ? formatTime(observed.durationSeconds) : '—' }}</dd></div>
              <div><dt>{{ t('identity.origin') }}</dt><dd>{{ t(`identity.sources.${observed.importSource}`) }}</dd></div>
              <div><dt>{{ t('identity.integrity') }}</dt><dd>{{ t(`identity.integrityStatus.${observed.captureIntegrity.status ?? 'unknown'}`) }}</dd></div>
              <div><dt>{{ t('identity.original') }}</dt><dd>{{ observed.originalName }}</dd></div>
            </dl>
          </section>
        </div>

        <div class="actions">
          <button type="button" class="btn quiet" @click="emit('close')">{{ t('common.cancel') }}</button>
          <button type="submit" class="btn primary" :disabled="!loaded">{{ t('common.save') }}</button>
        </div>
      </form>
    </div>
  </q-dialog>
</template>

<style scoped>
/* The actions stay visible: only the fields scroll. */
.dialog {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* The heading sits inside the form, so the shared `.dialog > h2` rule does not reach it. */
h2 {
  margin-bottom: 16px;
  font-size: var(--text-tool);
  font-weight: 600;
}

.load-error {
  margin-bottom: 14px;
  color: var(--danger);
}

form {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.body {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding-right: 4px;
}

.intro {
  margin: -8px 0 14px;
  font-size: var(--text-small);
}

.fields {
  display: grid;
  gap: 12px;
}

.pair {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.flag {
  margin-left: 6px;
  padding: 0 6px;
  border: 1px solid var(--border);
  border-radius: 999px;
  font-size: var(--text-small);
  font-style: normal;
  color: var(--text-2);
}

.references {
  display: grid;
  gap: 6px;
  padding: 0;
  border: 0;
}

.references legend {
  margin-bottom: 4px;
  font-size: var(--text-small);
  color: var(--text-2);
}

.reference {
  display: grid;
  grid-template-columns: 1fr 2fr auto;
  gap: 6px;
}

.observed {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}

.observed h3 {
  margin-bottom: 6px;
  font-size: var(--text-small);
  font-weight: 600;
}

.observed dl {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px 12px;
  font-size: var(--text-small);
}

.observed dt {
  color: var(--text-2);
}
</style>
