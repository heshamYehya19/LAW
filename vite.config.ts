import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The legislation API (python -m pipeline.api) runs separately; the browser never talks to the DB or holds keys.
const api = { '/api': { target: 'http://127.0.0.1:8787', changeOrigin: true } }

export default defineConfig({
  plugins: [react()],
  server: { proxy: api },
  preview: { proxy: api },
})
