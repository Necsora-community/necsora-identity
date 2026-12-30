/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Locally /api/identity goes through the Vite proxy to this component (`make dev` or `make up`): same
// origin for the browser, so no CORS. Behind a gateway, set BACKEND_URL and drop the rewrite.
const backend = process.env.BACKEND_URL ?? 'http://localhost:8080'

export default defineConfig({
  // relative addresses: the same build works at the root of a host and under a gateway path
  base: './',
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api/identity': {
        target: backend,
        rewrite: (path) => path.replace(/^\/api\/identity/, ''),
      },
    },
  },
  build: {
    // No inline scripts or styles: the Content-Security-Policy in public/_headers forbids them.
    assetsInlineLimit: 0,
  },
  test: {
    environment: 'jsdom',
    // Tests do not depend on your .env.local
    env: { VITE_API_URL: 'http://localhost/api', VITE_CLERK_PUBLISHABLE_KEY: '', VITE_TENANT_ID: '', VITE_CLERK_JWT_TEMPLATE: '', VITE_SCOPE_ROLES: '' },
  },
})
