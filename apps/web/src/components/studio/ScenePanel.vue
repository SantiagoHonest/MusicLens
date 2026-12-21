<script setup lang="ts">
/** The current scene: objective, explanations (fact / hypothesis / interpretation), questions, prepared listening. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useListeningStore } from '@/stores/listening'
import { useStudioStore } from '@/stores/studio'
import { applyCommand, restoreScene } from '@/studio/orchestrator'
import type { SceneAction } from '@/studio/types'

const studio = useStudioStore()
const listening = useListeningStore()
const { t } = useI18n()

const scene = computed(() => studio.currentScene)

/** Scene buttons name what to do; the orchestrator command that does it is looked up here. */
const COMMAND_BY_SCENE_ACTION: Record<string, string> = {
  open_workspace: 'workspace.open',
  open_visualization: 'visualization.open',
  start_experiment: 'experiment.open',
  focus_region: 'focus.region',
}

/** Scene buttons are declarative commands run by the user, so a sequence may start from here. */
async function run(action: SceneAction): Promise<void> {
  if (action.action === 'play_sequence') return listening.start()
  if (action.action === 'restore') return void restoreScene()
  const command = COMMAND_BY_SCENE_ACTION[action.action]
  if (!command) return console.warn('Scene action not supported by the window', action.action)
  const outcome = await applyCommand({ id: 'local', version: 2, projectId: studio.projectId ?? '', action: command, arguments: action.args ?? {}, expiresAt: 0 })
  if (!outcome.ok) console.warn('Scene action failed', outcome.reason)
}
</script>

<template>
  <section class="scene">
    <div v-if="!scene && !listening.steps.length" class="empty-state"><p>{{ t('studio.scene.empty') }}</p></div>
    <template v-if="scene">
      <header>
        <span class="label">{{ t('studio.scene.current') }}</span>
        <strong>{{ scene.title }}</strong>
        <p v-if="scene.objective" class="meta">{{ scene.objective }}</p>
      </header>
      <ul v-if="scene.explanations?.length" class="notes">
        <li v-for="(item, i) in scene.explanations" :key="`e${i}`">
          <span class="kind" :class="item.kind">{{ t(`studio.kinds.${item.kind}`) }}</span> {{ item.text }}
        </li>
      </ul>
      <div v-if="scene.questions?.length" class="questions">
        <span class="label">{{ t('studio.scene.questions') }}</span>
        <p v-for="question in scene.questions" :key="question">{{ question }}</p>
      </div>
      <div v-if="scene.actions?.length" class="row">
        <button v-for="action in scene.actions" :key="action.label" class="btn small" @click="run(action)">{{ action.label }}</button>
      </div>
      <ul v-if="studio.annotations.length" class="notes">
        <li v-for="(note, i) in studio.annotations" :key="i"><span class="kind interpretation">{{ t('studio.kinds.interpretation') }}</span> {{ note.text }}</li>
      </ul>
    </template>
    <div v-if="listening.steps.length" class="listen">
      <span class="label">{{ t('studio.scene.listening') }}</span>
      <ol>
        <li v-for="(step, i) in listening.steps" :key="i" :class="{ on: listening.stepIndex === i }">{{ step.label }}</li>
      </ol>
      <div class="row">
        <button v-if="!listening.running" class="btn primary small" @click="listening.start()">{{ t('studio.scene.play') }}</button>
        <button v-else class="btn small" @click="listening.cancel()">{{ t('studio.scene.stop') }}</button>
        <button class="btn quiet small" @click="listening.clear()">{{ t('studio.scene.discard') }}</button>
      </div>
      <p v-if="studio.mentorPlayback === 'ask'" class="meta">{{ t('studio.scene.askNote') }}</p>
    </div>
    <div class="row">
      <button class="btn quiet small" :disabled="!studio.sceneStack.length" @click="restoreScene()">{{ t('studio.scene.restore') }}</button>
      <button class="btn quiet small" :disabled="!studio.highlights.length" @click="studio.clearHighlights()">{{ t('studio.scene.clear') }}</button>
    </div>
    <label class="field permission">
      <span>{{ t('studio.scene.permission') }}</span>
      <select class="input" :value="studio.mentorPlayback" @change="studio.setMentorPlayback(($event.target as HTMLSelectElement).value as 'ask' | 'allow')">
        <option value="ask">{{ t('studio.scene.permissionAsk') }}</option>
        <option value="allow">{{ t('studio.scene.permissionAllow') }}</option>
      </select>
    </label>
  </section>
</template>

<style scoped lang="scss">
.scene { display: grid; gap: var(--space-3); padding: var(--space-3); }
header { display: grid; gap: 2px; }
.notes { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.listen ol { margin: 4px 0; padding-left: 18px; li.on { color: var(--accent); font-weight: 600; } }
.questions { display: grid; gap: 4px; p { padding-left: var(--space-2); border-left: 2px solid var(--kind-inference); } }
.row { display: flex; flex-wrap: wrap; gap: 4px; }
</style>
