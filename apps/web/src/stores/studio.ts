/**
 * Studio state: which workspace and visualizations are open, what is highlighted, the scene stack and the
 * mentor's playback permission. It is persisted per project (PUT /projects/{id}/workspace) and restored on open.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type {
  Catalog, Explanation, Highlight, PaneState, SceneAction, SceneAnnotation, Split, VisualizationSpec, WorkspaceSpec,
} from '@/studio/types'

export type InspectorTab =
  | 'element' | 'relationships' | 'evidence' | 'explanations' | 'learning' | 'experiment' | 'notebook' | 'research' | 'mentor'
export type MentorPlayback = 'ask' | 'allow'

/** Everything a scene may change, so it can be put back exactly. */
export interface StudioSnapshot {
  workspaceId: string
  split: Split
  panes: PaneState[]
  highlights: Highlight[]
  dimOthers: boolean
  annotations: SceneAnnotation[]
  inspectorTab: InspectorTab
  focus: { start: number; end: number } | null
}

/** What the inspector shows of the active scene. */
export interface SceneSummary {
  id: string | null
  title: string
  objective: string
  explanations?: Explanation[]
  questions?: string[]
  actions?: SceneAction[]
}

const PLAYBACK_KEY = 'musiclens.mentorPlayback'
const MAX_SCENE_STACK = 20

export const useStudioStore = defineStore('studio', () => {
  const catalog = ref<Catalog | null>(null)
  const catalogError = ref<string | null>(null)
  const projectId = ref<string | null>(null)
  const workspaceId = ref('arrangement')
  const split = ref<Split>('single')
  const panes = ref<PaneState[]>([])
  const activePane = ref(0)
  const highlights = ref<Highlight[]>([])
  const dimOthers = ref(false)
  const annotations = ref<SceneAnnotation[]>([])
  const inspectorTab = ref<InspectorTab>('element')
  const focus = ref<{ start: number; end: number } | null>(null)
  const sceneStack = ref<{ title: string; snapshot: StudioSnapshot }[]>([])
  const currentScene = ref<SceneSummary | null>(null)
  const mentorPlayback = ref<MentorPlayback>((localStorage.getItem(PLAYBACK_KEY) as MentorPlayback) || 'ask')
  let persistTimer: ReturnType<typeof setTimeout> | undefined

  const workspaces = computed(() => catalog.value?.workspaces ?? [])
  const modes = computed(() => workspaces.value.filter((item) => item.kind === 'mode'))
  const tools = computed(() => workspaces.value.filter((item) => item.kind === 'tool'))
  const currentWorkspace = computed(() => workspaces.value.find((item) => item.id === workspaceId.value) ?? null)
  /** The classic timeline is the arrangement workspace: it keeps its own tracks + detail layout. */
  const isTimelineWorkspace = computed(() => workspaceId.value === 'arrangement')

  async function loadCatalog(): Promise<void> {
    if (catalog.value) return
    try {
      catalog.value = await api.get<Catalog>('/studio/catalog')
      catalogError.value = null
    } catch (error) {
      catalogError.value = (error as Error).message
    }
  }

  function visualization(id: string): VisualizationSpec | null {
    return catalog.value?.visualizations.find((item) => item.id === id) ?? null
  }

  function defaultPane(id: string): PaneState {
    return { visualization: id, mode: visualization(id)?.modes[0] ?? null, params: {} }
  }

  function openWorkspace(id: string): boolean {
    const spec: WorkspaceSpec | undefined = workspaces.value.find((item) => item.id === id)
    if (!spec) return false
    workspaceId.value = id
    split.value = spec.split
    panes.value = spec.panes.map(defaultPane)
    activePane.value = 0
    schedulePersist()
    return true
  }

  /** Open a visualization in a pane: replaces the active pane unless `pane` says otherwise. */
  function openVisualization(id: string, options: { pane?: number; mode?: string | null; params?: Record<string, unknown> } = {}): boolean {
    if (!visualization(id)) return false
    if (isTimelineWorkspace.value) {
      workspaceId.value = 'overview'
      split.value = 'single'
      panes.value = []
    }
    const index = Math.min(options.pane ?? activePane.value, Math.max(panes.value.length, 0))
    const next = { ...defaultPane(id), ...(options.mode ? { mode: options.mode } : {}), params: options.params ?? {} }
    const copy = [...panes.value]
    copy[index] = next
    panes.value = copy
    if (split.value === 'single' && panes.value.length > 1) split.value = 'horizontal'
    activePane.value = index
    schedulePersist()
    return true
  }

  function updatePane(index: number, patch: Partial<PaneState>): void {
    const pane = panes.value[index]
    if (!pane) return
    const copy = [...panes.value]
    copy[index] = { ...pane, ...patch, params: { ...(pane.params ?? {}), ...(patch.params ?? {}) } }
    panes.value = copy
    schedulePersist()
  }

  function closePane(index: number): void {
    panes.value = panes.value.filter((_, i) => i !== index)
    if (panes.value.length <= 1) split.value = 'single'
    activePane.value = 0
    schedulePersist()
  }

  function setLayout(nextSplit: Split, nextPanes?: PaneState[]): void {
    split.value = nextSplit
    if (nextPanes) panes.value = nextPanes.map((pane) => ({ ...defaultPane(pane.visualization), ...pane }))
    if (nextSplit === 'single') panes.value = panes.value.slice(0, 1)
    schedulePersist()
  }

  function setHighlights(items: Highlight[], dim = dimOthers.value): void {
    highlights.value = items
    dimOthers.value = dim
  }

  function clearHighlights(): void {
    highlights.value = []
    dimOthers.value = false
    annotations.value = []
  }

  /** A plain copy (reactive proxies cannot go through structuredClone; the state is JSON by design). */
  function snapshot(): StudioSnapshot {
    return JSON.parse(JSON.stringify({
      workspaceId: workspaceId.value, split: split.value, panes: panes.value, highlights: highlights.value,
      dimOthers: dimOthers.value, annotations: annotations.value, inspectorTab: inspectorTab.value, focus: focus.value,
    }))
  }

  function applySnapshot(state: StudioSnapshot): void {
    workspaceId.value = state.workspaceId
    split.value = state.split
    panes.value = state.panes
    highlights.value = state.highlights
    dimOthers.value = state.dimOthers
    annotations.value = state.annotations
    inspectorTab.value = state.inspectorTab
    focus.value = state.focus
    schedulePersist()
  }

  /** Remember the view before a scene changes it; the stack is bounded. */
  function pushScene(title: string): void {
    sceneStack.value = [...sceneStack.value, { title, snapshot: snapshot() }].slice(-MAX_SCENE_STACK)
  }

  function restoreScene(): boolean {
    const last = sceneStack.value.at(-1)
    if (!last) return false
    sceneStack.value = sceneStack.value.slice(0, -1)
    applySnapshot(last.snapshot)
    currentScene.value = null
    return true
  }

  function setMentorPlayback(value: MentorPlayback): void {
    mentorPlayback.value = value
    localStorage.setItem(PLAYBACK_KEY, value)
  }

  // --- Persistence per project -----------------------------------------------------------------

  function schedulePersist(): void {
    if (!projectId.value) return
    clearTimeout(persistTimer)
    persistTimer = setTimeout(() => void persist(), 800)
  }

  async function persist(): Promise<void> {
    if (!projectId.value) return
    const state = { ...snapshot(), currentScene: currentScene.value }
    try {
      await api.put(`/projects/${projectId.value}/workspace`, state)
    } catch (error) {
      console.warn('Workspace state was not saved', error)
    }
  }

  /** Open a project: restore its saved studio state, or start in the arrangement. */
  async function openProject(id: string): Promise<void> {
    projectId.value = null
    sceneStack.value = []
    currentScene.value = null
    clearHighlights()
    focus.value = null
    await loadCatalog()
    let saved: Partial<StudioSnapshot> & { currentScene?: typeof currentScene.value } = {}
    try {
      saved = await api.get(`/projects/${id}/workspace`)
    } catch (error) {
      console.warn('Workspace state could not be read', error)
    }
    if (saved.workspaceId && workspaces.value.some((item) => item.id === saved.workspaceId)) {
      workspaceId.value = saved.workspaceId
      split.value = saved.split ?? 'single'
      panes.value = (saved.panes ?? []).filter((pane) => visualization(pane.visualization))
      inspectorTab.value = saved.inspectorTab ?? 'element'
      focus.value = saved.focus ?? null
      currentScene.value = saved.currentScene ?? null
    } else {
      workspaceId.value = 'arrangement'
      split.value = 'single'
      panes.value = []
    }
    projectId.value = id
  }

  return {
    catalog, catalogError, projectId, workspaceId, split, panes, activePane, highlights, dimOthers, annotations,
    inspectorTab, focus, sceneStack, currentScene, mentorPlayback,
    workspaces, modes, tools, currentWorkspace, isTimelineWorkspace,
    loadCatalog, visualization, openWorkspace, openVisualization, updatePane, closePane, setLayout, setHighlights,
    clearHighlights, snapshot, applySnapshot, pushScene, restoreScene, setMentorPlayback, schedulePersist, persist,
    openProject,
  }
})
