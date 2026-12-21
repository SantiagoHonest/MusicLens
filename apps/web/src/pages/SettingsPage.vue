<script setup lang="ts">
import ConnectSettings from '@/components/connect/ConnectSettings.vue'
import { CircleCheck, CircleDashed, Copy } from '@lucide/vue'
import { Dialog, Notify } from 'quasar'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Capabilities, MentorStatus, Profile } from '@/api/types'
import { useTheme, type ThemeChoice } from '@/composables/useTheme'
import { useLibraryStore } from '@/stores/library'
import { useStudioStore } from '@/stores/studio'

type Model = Capabilities['models'][number] & { weightsUrl?: string | null }

const library = useLibraryStore()
const studio = useStudioStore()
const { choice } = useTheme()
const { t } = useI18n()
const mentor = ref<MentorStatus | null>(null)

const capabilities = computed(() => library.capabilities)
const models = computed(() => (capabilities.value?.models ?? []) as Model[])
const mcpCommand = computed(() => 'claude mcp add musiclens -- uv run --directory "<carpeta de MusicLens>" musiclens-mcp')

function downloadJob(modelId: string) {
  return library.jobs.find((job) => job.kind === 'download' && job.model === modelId && ['queued', 'running'].includes(job.status))
}

function size(bytes: number): string {
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.round(bytes / 1e6)} MB`
}

function askDownload(model: Model): void {
  Dialog.create({
    title: t('settings.consentTitle', { name: model.name }),
    message: t('settings.consentBody', { size: size(model.downloadBytes), url: model.weightsUrl ?? '—', license: model.weightsLicense }),
    class: 'dialog confirm',
    ok: { label: t('settings.download', { size: size(model.downloadBytes) }), unelevated: true, noCaps: true, class: 'btn primary' },
    cancel: { label: t('common.cancel'), flat: true, noCaps: true, class: 'btn quiet' },
  }).onOk(async () => {
    try {
      await library.downloadModel(model.id)
    } catch (error) {
      Notify.create({ type: 'negative', message: (error as Error).message })
    }
  })
}

async function copyCommand(): Promise<void> {
  await navigator.clipboard.writeText(mcpCommand.value)
  Notify.create({ message: '✓', timeout: 900 })
}

onMounted(async () => {
  await library.loadSystem()
  mentor.value = await api.get<MentorStatus>('/mentor/status')
})
</script>

<template>
  <div class="page">
    <h1 class="music">{{ t('settings.title') }}</h1>

    <section>
      <h2>{{ t('settings.models') }}</h2>
      <p class="meta">{{ t('settings.modelsIntro') }}</p>
      <ul class="models">
        <li v-for="model in models" :key="model.id">
          <component :is="model.available ? CircleCheck : CircleDashed" :size="16" :class="model.available ? 'ok' : 'missing'" aria-hidden="true" />
          <div class="info">
            <strong>{{ model.name }} <span class="meta num">{{ model.version }}</span></strong>
            <span class="meta">{{ model.purpose }} · {{ t('settings.license', { code: model.codeLicense, weights: model.weightsLicense }) }}</span>
            <span v-if="!model.available && model.reason" class="meta warn">{{ model.reason }}</span>
            <details v-if="model.limitations.length">
              <summary class="meta">{{ t('settings.limitations') }}</summary>
              <ul><li v-for="item in model.limitations" :key="item" class="meta">{{ item }}</li></ul>
            </details>
          </div>
          <span v-if="model.available" class="meta">{{ t('settings.ready') }}</span>
          <span v-else-if="downloadJob(model.id)" class="meta num">{{ t('settings.downloading', { percent: Math.round((downloadJob(model.id)?.progress ?? 0) * 100) }) }}</span>
          <button v-else-if="model.environmentReady && !model.weightsReady && model.downloadBytes" class="btn small" @click="askDownload(model)">
            {{ t('settings.download', { size: size(model.downloadBytes) }) }}
          </button>
          <span v-else class="meta">{{ t('settings.missing') }}</span>
        </li>
      </ul>
    </section>

    <section>
      <h2>{{ t('settings.defaultProfile') }}</h2>
      <div class="segmented">
        <button
          v-for="profile in (['light', 'standard', 'deep'] as Profile[])" :key="profile" :aria-pressed="library.preferences.defaultProfile === profile"
          @click="library.savePreferences({ defaultProfile: profile })"
        >
          {{ t(`profiles.${profile}`) }}
        </button>
      </div>
    </section>

    <section>
      <h2>{{ t('settings.theme') }}</h2>
      <div class="segmented">
        <button v-for="option in (['light', 'dark', 'system'] as ThemeChoice[])" :key="option" :aria-pressed="choice === option" @click="choice = option">{{ t(`settings.${option}`) }}</button>
      </div>
    </section>

    <section>
      <h2>{{ t('settings.mentor') }}</h2>
      <label class="check">
        <input type="checkbox" :checked="library.preferences.mentorEnabled !== false" @change="library.savePreferences({ mentorEnabled: ($event.target as HTMLInputElement).checked })" />
        {{ t('settings.mentorEnabled') }}
      </label>
      <p class="meta">{{ t('settings.mentorEnabledHint') }}</p>
      <label class="field">
        <span>{{ t('studio.scene.permission') }}</span>
        <select class="input narrow" :value="studio.mentorPlayback" @change="studio.setMentorPlayback(($event.target as HTMLSelectElement).value as 'ask' | 'allow')">
          <option value="ask">{{ t('studio.scene.permissionAsk') }}</option>
          <option value="allow">{{ t('studio.scene.permissionAllow') }}</option>
        </select>
      </label>
      <p v-if="library.preferences.mentorEnabled !== false && mentor && !mentor.running" class="meta">{{ t('settings.noOllama') }} {{ t('mentor.offSteps') }}</p>
      <label v-else-if="mentor && library.preferences.mentorEnabled !== false" class="field">
        <span>{{ t('settings.mentorModel') }}</span>
        <select class="input narrow" :value="library.preferences.mentorModel ?? ''" @change="library.savePreferences({ mentorModel: ($event.target as HTMLSelectElement).value })">
          <option v-for="model in mentor.models" :key="model.name" :value="model.name">{{ model.name }}{{ model.tools ? '' : ' · sin herramientas' }}</option>
        </select>
      </label>
      <label class="check">
        <input type="checkbox" :checked="library.preferences.mcpEnabled" @change="library.savePreferences({ mcpEnabled: ($event.target as HTMLInputElement).checked })" />
        {{ t('settings.mcp') }}
      </label>
      <p class="meta">{{ t('settings.mcpHint') }}</p>
      <div class="command">
        <span class="meta">{{ t('settings.mcpCommand') }}</span>
        <code>{{ mcpCommand }}</code>
        <button class="btn small quiet icon" aria-label="Copiar" @click="copyCommand"><Copy :size="13" /></button>
      </div>
    </section>

    <ConnectSettings />

    <section v-if="capabilities">
      <h2>{{ t('settings.environment') }}</h2>
      <dl class="env">
        <div><dt>{{ t('settings.platform') }}</dt><dd>{{ capabilities.platform }}</dd></div>
        <div><dt>{{ t('settings.memory') }}</dt><dd class="num">{{ t('settings.memoryValue', { gb: capabilities.memoryGb.toFixed(0) }) }}</dd></div>
        <div><dt>{{ t('settings.disk') }}</dt><dd class="num">{{ t('settings.diskValue', { gb: (capabilities.freeDiskMb / 1024).toFixed(0) }) }}</dd></div>
        <div><dt>FFmpeg</dt><dd>{{ capabilities.ffmpeg ? t('common.yes') : t('common.no') }}</dd></div>
        <div><dt>{{ t('settings.worker') }}</dt><dd>{{ capabilities.workerRunning ? t('settings.workerOn') : t('settings.workerOff') }}</dd></div>
        <div class="wide"><dt>{{ t('settings.dataDir') }}</dt><dd><code>{{ capabilities.dataDir }}</code></dd></div>
      </dl>
    </section>
  </div>
</template>

<style scoped lang="scss">
.page {
  display: grid;
  gap: 32px;
  max-width: 880px;
  padding: 32px 40px 64px;

  h1 {
    font-size: 28px;
    font-weight: 600;
  }

  section {
    display: grid;
    justify-items: start;
    gap: 10px;
  }

  h2 {
    font-size: 15px;
    font-weight: 600;
  }
}

.models {
  display: grid;
  width: 100%;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--border);
  list-style: none;

  > li {
    display: grid;
    grid-template-columns: 20px 1fr auto;
    gap: 12px;
    align-items: start;
    padding: 12px 0;
    border-bottom: 1px solid var(--border);
  }

  .info {
    display: grid;
    gap: 2px;
  }

  .ok {
    color: var(--accent);
  }

  .missing,
  .warn {
    color: var(--warning);
  }

  details ul {
    margin: 4px 0 0;
    padding-left: 18px;
  }
}

.narrow {
  width: 320px;
}

.check {
  display: flex;
  gap: 8px;
  accent-color: var(--accent);
}

.command {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;

  code {
    padding: 4px 8px;
    border-radius: var(--radius-s);
    background: var(--panel);
    font-size: 12px;
  }
}

.env {
  display: grid;
  grid-template-columns: repeat(3, minmax(160px, 1fr));
  gap: 12px 24px;
  width: 100%;
  margin: 0;

  dt {
    color: var(--text-2);
    font-size: 11px;
  }

  dd {
    margin: 0;
  }

  .wide {
    grid-column: 1 / -1;
  }
}

@media (max-width: 900px) {
  .page {
    padding: 20px 16px;
  }

  .env {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
