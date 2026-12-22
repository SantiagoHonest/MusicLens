/**
 * Light navigation state in the URL query, so Back works and a link reopens the same place.
 * Intent and depth changes push a history entry; selection changes replace it; the playhead never touches it.
 */
import { watch } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'
import { INTENTS, useExplorationStore, type Depth, type Intent, type NavigationState } from '@/stores/exploration'

const KEYS = ['v', 'lvl', 'el', 'rg', 'idea', 'ap', 'cmp'] as const

function text(value: LocationQuery[string] | undefined): string | null {
  return typeof value === 'string' && value ? value : null
}

export function parseNavigation(query: LocationQuery): Partial<NavigationState> {
  const intent = text(query.v)
  const depth = Number(text(query.lvl))
  const appearance = Number(text(query.ap))
  const pair = text(query.cmp)?.split(',')
  return {
    intent: INTENTS.includes(intent as Intent) ? (intent as Intent) : 'composition',
    depth: depth >= 1 && depth <= 5 ? (depth as Depth) : 1,
    elementId: text(query.el),
    regionId: text(query.rg),
    ideaId: text(query.idea),
    appearance: Number.isInteger(appearance) && text(query.ap) !== null ? appearance : null,
    compare: pair?.length === 2 ? [pair[0]!, pair[1]!] : null,
  }
}

export function navigationQuery(state: NavigationState): Record<string, string> {
  const query: Record<string, string> = {}
  if (state.intent !== 'composition') query.v = state.intent
  if (state.depth > 1) query.lvl = String(state.depth)
  if (state.elementId) query.el = state.elementId
  if (state.regionId) query.rg = state.regionId
  if (state.ideaId) query.idea = state.ideaId
  if (state.appearance !== null) query.ap = String(state.appearance)
  if (state.compare) query.cmp = state.compare.join(',')
  return query
}

const same = (a: Record<string, unknown>, b: Record<string, unknown>) =>
  KEYS.every((key) => (a[key] ?? null) === (b[key] ?? null))

export function useExplorationUrl() {
  const route = useRoute()
  const router = useRouter()
  const exploration = useExplorationStore()

  /** Read the query once the project is open (element ids belong to its reading). */
  function apply(): void {
    exploration.applyNavigation(parseNavigation(route.query))
  }

  watch(() => exploration.navigation, (state, previous) => {
    const next = navigationQuery(state)
    if (same(next, route.query)) return
    const others = Object.fromEntries(Object.entries(route.query).filter(([key]) => !(KEYS as readonly string[]).includes(key)))
    const push = !previous || state.intent !== previous.intent || state.depth !== previous.depth
    void (push ? router.push : router.replace)({ query: { ...others, ...next } })
  })

  // Back and Forward change the query: bring the navigation along.
  watch(() => route.query, (query) => {
    if (!same(navigationQuery(exploration.navigation), query)) apply()
  })

  return { apply }
}
