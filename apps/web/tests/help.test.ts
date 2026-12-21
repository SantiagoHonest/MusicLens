import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/client', () => ({
  API: '/api/v1',
  api: { get: vi.fn(async () => []), post: vi.fn(async () => ({})), put: vi.fn(), patch: vi.fn(async () => ({})), remove: vi.fn() },
}))

const { isEmpty, keepNativeMenu, readContext, regionOf } = await import('@/help/context')
const { actionsFor, availability } = await import('@/help/actions')
const { registerBuiltinActions } = await import('@/help/builtinActions')
const { useSongStore } = await import('@/stores/song')
const { useHelpStore } = await import('@/stores/help')

function rightClick(target: Element, init: MouseEventInit = {}): MouseEvent {
  const event = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, ...init })
  Object.defineProperty(event, 'target', { value: target })
  return event
}

function mount(html: string): HTMLElement {
  document.body.innerHTML = html
  return document.body
}

describe('native context menu is kept where the browser owns it', () => {
  it('in fields, links, marked regions and with Shift', () => {
    const root = mount(`
      <div data-help="control.track"><input id="field" /><a id="link" href="/x">x</a>
      <canvas id="piano" data-native-menu></canvas><span id="plain">Bajo</span></div>`)
    expect(keepNativeMenu(rightClick(root.querySelector('#field')!))).toBe(true)
    expect(keepNativeMenu(rightClick(root.querySelector('#link')!))).toBe(true)
    expect(keepNativeMenu(rightClick(root.querySelector('#piano')!))).toBe(true)
    expect(keepNativeMenu(rightClick(root.querySelector('#plain')!, { shiftKey: true }))).toBe(true)
    expect(keepNativeMenu(rightClick(root.querySelector('#plain')!))).toBe(false)
  })

  it('on selected text under the pointer', () => {
    const root = mount('<p id="text">Una frase que el usuario selecciona</p>')
    const text = root.querySelector('#text')!
    const range = document.createRange()
    range.selectNodeContents(text)
    window.getSelection()!.removeAllRanges()
    window.getSelection()!.addRange(range)
    expect(keepNativeMenu(rightClick(text))).toBe(true)
    window.getSelection()!.removeAllRanges()
    expect(keepNativeMenu(rightClick(text))).toBe(false)
  })
})

describe('musical context', () => {
  it('collects the nearest declared values up the tree', () => {
    const root = mount(`
      <section data-help="chart.weave" data-ctx-track="pad">
        <div data-ctx-start="12" data-ctx-end="20" data-ctx-label="Sección B"><b id="leaf" data-ctx-track="bass">x</b></div>
      </section>`)
    const context = readContext(root.querySelector('#leaf'))
    expect(context).toEqual({ help: 'chart.weave', trackKey: 'bass', start: 12, end: 20, label: 'Sección B' })
    expect(regionOf(context)).toEqual({ start: 12, end: 20 })
    expect(isEmpty(readContext(mount('<p id="none">x</p>').querySelector('#none')))).toBe(true)
  })

  it('ignores empty or inverted regions', () => {
    expect(regionOf({ start: 5, end: 5 })).toBeNull()
    expect(regionOf({ start: 8, end: 2 })).toBeNull()
  })
})

describe('context actions', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    registerBuiltinActions()
    const song = useSongStore()
    song.project = { id: 'p', duration: 60 } as typeof song.project
    song.tracks = [
      { key: 'bass', label: 'Bajo', hasAudio: true },
      { key: 'pad', label: 'Pad', hasAudio: false },
    ] as typeof song.tracks
  })

  it('offers the musical actions in a stable order for a track region', () => {
    const ids = actionsFor({ help: 'control.track', trackKey: 'bass', start: 10, end: 20 }).map((action) => action.id)
    expect(ids).toEqual(['what-is', 'listen', 'isolate', 'compare', 'investigate', 'ask-mentor', 'save-finding'])
  })

  it('says why a layer cannot be isolated instead of faking it', () => {
    const context = { trackKey: 'pad' }
    const isolate = actionsFor(context).find((action) => action.id === 'isolate')!
    expect(availability(isolate, context)).toBe('manual.help.reasons.noIsolation')
    const bass = { trackKey: 'bass' }
    expect(availability(actionsFor(bass).find((action) => action.id === 'isolate')!, bass)).toBe(true)
  })

  it('offers only help where nothing musical is declared, and nothing for unknown topics', () => {
    useSongStore().project = null
    expect(actionsFor({ help: 'chart.x-ray' }).map((action) => action.id)).toEqual(['what-is'])
    expect(actionsFor({ help: 'chart.unknown' })).toEqual([])
  })

  it('«¿Qué es esto?» opens the topic and «Preguntar al mentor» prepares a question without sending it', async () => {
    const help = useHelpStore()
    const context = { help: 'control.sections', start: 10, end: 20, label: 'Sección B' }
    await actionsFor(context).find((action) => action.id === 'what-is')!.run(context, { x: 5, y: 5 })
    expect(help.topic).toMatchObject({ id: 'control.sections', pinned: true })
    await actionsFor(context).find((action) => action.id === 'ask-mentor')!.run(context, { x: 5, y: 5 })
    expect(help.mentorDraft).toContain('«Sección B»')
  })

  it('Esc closes the innermost layer first', () => {
    const help = useHelpStore()
    help.toggleHelpMode(true)
    help.showTopic('control.loop', { x: 0, y: 0 })
    help.openMenu({ trackKey: 'bass' }, { x: 0, y: 0 })
    expect(help.closeTop()).toBe(true)
    expect(help.menu).toBeNull()
    expect(help.helpMode).toBe(true)
    help.closeTop()
    help.closeTop()
    expect(help.helpMode).toBe(false)
    expect(help.closeTop()).toBe(false)
  })
})
