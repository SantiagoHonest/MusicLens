/** The studio shell against a real local server: every workspace opens its labs with real analyses. */
import { expect, test, type Page } from '@playwright/test'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'

const FIXTURES = resolve(import.meta.dirname, '../../../fixtures/generated')
const AUDIO = `${FIXTURES}/aba/mix.wav`
const MIDI = `${FIXTURES}/aba/reference.mid`
const SHOTS = process.env.SHOTS_DIR

test.skip(!existsSync(AUDIO), 'Run `make fixtures` first')

async function importSong(page: Page, path: string, title: string): Promise<string> {
  await page.goto('/')
  await page.getByRole('button', { name: 'Importar canción' }).first().click()
  await page.getByTestId('file-input').setInputFiles(path)
  await page.getByRole('textbox', { name: 'Título', exact: true }).fill(title)
  await page.getByText('Ligero').click()
  await page.getByRole('button', { name: 'Importar y analizar' }).click()
  await expect(page).toHaveURL(/\/song\//)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })
  return page.url().split('/song/')[1]!
}

test('every workspace renders its labs without errors', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => message.type() === 'error' && errors.push(message.text()))
  page.on('response', async (response) => {
    if (response.status() >= 400) errors.push(`${response.status()} ${response.url()} ${await response.text().catch(() => '')}`)
  })
  await page.setViewportSize({ width: 1440, height: 900 })
  const source = existsSync(MIDI) ? MIDI : AUDIO
  await importSong(page, source, 'Estudio Studio')

  // Songs open in «Composición»; the tools by question live in «Laboratorio».
  await page.getByTestId('intent-lab').click()
  const rail = page.getByRole('navigation', { name: 'Laboratorio: herramientas por pregunta' })
  const workspaces = ['Visión general', 'Análisis profundo', 'Comparar', 'Diseño sonoro', 'Experimentar', 'Aprendizaje guiado',
    'Anatomía', 'Capas', 'Armonía', 'Voces', 'Ritmo', 'Motivos', 'Energía', 'Notas']
  for (const name of workspaces) {
    await rail.getByRole('button', { name, exact: true }).click()
    await expect(page.locator('.lab').first()).toBeVisible()
    await expect(page.getByText('Calculando…')).toHaveCount(0, { timeout: 30_000 })
    await expect(page.locator('.lab .notice.error')).toHaveCount(0)
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/studio-${name.replace(/\s+/g, '-').toLowerCase()}.png` })
  }
  await rail.getByRole('button', { name: 'Arreglo', exact: true }).click()
  await expect(page.getByRole('list', { name: 'Acordes' })).toBeVisible()
  expect(errors.filter((text) => !text.includes('favicon'))).toEqual([])
})

test('a scene sent through the bus is applied, then restored', async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const projectId = await importSong(page, AUDIO, 'Escena E2E')
  const token = (await (await request.get('/api/v1/token')).json()).token as string
  await page.waitForTimeout(800)
  const result = request.post('/api/v1/tools/present_analysis', {
    headers: { 'x-musiclens-token': token },
    data: { arguments: { presentation: {
      projectId, title: 'Mira la energía', workspace: 'energy', region: { start: 0, end: 10 },
      highlights: [{ start: 2, end: 6, label: 'Subida' }], explanations: [{ text: 'La intensidad sube', kind: 'fact' }],
    } } },
  })
  await expect(page.getByText('Mira la energía').first()).toBeVisible({ timeout: 15_000 })
  const body = await (await result).json()
  expect(body.presented ?? body.delivered).toBe(true)
  await expect(page.getByText('La intensidad sube')).toBeVisible()
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/studio-scene.png` })
  await page.getByRole('button', { name: 'Volver a la vista anterior' }).first().click()
  await expect(page.getByText('Mira la energía')).toHaveCount(0)
})
