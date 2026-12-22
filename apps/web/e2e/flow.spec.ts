/** The main study flow against a real local server. Requires `make fixtures`. */
import { expect, test, type Page } from '@playwright/test'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'

const FIXTURES = resolve(import.meta.dirname, '../../../fixtures/generated')
const AUDIO = `${FIXTURES}/aba/mix.wav`
const MIDI = `${FIXTURES}/piano_chords/reference.mid`
const SHOTS = process.env.SHOTS_DIR

test.skip(!existsSync(AUDIO), 'Run `make fixtures` first')

async function importFile(page: Page, path: string, title: string): Promise<void> {
  await page.goto('/')
  await page.getByRole('button', { name: 'Importar canción' }).first().click()
  await page.getByTestId('file-input').setInputFiles(path)
  await page.getByRole('textbox', { name: 'Título', exact: true }).fill(title)
  await page.getByText('Ligero').click()
  await page.getByRole('button', { name: 'Importar y analizar' }).click()
  await expect(page).toHaveURL(/\/song\//)
}

/** Waits for the analysis, then opens «Laboratorio»: these journeys study the technical timeline. */
async function waitForAnalysis(page: Page): Promise<void> {
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })
  await page.getByTestId('intent-lab').click()
}

test('import, analyse and study an audio file', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await importFile(page, AUDIO, 'Estudio E2E')
  // A fresh run should reveal its transitions without a reload.
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })
  await page.getByRole('button', { name: 'Escuchar el cambio' }).click({ timeout: 10_000 })
  await page.getByTestId('return-context').click()
  await page.getByRole('button', { name: 'Ver qué cambia' }).click()
  await expect(page.locator('.region[aria-pressed="true"]')).toHaveCount(1)
  await page.getByRole('button', { name: 'Cerrar detalle' }).click()
  await page.getByTestId('intent-lab').click()

  // Sections and chords come from the real pipeline.
  const sectionB = page.getByRole('listitem', { name: /Sección B/ })
  await expect(sectionB).toBeVisible()
  await sectionB.click()
  await expect(page.getByText('Capas activas')).toBeVisible()

  // Transport: playback moves the clock.
  await page.getByRole('button', { name: 'Reproducir' }).click()
  await page.waitForTimeout(1500)
  await page.getByRole('button', { name: 'Pausa' }).click()
  const clock = await page.getByRole('toolbar').locator('.clock strong').textContent()
  expect(clock).not.toBe('0:00.0')

  // Harmony detail from a chord of the band.
  await page.getByRole('list', { name: 'Acordes' }).getByRole('listitem').nth(2).click()
  await expect(page.getByRole('tab', { name: 'Armonía' })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByText('Corregir acorde')).toBeVisible()

  // Compare A with B.
  await page.getByRole('tab', { name: 'Comparar' }).click()
  await page.getByLabel('Región A').selectOption({ index: 1 })
  await page.getByLabel('Región B').selectOption({ index: 2 })
  await expect(page.getByText('Aparece en B', { exact: true })).toBeVisible()
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/e2e-compare.png` })

  // A study note is stored and listed.
  await page.getByRole('tab', { name: 'Notas' }).click()
  await page.getByPlaceholder('Escribe qué oyes en este rango…').fill('El bajo cambia de registro en B')
  await page.getByRole('button', { name: 'Guardar' }).click()
  await expect(page.getByText('El bajo cambia de registro en B')).toBeVisible()

  // Without Ollama the mentor explains how to enable it instead of failing.
  await page.getByRole('tab', { name: 'Mentor' }).click()
  await expect(page.getByText('Sin mentor local')).toBeVisible()

  // Export JSON.
  await page.getByRole('button', { name: 'Exportar' }).click()
  await page.getByText('JSON', { exact: true }).click()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Descargar' }).click()
  expect((await download).suggestedFilename()).toMatch(/\.json$/)

  expect(errors).toEqual([])
})

test('a MIDI project can be edited and the edit undone', async ({ page }) => {
  await importFile(page, MIDI, 'Acordes E2E')
  await waitForAnalysis(page)
  await expect(page.getByText('Audio sintetizado a partir del MIDI').first()).toBeVisible()

  await page.getByRole('tab', { name: 'Piano roll' }).click()
  await page.getByRole('button', { name: 'Editar notas' }).click()
  const roll = page.locator('.piano canvas')
  const box = (await roll.boundingBox())!
  await roll.dblclick({ position: { x: box.width * 0.5, y: 6 } })
  const undo = page.getByRole('button', { name: 'Deshacer' })
  await expect(undo).toBeEnabled()
  await undo.click()
  await expect(undo).toBeDisabled()
})

test('library search and keyboard reach', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('row').nth(1)).toBeVisible()
  await page.getByPlaceholder('Buscar por título o artista').fill('no-existe')
  await expect(page.getByText('Ninguna canción coincide')).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.locator(':focus')).toBeVisible()
})
