/**
 * Capture the main screens of a running MusicLens. Usage:
 *   PW_CHANNEL=chrome SHOTS_DIR=../../docs/screenshots node e2e/screenshots.ts <projectId>
 */
import { chromium, type Page } from '@playwright/test'

const BASE = process.env.MUSICLENS_URL ?? 'http://127.0.0.1:8765'
const OUT = process.env.SHOTS_DIR ?? 'screenshots'
const projectId = process.argv[2]

async function openSong(page: Page): Promise<void> {
  await page.goto(`${BASE}/song/${projectId}`)
  await page.getByRole('listitem', { name: /Sección B/ }).waitFor()
  await page.waitForTimeout(800)
}

async function main(): Promise<void> {
  const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? 'chromium' })
  for (const width of [1440, 1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 900 } })
    page.on('pageerror', (error) => console.log(`[pageerror ${width}]`, error.message))
    await page.goto(`${BASE}/`)
    await page.waitForTimeout(600)
    await page.screenshot({ path: `${OUT}/library-${width}.png` })
    if (projectId) {
      await openSong(page)
      await page.getByRole('listitem', { name: /Sección B/ }).click()
      await page.waitForTimeout(600)
      await page.screenshot({ path: `${OUT}/workspace-${width}.png`, fullPage: width === 390 })
    }
    if (width === 1440 && projectId) {
      await page.getByRole('list', { name: 'Acordes' }).getByRole('listitem').nth(14).click()
      await page.waitForTimeout(500)
      await page.screenshot({ path: `${OUT}/harmony-1440.png` })
      await page.getByRole('tab', { name: 'Composición' }).click()
      await page.getByRole('tab', { name: 'Ritmo' }).click()
      await page.getByRole('tab', { name: 'Aprender' }).click()
      await page.waitForTimeout(800)
      await page.screenshot({ path: `${OUT}/composition-rhythm-study-1440.png` })
      await page.getByRole('tab', { name: 'Mentor' }).click()
      await page.waitForTimeout(1200)
      await page.screenshot({ path: `${OUT}/mentor-1440.png` })
      await page.evaluate(() => localStorage.setItem('musiclens.theme', 'dark'))
      await openSong(page)
      await page.screenshot({ path: `${OUT}/workspace-dark-1440.png` })
      await page.evaluate(() => localStorage.setItem('musiclens.theme', 'light'))
      await page.goto(`${BASE}/exercises`)
      await page.waitForTimeout(800)
      await page.screenshot({ path: `${OUT}/exercises-1440.png` })
      await page.goto(`${BASE}/settings`)
      await page.waitForTimeout(1000)
      await page.screenshot({ path: `${OUT}/settings-1440.png` })
    }
    await page.close()
  }
  await browser.close()
}

void main()
