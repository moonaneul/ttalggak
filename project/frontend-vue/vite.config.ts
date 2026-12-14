import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const javaOrigin = new URL(process.env.DL_JAVA_ORIGIN ?? 'http://127.0.0.1:8080')
if (javaOrigin.protocol !== 'http:' || javaOrigin.hostname !== '127.0.0.1' ||
    javaOrigin.username || javaOrigin.password || javaOrigin.pathname !== '/' ||
    javaOrigin.search || javaOrigin.hash) {
  throw new Error('DL_JAVA_ORIGIN must be a local Spring origin, such as http://127.0.0.1:8080')
}

export default defineConfig({
  plugins: [vue()],
  server: {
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
