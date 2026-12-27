import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';
import { resolveApiMode } from './tooling/api-mode.ts';

const frontendRoot = fileURLToPath(new URL('.', import.meta.url));
// Read-only access for the fixture-backed mock API (src/api/mock/). Nothing else outside frontend/.
const contractFixtures = fileURLToPath(
  new URL('../contracts/fixtures/evaluations', import.meta.url),
);

// Local backend (uvicorn). It serves /v1/... and /health at its root; the browser always calls the
// same-origin /api prefix (ADR-0007), which this proxy strips. No CORS is configured anywhere.
const BACKEND_ORIGIN = 'http://127.0.0.1:8000';

export default defineConfig(({ mode, command }) => ({
  plugins: [react()],
  define: {
    'import.meta.env.VITE_API_MODE': JSON.stringify(
      resolveApiMode({
        requested: loadEnv(mode, frontendRoot, 'VITE_')['VITE_API_MODE'],
        mode,
        command,
      }),
    ),
  },
  server: {
    host: '127.0.0.1',
    strictPort: true,
    fs: {
      strict: true,
      allow: [frontendRoot, contractFixtures],
    },
    proxy: {
      '/api': {
        target: BACKEND_ORIGIN,
        changeOrigin: false,
        rewrite: (path: string) => path.replace(/^\/api(?=\/|$)/, ''),
      },
    },
  },
  preview: {
    host: '127.0.0.1',
    strictPort: true,
  },
  build: {
    sourcemap: false,
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}', 'eslint/**/*.test.ts', 'tooling/**/*.test.ts'],
    restoreMocks: true,
    // Journey tests drive the whole page in jsdom: 3-4 s alone, more when files run in parallel.
    testTimeout: 15_000,
  },
}));
