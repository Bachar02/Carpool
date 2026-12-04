import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';

const frontendRoot = fileURLToPath(new URL('.', import.meta.url));
// Read-only access for the fixture-backed mock API (src/api/mock/). Nothing else outside frontend/.
const contractFixtures = fileURLToPath(
  new URL('../contracts/fixtures/evaluations', import.meta.url),
);

// Local backend (uvicorn). It serves /v1/... and /health at its root; the browser always calls the
// same-origin /api prefix (ADR-0007), which this proxy strips. No CORS is configured anywhere.
const BACKEND_ORIGIN = 'http://127.0.0.1:8000';

const API_MODES = ['http', 'mock'] as const;
type ApiMode = (typeof API_MODES)[number];

/**
 * VITE_API_MODE selects the EvaluationApi implementation. `vite --mode mock` (npm run dev:mock)
 * defaults it to "mock" so no .env file is needed. Mock data is synthetic and must never ship in a
 * production build, so that combination fails the build.
 */
function resolveApiMode(mode: string, command: 'build' | 'serve'): ApiMode {
  const env = loadEnv(mode, frontendRoot, 'VITE_');
  const requested = env['VITE_API_MODE'] ?? (mode === 'mock' ? 'mock' : 'http');
  const apiMode = API_MODES.find((candidate) => candidate === requested);
  if (apiMode === undefined) {
    throw new Error(
      `VITE_API_MODE must be one of ${API_MODES.join(', ')}; received "${requested}".`,
    );
  }
  if (apiMode === 'mock' && command === 'build' && mode === 'production') {
    throw new Error('VITE_API_MODE=mock is not allowed in production builds (synthetic data).');
  }
  return apiMode;
}

export default defineConfig(({ mode, command }) => ({
  plugins: [react()],
  define: {
    'import.meta.env.VITE_API_MODE': JSON.stringify(resolveApiMode(mode, command)),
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
    include: ['src/**/*.test.{ts,tsx}', 'eslint/**/*.test.ts'],
    restoreMocks: true,
  },
}));
