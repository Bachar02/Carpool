// Selection and safety rules for VITE_API_MODE (review Q-91). Imported by vite.config.ts.

export const API_MODES = ['http', 'mock'] as const;
export type ApiMode = (typeof API_MODES)[number];

/**
 * Resolves VITE_API_MODE. `vite --mode mock` (npm run dev:mock) defaults it to "mock".
 *
 * The mock replays SYNTHETIC fixtures, so it is only allowed where nothing is shipped: the Vite
 * dev server (`serve`) and Vitest (which also runs as `serve`). EVERY `vite build` fails with
 * `mock`, whatever the mode (production, staging, mock, development...). There is no opt-in.
 */
export function resolveApiMode(options: {
  requested: string | undefined;
  mode: string;
  command: 'build' | 'serve';
}): ApiMode {
  const requested = options.requested ?? (options.mode === 'mock' ? 'mock' : 'http');
  const apiMode = API_MODES.find((candidate) => candidate === requested);
  if (apiMode === undefined) {
    throw new Error(
      `VITE_API_MODE must be one of ${API_MODES.join(', ')}; received "${requested}".`,
    );
  }
  if (apiMode === 'mock' && options.command === 'build') {
    throw new Error(
      `VITE_API_MODE=mock is not allowed in any build (mode "${options.mode}"): the mock API ` +
        'serves synthetic fixture data. Use `npm run dev:mock` for local development.',
    );
  }
  return apiMode;
}
