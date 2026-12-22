/**
 * Contextual help, the integrated manual and the listening companion against a real local server.
 * With MANUAL_SHOTS=1 it also writes the manual's real screenshots to public/manual/shots (make manual-shots).
 */
import { expect, test, type Page } from '@playwright/test'
import { existsSync, mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

const FIXTURES = resolve(import.meta.dirname, '../../../fixtures/generated')
const PEDAGOGY = `${FIXTURES}/pedagogy/reference.mid`
const SWEEP = `${FIXTURES}/timbre_sweep/mix.wav`
const SHOTS = resolve(import.meta.dirname, '../public/manual/shots')
const capture = process.env.MANUAL_SHOTS === '1'

test.skip(!existsSync(PEDAGOGY), 'Run `make fixtures` first')

async function importSong(page: Page, path: string, title: string): Promise<string> {
  await page.goto('/')
  await page.getByRole('button', { name: 'Importar canción' }).first().click()
  await page.getByTestId('file-input').setInputFiles(path)
  await page.getByRole('textbox', { name: 'Título', exact: true }).fill(title)
  await page.getByText('Ligero').click()
  await page.getByRole('button', { name: 'Importar y analizar' }).click()
  await expect(page).toHaveURL(/\/song\//)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })
  const id = page.url().split('/song/')[1]!.split(/[?#]/)[0]!
  await page.getByTestId('intent-lab').click()
  return id
}

async function settle(page: Page): Promise<void> {
  await expect(page.getByText('Calculando…')).toHaveCount(0, { timeout: 30_000 })
  await page.waitForTimeout(500)
}

async function shot(page: Page, name: string): Promise<void> {
  if (capture) await page.screenshot({ path: `${SHOTS}/${name}.jpg`, type: 'jpeg', quality: 80 })
}

/** Songs open in «Composición»: the lab rail appears after choosing «Laboratorio». */
async function rail(page: Page) {
  if (await page.getByTestId('intent-lab').getAttribute('aria-selected') !== 'true') await page.getByTestId('intent-lab').click()
  return page.getByRole('navigation', { name: 'Laboratorio: herramientas por pregunta' })
}

function sections(page: Page) {
  return page.getByRole('list', { name: 'Secciones' }).getByRole('listitem')
}

test.beforeAll(() => {
  if (capture) mkdirSync(SHOTS, { recursive: true })
})

test('right click opens musical actions and keeps the browser menu where it belongs', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await importSong(page, PEDAGOGY, 'Ayuda contextual')
  await settle(page)

  const section = sections(page).nth(1)
  await section.click({ button: 'right' })
  const menu = page.getByTestId('context-menu')
  await expect(menu).toBeVisible()
  for (const action of ['¿Qué es esto?', 'Escuchar', 'Comparar', 'Investigar', 'Guardar hallazgo']) {
    await expect(menu.getByRole('menuitem', { name: action })).toBeVisible()
  }
  await expect(menu.getByRole('menuitem').first()).toBeFocused()
  await shot(page, 'context-menu')
  await page.keyboard.press('Escape')
  await expect(menu).toBeHidden()
  // Esc closed the menu only: the rest of the workspace kept its state.
  await expect(page.getByRole('list', { name: 'Secciones' })).toBeVisible()

  // Shift keeps the browser's menu, and so do fields: the page does not cancel those events.
  await section.click({ button: 'right', modifiers: ['Shift'] })
  await expect(menu).toBeHidden()
  const prevented = await page.evaluate(() => {
    const input = document.querySelector('input') as HTMLInputElement
    const event = new MouseEvent('contextmenu', { bubbles: true, cancelable: true })
    input.dispatchEvent(event)
    return event.defaultPrevented
  })
  expect(prevented).toBe(false)

  // «¿Qué es esto?» explains the band in place.
  await section.click({ button: 'right' })
  await menu.getByRole('menuitem', { name: '¿Qué es esto?' }).click()
  await expect(page.getByTestId('help-popover')).toContainText('Banda de secciones')
  await page.keyboard.press('Escape')

  // A layer that only has audio from the mix cannot be isolated: the item says why.
  const header = page.locator('[data-ctx-track]').first()
  await header.click({ button: 'right' })
  await expect(menu.getByRole('menuitem', { name: /Aislar|Quitar aislamiento/ })).toBeVisible()
  await page.keyboard.press('Escape')
})

test('help mode explains controls without acting, and the manual opens tools in the project', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const projectId = await importSong(page, PEDAGOGY, 'Manual integrado')
  await settle(page)

  await page.keyboard.press('?')
  await expect(page.getByTestId('help-banner')).toBeVisible()
  const loop = page.locator('[data-help="control.loop"]')
  await loop.hover()
  await expect(page.getByTestId('help-popover')).toContainText('Bucle')
  await shot(page, 'help-mode')
  // In help mode a click on a section explains it instead of selecting it.
  await sections(page).nth(1).click()
  await expect(page.getByTestId('help-popover')).toContainText('Banda de secciones')
  await page.keyboard.press('Escape')
  await page.keyboard.press('Escape')
  await expect(page.getByTestId('help-banner')).toBeHidden()

  await page.goto(`/manual?project=${projectId}`)
  await expect(page.getByRole('heading', { name: 'Cómo leer cada gráfica' })).toBeVisible()
  await page.getByTestId('manual-search').fill('sincopa')
  await page.getByRole('button', { name: /Microscopio rítmico/ }).click()
  await expect(page).toHaveURL(/#chart\.rhythm$/)
  const rhythm = page.locator('article[id="chart.rhythm"]')
  await expect(rhythm).toBeInViewport()
  await rhythm.getByRole('button', { name: 'Abrir herramienta' }).click()
  await expect(page).toHaveURL(new RegExp(`/song/${projectId}(\\?|$)`))
  await expect(page.locator('.lab[data-help="chart.rhythm"]')).toBeVisible()
})

test('the tour and the listening companion keep the listening state across an investigation', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await importSong(page, PEDAGOGY, 'Recorrido y escucha')
  await settle(page)
  await shot(page, 'workspace')

  for (const [name, file] of [['Visión general', 'x-ray'], ['Descubrimientos', 'insights'], ['Relato de la pieza', 'story'],
    ['Relaciones entre capas', 'relationships'], ['Capas', 'weave'], ['Armonía', 'harmony'], ['Ritmo', 'rhythm']] as const) {
    await (await rail(page)).getByRole('button', { name, exact: true }).click()
    await expect(page.locator('.lab').first()).toBeVisible()
    await settle(page)
    await expect(page.locator('.lab .notice.error')).toHaveCount(0)
    await shot(page, file)
  }

  await page.getByTestId('rail-tour').click()
  await page.locator('[data-path="recorrido"]').click()
  await expect(page.locator('.stop').first()).toBeVisible({ timeout: 15_000 })
  await settle(page)
  await shot(page, 'tour')

  await page.getByTestId('rail-listen').click()
  await page.locator('[data-preset="development"]').click()
  const card = page.getByRole('article', { name: 'Comentario de la escucha' })
  await page.getByRole('button', { name: 'Comentario siguiente' }).first().click()
  await expect(card).toBeVisible({ timeout: 15_000 })
  await shot(page, 'companion')
  const before = await page.locator('.clock strong').textContent()
  await card.getByRole('button', { name: 'Investigar' }).click()
  await expect(page.getByTestId('continue-listening')).toBeVisible()
  await settle(page)
  await shot(page, 'companion-focus')
  await page.getByTestId('continue-listening').click()
  await expect(page.getByTestId('continue-listening')).toBeHidden()
  await expect(page.locator('.clock strong')).toHaveText(before ?? '')
})

test('sound evolution and the Connect settings, for the manual', async ({ page }) => {
  test.skip(!capture || !existsSync(SWEEP), 'Only when capturing the manual')
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await page.waitForTimeout(500)
  await importSong(page, SWEEP, 'Barrido tímbrico')
  await (await rail(page)).getByRole('button', { name: 'Diseño sonoro', exact: true }).click()
  await settle(page)
  await shot(page, 'sound')
  await page.goto('/')
  await page.waitForTimeout(600)
  await shot(page, 'library')
  await page.goto('/settings')
  await page.getByText('MusicLens Connect · SynthMate').first().scrollIntoViewIfNeeded()
  await page.waitForTimeout(500)
  await shot(page, 'settings-connect')
})

test('the mentor opens a listening script in the window and the answer reports the real acknowledgement', async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const projectId = await importSong(page, PEDAGOGY, 'Escucha dirigida')
  await settle(page)
  const token = (await (await request.get('/api/v1/token')).json()).token as string
  const headers = { 'x-musiclens-token': token }
  // The window publishes what it shows a moment after loading; the bus only targets a window showing the song.
  await expect.poll(async () => (await (await request.post('/api/v1/tools/get_workspace_state', {
    headers, data: { arguments: {} },
  })).json()).projectId).toBe(projectId)
  const created = await (await request.post('/api/v1/tools/create_listening_script', {
    headers, data: { arguments: { projectId, preset: 'layers' } },
  })).json()
  const scriptId = created.script.id as string
  const started = await (await request.post('/api/v1/tools/start_listening_session', {
    headers, data: { arguments: { scriptId, play: true } },
  })).json()
  expect(started.persisted).toBe(true)
  expect(started.delivered).toBe(true)
  // Mentor playback is not allowed by default: the window prepared it and nothing sounds.
  expect(started.status).toBe('prepared')
  await expect(page.getByText('Reconocer capas').first()).toBeVisible()
  await expect(page.locator('.play[aria-label="Reproducir"]')).toBeVisible()
  await expect.poll(async () => (await (await request.post('/api/v1/tools/get_listening_session_state', {
    headers, data: { arguments: {} },
  })).json()).listeningSession).toMatchObject({ scriptId, mode: 'flow' })
})
