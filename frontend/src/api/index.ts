import { createHttpEvaluationApi } from './client';
import { createHttpLookupApi, type LookupApi } from './lookups';
import type { EvaluationApi } from './types';

export type * from './types';
export type * from './lookups';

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

/** Same selection for the lookup endpoints. Mock mode offers no lookups (manual entry only). */
export async function createLookupApi(): Promise<LookupApi> {
  if (import.meta.env.VITE_API_MODE === 'mock') {
    const { createMockLookupApi } = await import('./mock/mockLookupApi');
    return createMockLookupApi();
  }
  return createHttpLookupApi();
}
