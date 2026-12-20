import { defineConfig } from 'vitest/config'

export default defineConfig({ test: {
    // Always demo mode: a developer's .env.local must not point the tests at a real server.
    env: { VITE_API_URL: '', VITE_COGNITO_AUTHORITY: '', VITE_COGNITO_CLIENT_ID: '', VITE_COGNITO_DOMAIN: '' }, environment: 'jsdom' } })
