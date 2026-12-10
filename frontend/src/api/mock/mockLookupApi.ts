// MOCK mode has no lookup data: nothing is simulated or invented. Every lookup reports
// "unavailable", so `npm run dev:mock` exercises the manual-entry path only. MOCK: not for builds.
import type { LookupApi } from '../lookups';

const unavailable = () => Promise.resolve({ kind: 'failed', reason: 'unavailable' } as const);

export function createMockLookupApi(): LookupApi {
  return {
    searchPlaces: unavailable,
    findRoutes: unavailable,
    browseVehicles: unavailable,
    getEnergyPrices: unavailable,
    searchVehicles: unavailable,
    predictConsumption: unavailable,
  };
}
