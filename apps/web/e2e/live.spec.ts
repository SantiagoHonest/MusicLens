/** Live Studio against a real local server: SynthMate pairs, sends a snapshot, and every live mode renders its labs. */
import { expect, test, type APIRequestContext } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { resolve } from 'node:path'

const EXAMPLE = resolve(import.meta.dirname, '../../api/tests/fixtures/connect/envelope.snapshot.example.json')
const GATEWAY = '/api/connect/v1'
const ORIGIN = 'http://localhost:9000'
const PERMISSIONS = ['read.structure', 'capture.events']
// A raw i18n key on screen (connect.permissions.read.structure…) means a translation is missing.
const RAW_KEY = /\b(connect|studio|settings|functions|status)\.[a-z][a-zA-Z_-]*\.[a-zA-Z_-]+/

/** Pair as SynthMate would: MusicLens shows a code, the client redeems it from its own origin. */
async function pair(request: APIRequestContext): Promise<string> {
  const local = (await (await request.get('/api/v1/token')).json()).token as string
  const code = await (await request.post('/api/v1/connect/pairing-code', {
    headers: { 'x-musiclens-token': local }, data: { permissions: PERMISSIONS },
  })).json()
  const paired = await request.post(`${GATEWAY}/pair`, {
    headers: { origin: ORIGIN },
    data: { code: code.code, clientId: 'client-e2e', app: { name: 'SynthMate', version: 'e2e' }, origin: ORIGIN, requestedPermissions: PERMISSIONS },
  })
  expect(paired.ok()).toBeTruthy()
  return (await paired.json()).token as string
}

async function sendSnapshot(request: APIRequestContext, token: string): Promise<void> {
  const headers = { authorization: `Bearer ${token}`, origin: ORIGIN }
  const session = await (await request.post(`${GATEWAY}/sessions`, {
    headers, data: { mode: 'live', profile: 'standard', projectId: 'proj-demo', projectName: 'Demo E2E' },
  })).json()
  const message = JSON.parse(readFileSync(EXAMPLE, 'utf8'))
  Object.assign(message, { sessionId: session.sessionId, messageId: randomUUID(), sequence: 1 })
  message.payload.snapshotId = randomUUID()
  message.payload.snapshot.projectId = 'proj-demo' // the example's snapshot is of another project
  const accepted = await (await request.post(`${GATEWAY}/sessions/${session.sessionId}/snapshot`, { headers, data: message })).json()
  expect(accepted.accepted).toBeTruthy()
}

test('a SynthMate project opens in Live Studio and every live mode renders', async ({ page, request }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => message.type() === 'error' && errors.push(message.text()))
  page.on('response', async (response) => {
    if (response.status() >= 400) errors.push(`${response.status()} ${response.url()} ${await response.text().catch(() => '')}`)
  })
  await page.setViewportSize({ width: 1440, height: 900 })

  await sendSnapshot(request, await pair(request))
  const projects = await (await request.get('/api/v1/projects')).json() as { id: string; sourceType: string }[]
  const native = projects.find((project) => project.sourceType === 'synthmate')!
  await page.goto(`/song/${native.id}`)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })

  // Songs open in «Composición»; the tools by question live in «Laboratorio».
  await page.getByTestId('intent-lab').click()
  const rail = page.getByRole('navigation', { name: 'Laboratorio: herramientas por pregunta' })
  await rail.getByRole('button', { name: 'Live Studio', exact: true }).click()
  const modes = page.getByRole('tablist', { name: 'Modos del Live Studio' })
  for (const name of ['Monitor', 'Composición', 'Interpretación', 'Diseño sonoro', 'Escenas', 'Aprendizaje']) {
    await modes.getByRole('tab', { name, exact: true }).click()
    await expect(page.locator('.lab').first()).toBeVisible()
    await expect(page.getByText('Calculando…')).toHaveCount(0, { timeout: 30_000 })
    await expect(page.locator('.lab .notice.error')).toHaveCount(0)
    expect(await page.locator('body').innerText()).not.toMatch(RAW_KEY)
  }
  expect(errors.filter((text) => !text.includes('favicon'))).toEqual([])
})

test('Connect settings are translated and a refused web origin can be allowed', async ({ page, request }) => {
  await request.get(`${GATEWAY}/health`, { headers: { origin: 'https://synthmate.example.com' } })
  await page.goto('/settings')
  await expect(page.getByText('Leer la estructura del proyecto', { exact: true })).toBeVisible()
  expect(await page.locator('body').innerText()).not.toMatch(RAW_KEY)
  await expect(page.getByText('SynthMate intentó conectarse desde https://synthmate.example.com.')).toBeVisible()
  await page.getByRole('button', { name: 'Permitir', exact: true }).click()
  await expect(page.getByText('https://synthmate.example.com', { exact: true })).toBeVisible()
  const health = await request.get(`${GATEWAY}/health`, { headers: { origin: 'https://synthmate.example.com' } })
  expect(health.ok()).toBeTruthy()
})
