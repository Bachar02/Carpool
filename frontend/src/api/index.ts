import { createHttpEvaluationApi } from './client';
import type { EvaluationApi } from './types';

export type * from './types';

/**
 * Returns the EvaluationApi selected by VITE_API_MODE (validated in vite.config.ts).
 * `mock` replays synthetic contract fixtures and is rejected by production builds; the branch is
 * statically eliminated otherwise, so fixtures are not bundled into production output.
 */
export async function createEvaluationApi(): Promise<EvaluationApi> {
  if (import.meta.env.VITE_API_MODE === 'mock') {
    const { createMockEvaluationApi } = await import('./mock/mockEvaluationApi');
    return createMockEvaluationApi();
  }
  return createHttpEvaluationApi();
}
