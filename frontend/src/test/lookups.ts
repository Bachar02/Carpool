// Fake LookupApi with SYNTHETIC places, routes, vehicles and prices (never real provider data).
import type {
  LookupApi,
  LookupOutcome,
  Place,
  PriceReference,
  Route,
  Variant,
} from '../api/lookups';

export const ok = <T>(data: T): LookupOutcome<T> => ({ kind: 'ok', data });
export const down = <T>(): LookupOutcome<T> => ({ kind: 'failed', reason: 'unavailable' });

const ATTRIBUTION = { text: 'Synthetic attribution', url: 'https://example.test/' };
export const PROVENANCE = { provider_id: 'test.router', retrieved_at: '2026-12-04T10:00:00Z' };

export const ORIGIN: Place = {
  label: 'Alphaville',
  context: 'North, Testland',
  country_code: 'TN',
  location: { lat: '36.8', lon: '10.18' },
};
export const DESTINATION: Place = {
  label: 'Betaville',
  context: 'South, Testland',
  country_code: 'TN',
  location: { lat: '35.82', lon: '10.63' },
};

export const ROUTES: Route[] = [
  {
    id: 'r1',
    variant: 'recommended',
    distance: { value: '143.512', unit: 'km' },
    duration_seconds: 5700,
    geometry: [
      [10.18, 36.8],
      [10.63, 35.82],
    ],
    road_breakdown: [
      { category: 'motorway', distance_km: '120', share_percent: '84' },
      { category: 'local', distance_km: '23.512', share_percent: '16' },
    ],
    has_toll: true,
  },
  {
    id: 'r2',
    variant: 'avoid_motorways_tolls',
    distance: { value: '156.04', unit: 'km' },
    duration_seconds: 9000,
    geometry: [
      [10.18, 36.8],
      [10.63, 35.82],
    ],
  },
];

export const VARIANT: Variant = {
  id: 'v1',
  label: '1.2 manual 2024',
  powertrain: 'petrol',
  energy_type: 'gasoline',
  consumption: { value: '5.4', unit: 'l_per_100km', basis: 'official_rating' },
  provenance: { provider_id: 'test.vehicles', retrieved_at: '2026-11-01T00:00:00Z' },
};

export const PRICE: PriceReference = {
  amount: '2.525',
  currency: 'TND',
  per_unit: 'l',
  observed_on: '2026-11-30',
  kind: 'regulated',
  grade: 'Unleaded',
  source_name: 'Synthetic price list',
  source_url: 'https://example.test/prices',
  provider_id: 'test.prices',
  retrieved_at: '2026-12-01T00:00:00Z',
};

export interface FakeLookupOptions {
  places?: LookupApi['searchPlaces'];
  routes?: LookupApi['findRoutes'];
  vehicles?: LookupApi['browseVehicles'];
  prices?: LookupApi['getEnergyPrices'];
  search?: LookupApi['searchVehicles'];
  predict?: LookupApi['predictConsumption'];
}

/** A catalogue with one market, make, model and variant. */
export function vehicleCatalogue(variant: Variant): LookupApi['browseVehicles'] {
  return (query) => {
    if (query.model !== undefined) return Promise.resolve(ok({ variants: [variant] }));
    if (query.make !== undefined) return Promise.resolve(ok({ models: ['Model T'] }));
    if (query.market !== undefined) return Promise.resolve(ok({ makes: ['Maker'] }));
    return Promise.resolve(
      ok({
        markets: [
          {
            id: 'fr',
            dataset_name: 'Synthetic dataset',
            dataset_url: 'https://example.test/vehicles',
            retrieved_on: '2026-11-01',
          },
        ],
      }),
    );
  };
}

export function fakeLookups(options: FakeLookupOptions = {}): LookupApi {
  return {
    searchPlaces:
      options.places ??
      ((query) =>
        Promise.resolve(
          ok({
            places: query.toLowerCase().startsWith('bet') ? [DESTINATION] : [ORIGIN],
            attribution: ATTRIBUTION,
          }),
        )),
    findRoutes:
      options.routes ??
      (() =>
        Promise.resolve(ok({ routes: ROUTES, provenance: PROVENANCE, attribution: ATTRIBUTION }))),
    browseVehicles: options.vehicles ?? (() => Promise.resolve(ok({ markets: [] }))),
    getEnergyPrices: options.prices ?? (() => Promise.resolve(ok({ prices: [] }))),
    searchVehicles: options.search ?? (() => Promise.resolve(ok({ matches: [] }))),
    predictConsumption: options.predict ?? (() => Promise.resolve(down())),
  };
}
