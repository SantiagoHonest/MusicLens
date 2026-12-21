import { defineConfig } from '@playwright/test'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

// Each run starts MusicLens on its own port with an empty data folder.
// Models are disabled so results are fast and deterministic: the app must degrade honestly.
const PORT = 8799
// Workers load this file again: the folder is created once and shared through the environment.
const dataDir = process.env.E2E_DATA_DIR ?? mkdtempSync(join(process.env.TMPDIR ?? tmpdir(), 'musiclens-e2e-'))
process.env.E2E_DATA_DIR = dataDir
const root = resolve(import.meta.dirname, '../..')

export default defineConfig({
  testDir: 'e2e',
  testMatch: '*.spec.ts',
  timeout: 120_000,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    channel: process.env.PW_CHANNEL,
    launchOptions: { args: ['--autoplay-policy=no-user-gesture-required'] },
    acceptDownloads: true,
  },
  webServer: [{
    command: `"${root}/.venv/bin/python" "${root}/scripts/run.py" start`,
    url: `http://127.0.0.1:${PORT}/api/v1/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      MUSICLENS_PORT: String(PORT),
      MUSICLENS_DATA_DIR: dataDir,
      MUSICLENS_RUNNERS_DIR: '/nonexistent',
      MUSICLENS_OLLAMA_URL: 'http://127.0.0.1:9',
    },
  }, {
    // Vite serves the engine sources for the offline synchronisation harness.
    command: 'npx vite --port 5299 --strictPort',
    url: 'http://127.0.0.1:5299/e2e/sync/index.html',
    reuseExistingServer: false,
    timeout: 60_000,
  }],
})
