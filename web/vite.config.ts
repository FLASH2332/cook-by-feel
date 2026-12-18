import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Dev only: same-origin API for phones behind an HTTPS tunnel. With VITE_API_URL=/api the app calls /api/...,
// which goes to the local API (scripts/local.py); /files/ (its stand-in for presigned S3 URLs) goes there too.
const api = process.env.API_TARGET ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    allowedHosts: ['.trycloudflare.com', '.ngrok-free.app', '.ngrok.app'],
    proxy: {
      '/api': { target: api, changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, '') },
      '/files': { target: api, changeOrigin: true },
    },
  },
})
