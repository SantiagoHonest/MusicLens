<script setup lang="ts">
/** Settings for MusicLens Connect: pairing code with chosen permissions, paired instruments, mentor playback. */
import { Notify } from 'quasar'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useConnectStore } from '@/stores/connect'
import { useLibraryStore } from '@/stores/library'
import { formatDate } from '@/utils/time'

const PERMISSIONS = ['read.structure', 'capture.events', 'capture.audio', 'control.playback', 'experiment.temporary', 'apply.changes']
const SENSITIVE = new Set(['experiment.temporary', 'apply.changes'])

const connect = useConnectStore()
const library = useLibraryStore()
const { t } = useI18n()

const chosen = ref<string[]>(['read.structure', 'capture.events', 'capture.audio', 'control.playback'])
const remaining = ref(0)
const newOrigin = ref('')
let timer: ReturnType<typeof setInterval> | null = null
let seconds = 0

const code = computed(() => connect.pairing)
const formattedCode = computed(() => (code.value ? `${code.value.code.slice(0, 3)}-${code.value.code.slice(3)}` : ''))

/** Permission ids contain dots (read.structure), which vue-i18n would read as nesting: keys use underscores. */
function permissionLabel(permission: string): string {
  return t(`connect.permissions.${permission.replace('.', '_')}`)
}

async function trustOrigin(origin: string): Promise<void> {
  try {
    await connect.trustOrigin(origin)
    newOrigin.value = ''
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

async function distrustOrigin(origin: string): Promise<void> {
  try {
    await connect.distrustOrigin(origin)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

async function createCode(): Promise<void> {
  try {
    await connect.createCode(chosen.value)
    remaining.value = code.value?.expiresIn ?? 0
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

async function revoke(id: string): Promise<void> {
  try {
    await connect.revoke(id)
  } catch (error) {
    Notify.create({ type: 'negative', message: (error as Error).message })
  }
}

/**
 * Count the code down locally. Every 5 s reload the overview: a redeemed code, a new instrument or a refused
 * origin must show without reloading the page.
 */
function tick(): void {
  seconds += 1
  if (code.value) remaining.value = Math.max(0, remaining.value - 1)
  if (seconds % 5 === 0 || (code.value && remaining.value === 0)) void connect.load()
}

onMounted(async () => {
  await connect.load()
  remaining.value = code.value?.expiresIn ?? 0
  timer = setInterval(tick, 1000)
})
onBeforeUnmount(() => timer && clearInterval(timer))
</script>

<template>
  <section class="connect">
    <h2>{{ t('connect.title') }}</h2>
    <p class="meta">{{ t('connect.intro') }}</p>
    <p v-if="connect.overview" class="meta">
      {{ t('connect.gateway') }}: <code class="mono">{{ connect.overview.gateway }}</code> ·
      {{ t('connect.protocol', { version: connect.overview.protocolVersion, contract: connect.overview.contract }) }}
    </p>
    <p v-if="connect.error" class="meta danger">{{ connect.error }}</p>

    <h3>{{ t('connect.pairTitle') }}</h3>
    <div v-if="code" class="code">
      <strong class="mono">{{ formattedCode }}</strong>
      <span class="meta">{{ t('connect.codeExpires', { seconds: remaining }) }}</span>
      <button class="btn quiet small" @click="connect.cancelCode()">{{ t('connect.cancelCode') }}</button>
    </div>
    <template v-else>
      <p class="meta">{{ t('connect.pairHint') }}</p>
      <label v-for="permission in PERMISSIONS" :key="permission" class="check">
        <input v-model="chosen" type="checkbox" :value="permission" />
        {{ permissionLabel(permission) }}
        <span v-if="SENSITIVE.has(permission)" class="chip">{{ t('connect.sensitive') }}</span>
      </label>
      <button class="btn primary small" :disabled="!chosen.length" @click="createCode">{{ t('connect.createCode') }}</button>
    </template>

    <h3>{{ t('connect.origins.title') }}</h3>
    <p class="meta">{{ t('connect.origins.hint') }}</p>
    <div v-for="item in connect.overview?.refusedOrigins ?? []" :key="item.origin" class="notice warning refused">
      <span>{{ t('connect.origins.refused', { origin: item.origin }) }}</span>
      <button class="btn small" @click="trustOrigin(item.origin)">{{ t('connect.origins.allow') }}</button>
    </div>
    <ul v-if="connect.overview?.trustedOrigins.length" class="clients">
      <li v-for="origin in connect.overview.trustedOrigins" :key="origin">
        <code class="mono">{{ origin }}</code>
        <button class="btn quiet small" @click="distrustOrigin(origin)">{{ t('connect.origins.remove') }}</button>
      </li>
    </ul>
    <form class="add-origin" @submit.prevent="trustOrigin(newOrigin)">
      <input v-model.trim="newOrigin" class="input" type="url" maxlength="200" :placeholder="t('connect.origins.placeholder')" :aria-label="t('connect.origins.placeholder')" />
      <button class="btn small" :disabled="!newOrigin">{{ t('connect.origins.add') }}</button>
    </form>

    <h3>{{ t('connect.clients') }}</h3>
    <p v-if="!connect.clients.length" class="meta">{{ t('connect.noClients') }}</p>
    <ul v-else class="clients">
      <li v-for="client in connect.clients" :key="client.id" :class="{ revoked: client.revoked }">
        <div>
          <strong>{{ client.app }}</strong> <span class="meta">{{ client.version }} · {{ client.origin }}</span>
          <div class="meta">{{ client.permissions.map(permissionLabel).join(' · ') }}</div>
          <div class="meta">{{ t('connect.lastSeen', { when: client.lastSeenAt ? formatDate(client.lastSeenAt) : t('connect.never') }) }}</div>
        </div>
        <span v-if="client.revoked" class="chip">{{ t('connect.revoked') }}</span>
        <button v-else class="btn quiet small" @click="revoke(client.id)">{{ t('connect.revoke') }}</button>
      </li>
    </ul>

    <label class="check">
      <input type="checkbox" :checked="library.preferences.connectMentorPlayback === true" @change="library.savePreferences({ connectMentorPlayback: ($event.target as HTMLInputElement).checked })" />
      {{ t('connect.mentorPlayback') }}
    </label>
    <p class="meta">{{ t('connect.mentorPlaybackHint') }}</p>
  </section>
</template>

<style scoped lang="scss">
.connect { display: grid; gap: var(--space-2); }
h3 { margin: var(--space-3) 0 0; font-size: var(--font-s); }
.code { display: flex; align-items: center; gap: var(--space-3); strong { font-size: 1.6rem; letter-spacing: 0.12em; color: var(--accent); } }
.clients { display: grid; gap: var(--space-2); margin: 0; padding: 0; list-style: none; li { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); padding: var(--space-2); border: 1px solid var(--border); border-radius: var(--radius-m); &.revoked { opacity: 0.55; } } }
.danger { color: var(--danger); }
.refused { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); }
.add-origin { display: flex; gap: var(--space-2); .input { flex: 1; max-width: 420px; } }
</style>
