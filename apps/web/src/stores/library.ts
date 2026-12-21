import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { API, api, upload } from '@/api/client'
import type { Capabilities, Job, Preferences, Profile, Project } from '@/api/types'

export interface Filters { query: string; artist: string; status: string; tag: string; order: string }

const ACTIVE = ['queued', 'running']

export const useLibraryStore = defineStore('library', () => {
  const projects = ref<Project[]>([])
  const jobs = ref<Job[]>([])
  const loaded = ref(false)
  const connected = ref(true)
  const capabilities = ref<Capabilities | null>(null)
  const preferences = ref<Preferences>({ mentorModel: null, mcpEnabled: true, defaultProfile: 'standard' })
  const filters = ref<Filters>({ query: '', artist: '', status: '', tag: '', order: 'recent' })
  let stream: EventSource | null = null
  let pollTimer: ReturnType<typeof setInterval> | null = null

  const artists = computed(() => [...new Set(projects.value.map((p) => p.artist).filter(Boolean) as string[])].sort())
  const tags = computed(() => [...new Set(projects.value.flatMap((p) => p.tags))].sort())
  const recent = computed(() =>
    [...projects.value].filter((p) => p.openedAt).sort((a, b) => b.openedAt!.localeCompare(a.openedAt!)).slice(0, 5),
  )
  const activeJobs = computed(() => jobs.value.filter((job) => ACTIVE.includes(job.status)))

  function jobFor(projectId: string): Job | undefined {
    return jobs.value.find((job) => job.projectId === projectId)
  }

  async function loadProjects(): Promise<void> {
    const { query, artist, status, tag, order } = filters.value
    projects.value = await api.get<Project[]>('/projects', { q: query, artist, status, tag, order })
    loaded.value = true
  }

  async function loadSystem(): Promise<void> {
    ;[capabilities.value, preferences.value] = await Promise.all([
      api.get<Capabilities>('/capabilities'),
      api.get<Preferences>('/preferences'),
    ])
  }

  async function savePreferences(changes: Partial<Preferences>): Promise<void> {
    preferences.value = await api.patch<Preferences>('/preferences', changes)
  }

  /** Live job updates over SSE, with polling while the stream is down. */
  function watchJobs(): void {
    stream?.close()
    stream = new EventSource(`${API}/jobs/stream`)
    stream.onmessage = (event) => {
      connected.value = true
      stopPolling()
      applyJobs(JSON.parse(event.data))
    }
    stream.onerror = () => {
      connected.value = false
      startPolling()
    }
  }

  function startPolling(): void {
    pollTimer ??= setInterval(async () => {
      try {
        applyJobs(await api.get<Job[]>('/jobs'))
        connected.value = true
      } catch {
        connected.value = false
      }
    }, 2000)
  }

  function stopPolling(): void {
    if (pollTimer) clearInterval(pollTimer)
    pollTimer = null
  }

  function applyJobs(next: Job[]): void {
    const finished = next.filter((job) => {
      const previous = jobs.value.find((item) => item.id === job.id)
      return previous && ACTIVE.includes(previous.status) && !ACTIVE.includes(job.status)
    })
    jobs.value = next
    const known = new Set(projects.value.map((p) => p.id))
    if (finished.length || next.some((job) => job.projectId && !known.has(job.projectId))) void loadProjects()
    if (finished.some((job) => job.kind === 'download')) void loadSystem()
    for (const project of projects.value) {
      const job = jobFor(project.id)
      if (job && ACTIVE.includes(job.status)) project.analysisStatus = job.status
    }
  }

  async function importFile(
    file: File, details: { title: string; artist: string; profile: Profile; recorded?: boolean; analyse?: boolean; importSource?: string; researchSessionId?: string },
    onProgress: (share: number) => void,
  ): Promise<Project> {
    const form = new FormData()
    form.append('file', file)
    form.append('title', details.title)
    form.append('artist', details.artist)
    form.append('profile', details.profile)
    form.append('recorded', String(Boolean(details.recorded)))
    form.append('analyse', String(details.analyse ?? true))
    if (details.importSource) form.append('import_source', details.importSource)
    if (details.researchSessionId) form.append('research_session_id', details.researchSessionId)
    const project = await upload<Project>('/projects/import', form, onProgress)
    await loadProjects()
    return project
  }

  async function updateProject(id: string, changes: Partial<Pick<Project, 'title' | 'artist' | 'tags'>>): Promise<void> {
    const updated = await api.patch<Project>(`/projects/${id}`, changes)
    projects.value = projects.value.map((p) => (p.id === id ? updated : p))
  }

  /** Replace one project after its descriptive data changed elsewhere (identity dialog). */
  async function refreshProject(id: string): Promise<Project> {
    const fresh = await api.get<Project>(`/projects/${id}`)
    projects.value = projects.value.map((p) => (p.id === id ? fresh : p))
    return fresh
  }

  async function deleteProject(id: string): Promise<void> {
    await api.remove(`/projects/${id}`)
    projects.value = projects.value.filter((p) => p.id !== id)
  }

  async function analyse(id: string, profile: Profile, stages: string[] = []): Promise<Job> {
    const job = await api.post<Job>(`/projects/${id}/analysis`, { profile, stages })
    jobs.value = [job, ...jobs.value]
    return job
  }

  async function cancel(jobId: string): Promise<void> {
    await api.post(`/jobs/${jobId}/cancel`)
  }

  async function downloadModel(modelId: string): Promise<void> {
    const job = await api.post<Job>(`/models/${modelId}/download`, { consent: true })
    jobs.value = [job, ...jobs.value.filter((j) => j.id !== job.id)]
  }

  return {
    projects, jobs, loaded, connected, capabilities, preferences, filters, artists, tags, recent, activeJobs,
    jobFor, loadProjects, loadSystem, savePreferences, watchJobs, importFile, updateProject, refreshProject, deleteProject,
    analyse, cancel, downloadModel,
  }
})
