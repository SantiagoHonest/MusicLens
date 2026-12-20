import { fileURLToPath } from 'node:url'
import { quasar, transformAssetUrls } from '@quasar/vite-plugin'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

const repositoryRoot = fileURLToPath(new URL('../..', import.meta.url))

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, repositoryRoot, 'MUSICLENS_'), ...process.env }
  const api = `http://127.0.0.1:${env.MUSICLENS_PORT ?? 8765}`
  return {
    plugins: [vue({ template: { transformAssetUrls } }), quasar()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: {
      host: '127.0.0.1',
      port: Number(env.MUSICLENS_WEB_PORT ?? 5273),
      strictPort: true,
      proxy: { '/api': api },
    },
    build: { target: 'safari17', chunkSizeWarningLimit: 700 },
  }
})
