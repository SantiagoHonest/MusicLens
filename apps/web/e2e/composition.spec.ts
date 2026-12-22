import { expect, test, type Page } from '@playwright/test'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'

// The redesign's functional journeys on a synthetic project (a MIDI fixture, not a recording).
const PEDAGOGY = resolve(import.meta.dirname, '../../../fixtures/generated/pedagogy/reference.mid')

test.skip(!existsSync(PEDAGOGY), 'Run `make fixtures` first')

async function importSong(page: Page, title: string): Promise<string> {
  await page.goto('/')
  await page.getByRole('button', { name: 'Importar canción' }).first().click()
  await page.getByTestId('file-input').setInputFiles(PEDAGOGY)
  await page.getByRole('textbox', { name: 'Título', exact: true }).fill(title)
  await page.getByText('Ligero').click()
  await page.getByRole('button', { name: 'Importar y analizar' }).click()
  await expect(page).toHaveURL(/\/song\//)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })
  return page.url().split('/song/')[1]!.split(/[?#]/)[0]!
}

function lanes(page: Page) {
  return page.getByTestId('composition-map').locator('.lane-label')
}

function regions(page: Page) {
  return page.getByRole('list', { name: 'Regiones' }).getByRole('listitem')
}

test('from the map to the notes and back, listening in context, without losing the music', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('response', async (response) => {
    if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`)
  })
  await page.setViewportSize({ width: 1440, height: 900 })
  await importSong(page, 'Recorrido semántico')

  // The song opens on the composition map: structure first, no notes yet.
  await expect(page.getByTestId('intent-composition')).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByTestId('composition-map')).toBeVisible()
  await expect(lanes(page).first()).toBeVisible()
  await expect(page.locator('.piano canvas')).toHaveCount(0)

  const close = page.getByRole('button', { name: 'Cerrar detalle' })
  await expect(close).toBeHidden()
  await page.getByRole('button', { name: 'Resumen', exact: true }).click()
  await close.click()
  const layers = page.getByRole('button', { name: 'Capas y guía' })
  await layers.click()
  const harmony = page.locator('.layers').getByText('Armonía', { exact: true })
  await expect(harmony).toHaveAttribute('aria-pressed', 'false')
  await harmony.click()
  await page.getByRole('button', { name: 'Vista sencilla' }).click()
  await expect(harmony).toHaveAttribute('aria-pressed', 'false')
  await layers.click()

  // Selecting an element never stops the music.
  await page.getByRole('button', { name: 'Reproducir' }).click()
  await lanes(page).first().click()
  const original = (await lanes(page).first().locator('title').textContent()) ?? ''
  await expect(page.getByRole('button', { name: 'Pausa' })).toBeVisible()
  await page.getByRole('button', { name: 'Pausa' }).click()

  // Listen once to the selection, then go back to the previous context.
  await page.getByTestId('listen-once').first().click()
  await expect(page.getByTestId('return-context')).toBeVisible()
  await page.getByTestId('return-context').click()
  await expect(page.getByTestId('return-context')).toBeHidden()

  // Depth: notes, then evidence, then back to the element.
  await page.getByRole('button', { name: 'Notas →' }).click()
  const crumbs = page.getByRole('navigation', { name: 'Nivel de detalle' })
  await expect(crumbs).toContainText('Notas')
  await page.getByRole('button', { name: 'Evidencia →' }).click()
  await expect(page.getByRole('heading', { name: 'Representaciones técnicas' })).toBeVisible()
  await crumbs.getByRole('button', { name: original, exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Representaciones técnicas' })).toBeHidden()

  // A correction is an overlay: rename, then undo.
  await page.getByRole('button', { name: 'Renombrar' }).click()
  await page.getByRole('textbox', { name: 'Renombrar' }).fill('Línea de prueba')
  await page.getByRole('textbox', { name: 'Renombrar' }).press('Enter')
  await expect(lanes(page).first().locator('title')).toHaveText('Línea de prueba')
  await page.keyboard.press('ControlOrMeta+z')
  await expect(lanes(page).first().locator('title')).toHaveText(original)

  // Two regions compared, with A/B listening.
  if (await regions(page).count() > 1) {
    await regions(page).nth(1).click()
    await page.getByRole('button', { name: 'Comparar con la anterior' }).click()
    await expect(page.getByTestId('listen-ab')).toBeVisible()
    await expect(page.getByText(/Permanece|Cambia|Aparece|Regresa|Desaparece|Indeterminado/).first()).toBeVisible()
  }
  expect(errors).toEqual([])
})

test('views keep the selection, the URL restores them, and the lab leads back to the map', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await importSong(page, 'Vistas y contexto')

  // Keyboard: a lane is reachable and Enter selects it.
  // The reading may repaint once after the analysis: retry until the focused lane takes the key.
  await expect(async () => {
    await lanes(page).first().focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(/el=el-\d+/, { timeout: 1000 })
  }).toPass({ timeout: 20_000 })
  // Arrows walk its appearances without moving the playhead.
  await page.keyboard.press('ArrowRight')
  await expect(page).toHaveURL(/ap=0/)
  await expect(page.locator('.clock strong')).toHaveText('0:00.0')
  const selected = new URL(page.url()).searchParams.get('el')

  for (const intent of ['voices', 'language'] as const) {
    await page.getByTestId(`intent-${intent}`).click()
    await expect(page.getByTestId(`intent-${intent}`)).toHaveAttribute('aria-selected', 'true')
    expect(new URL(page.url()).searchParams.get('el')).toBe(selected)
  }

  const piano = page.locator('.territory')
  await expect(piano.locator('.note')).toHaveCount(12)
  await expect(piano.locator('.note.black')).toHaveCount(5)
  await piano.locator('.note').nth(3).click()
  await expect(piano.locator('.bar.active')).toHaveCount(1)
  await piano.getByRole('radio', { name: 'Final de frase' }).click()
  await expect(page.locator('.clock strong')).toHaveText('0:00.0')

  // A reload restores the light navigation state.
  await page.reload()
  await expect(page.getByTestId('intent-language')).toHaveAttribute('aria-selected', 'true', { timeout: 30_000 })
  await page.goBack()
  await expect(page.getByTestId('intent-voices')).toHaveAttribute('aria-selected', 'true')

  // The lab: tools by question, and a way back to the map.
  await page.getByTestId('intent-lab').click()
  await expect(page.getByRole('navigation', { name: 'Laboratorio: herramientas por pregunta' })).toBeVisible()
  await page.getByTestId('back-to-map').click()
  await expect(page.getByTestId('intent-composition')).toHaveAttribute('aria-selected', 'true')

  // Both themes render the map.
  await page.getByRole('button', { name: 'Cambiar tema claro u oscuro' }).click()
  await expect(page.getByTestId('composition-map')).toBeVisible()
  await page.getByRole('button', { name: 'Cambiar tema claro u oscuro' }).click()
})

test('Studio works without an AI client and returns to the map', async ({page}) => {
  const errors: string[] = []
  page.on('pageerror',error=>errors.push(error.message))
  await importSong(page,'Bajo local')
  await page.getByRole('button',{name:'Studio',exact:true}).click()
  const studio = page.getByRole('dialog',{name:'MusicLens Studio'})
  await studio.getByText('Experimentar →').click()
  await studio.getByRole('button',{name:'La',exact:true}).click()
  await expect(studio.getByRole('button',{name:'La',exact:true})).toHaveAttribute('aria-pressed','true')
  await expect(studio.getByText('Detener')).toBeVisible()
  await studio.getByText('Melodía',{exact:true}).click()
  await expect(studio.locator('svg rect')).toHaveCount(4)
  await studio.getByText('Juntas').click()
  await expect(studio.locator('svg rect')).toHaveCount(5)
  if (process.env.STUDIO_SHOTS) await page.screenshot({path:resolve(import.meta.dirname,'../../../docs/redesign/shots-local/studio-bass.png')})
  await page.keyboard.press('Escape')
  await expect(studio).toBeHidden()
  await expect(page.getByTestId('composition-map')).toBeVisible()
  expect(errors).toEqual([])
})
