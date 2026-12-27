import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, searchForWorkspaceRoot } from 'vite'
import vue from '@vitejs/plugin-vue'

const javaOrigin = new URL(process.env.DL_JAVA_ORIGIN ?? 'http://127.0.0.1:8080')
if (javaOrigin.protocol !== 'http:' || javaOrigin.hostname !== '127.0.0.1' ||
    javaOrigin.username || javaOrigin.password || javaOrigin.pathname !== '/' ||
    javaOrigin.search || javaOrigin.hash) {
  throw new Error('DL_JAVA_ORIGIN must be a local Spring origin, such as http://127.0.0.1:8080')
}

// pnpm may resolve this font package outside a linked worktree's node_modules.
const require = createRequire(import.meta.url)
const frontendRoot = fileURLToPath(new URL('.', import.meta.url))
const fontAssets = join(dirname(require.resolve('pretendard/package.json')), 'dist/web/variable/woff2-dynamic-subset')

export default defineConfig({
  plugins: [vue()],
  server: {
    // The offline verification and peer installs put thousands of cached
    // packages under the Vite root. Only source changes need hot reload.
    watch: { ignored: ['**/verification/pnpm-store/**', '**/.pnpm-store/**'] },
    fs: { allow: [searchForWorkspaceRoot(frontendRoot), fontAssets] },
    proxy: { '/api': { target: javaOrigin.origin } },
  },
  build: {
    rollupOptions: {
      input: {
        home: fileURLToPath(new URL('./index.html', import.meta.url)),
        demo: fileURLToPath(new URL('./demo/index.html', import.meta.url)),
        sample: fileURLToPath(new URL('./sample/index.html', import.meta.url)),
        team: fileURLToPath(new URL('./team/index.html', import.meta.url)),
      },
    },
  },
})
