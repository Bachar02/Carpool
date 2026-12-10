// Lookup endpoints (contracts/lookups.openapi.yaml). Lookups only SUGGEST inputs; the evaluation
// API stays the only authority for calculations. Place names and coordinates go in POST bodies
// only, and nothing is written to browser storage (ADR-0005, ADR-0010).
import type { components, paths } from './generated/lookups';
import type { components as predictionComponents } from './generated/predictions';

type Schemas = components['schemas'];
export type Place = Schemas['Place'];
export type Coordinate = Schemas['Coordinate'];
export type Route = Schemas['Route'];
export type Provenance = Schemas['Provenance'];
export type Attribution = Schemas['Attribution'];
export type Market = Schemas['Market'];
export type Variant = Schemas['Variant'];
export type Powertrain = Variant['powertrain'];
export type PriceReference = Schemas['PriceReference'];

export type PredictionRequest = predictionComponents['schemas']['PredictionRequest'];
export type PredictionResponse = predictionComponents['schemas']['PredictionResponse'];
export type VehicleSearchData =
  paths['/v1/vehicles/search']['get']['responses']['200']['content']['application/json'];
export type PlacesData =
  paths['/v1/places/search']['post']['responses']['200']['content']['application/json'];
export type RoutesData =
  paths['/v1/routes']['post']['responses']['200']['content']['application/json'];
export type VehiclesData =
  paths['/v1/vehicles']['get']['responses']['200']['content']['application/json'];
export type PricesData =
  paths['/v1/energy-prices']['get']['responses']['200']['content']['application/json'];
export type PlaceLanguage = 'default' | 'en' | 'fr' | 'de';
export type PriceEnergyType =
  paths['/v1/energy-prices']['get']['parameters']['query']['energy_type'];
export interface VehicleQuery {
  market?: string;
  make?: string;
  model?: string;
}

export type LookupFailureReason =
  'no_route' | 'rate_limited' | 'timeout' | 'network' | 'unavailable';

export type LookupOutcome<T> =
  { kind: 'ok'; data: T } | { kind: 'failed'; reason: LookupFailureReason } | { kind: 'aborted' };

export interface LookupApi {
  /** `near` (optional) biases the ranking towards a point, normally the journey's other end. */
  searchPlaces(
    query: string,
    language: PlaceLanguage,
    signal: AbortSignal,
    near?: Coordinate,
  ): Promise<LookupOutcome<PlacesData>>;
  findRoutes(
    origin: Coordinate,
    destination: Coordinate,
    signal: AbortSignal,
  ): Promise<LookupOutcome<RoutesData>>;
  browseVehicles(query: VehicleQuery, signal: AbortSignal): Promise<LookupOutcome<VehiclesData>>;
  getEnergyPrices(
    country: string,
    energyType: PriceEnergyType,
    signal: AbortSignal,
  ): Promise<LookupOutcome<PricesData>>;
  searchVehicles(
    market: string,
    query: string,
    signal: AbortSignal,
  ): Promise<LookupOutcome<VehicleSearchData>>;
  /** Route-adjusted consumption (contracts/predictions.openapi.yaml). Carries no places. */
  predictConsumption(
    request: PredictionRequest,
    signal: AbortSignal,
  ): Promise<LookupOutcome<PredictionResponse>>;
}

export const LOOKUP_TIMEOUT_MS = 20_000;
/** The public place search allows about one request per second. */
export const PLACE_SEARCH_SPACING_MS = 1_000;

export interface HttpLookupApiOptions {
  fetchFn?: typeof fetch;
  timeoutMs?: number;
  spacingMs?: number;
}

const ABORTED = { kind: 'aborted' } as const;

function failed(reason: LookupFailureReason) {
  return { kind: 'failed', reason } as const;
}

function reasonOf(status: number, body: unknown): LookupFailureReason {
  const code = typeof body === 'object' && body !== null && 'code' in body ? body.code : undefined;
  if (code === 'no_route') return 'no_route';
  if (code === 'rate_limited' || status === 429) return 'rate_limited';
  if (code === 'provider_timeout') return 'timeout';
  return 'unavailable';
}

export function createHttpLookupApi(options: HttpLookupApiOptions = {}): LookupApi {
  const fetchFn = options.fetchFn ?? ((input, init) => fetch(input, init));
  const timeoutMs = options.timeoutMs ?? LOOKUP_TIMEOUT_MS;
  const spacingMs = options.spacingMs ?? PLACE_SEARCH_SPACING_MS;
  /** Repeated place queries are answered from memory (this page session only). */
  const placeCache = new Map<string, PlacesData>();
  let cooling: Promise<void> | null = null;

  async function send<T>(
    path: string,
    init: RequestInit,
    signal: AbortSignal,
  ): Promise<LookupOutcome<T>> {
    /** Read through a function: the flag changes while we await. */
    const cancelled = () => signal.aborted;
    if (cancelled()) return ABORTED;
    const controller = new AbortController();
    const abort = () => {
      controller.abort();
    };
    signal.addEventListener('abort', abort);
    const timer = setTimeout(abort, timeoutMs);
    try {
      const response = await fetchFn(path, {
        ...init,
        signal: controller.signal,
        credentials: 'same-origin',
        cache: 'no-store',
      });
      const body: unknown = await response.json().catch(() => undefined);
      if (cancelled()) return ABORTED;
      if (response.status === 200 && typeof body === 'object' && body !== null) {
        return { kind: 'ok', data: body as T };
      }
      return failed(reasonOf(response.status, body));
    } catch {
      if (cancelled()) return ABORTED;
      // Only the timer aborts the inner controller when the caller did not.
      return failed(controller.signal.aborted ? 'timeout' : 'network');
    } finally {
      clearTimeout(timer);
      signal.removeEventListener('abort', abort);
    }
  }

  function post<T>(path: string, body: unknown, signal: AbortSignal) {
    return send<T>(
      path,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(body),
      },
      signal,
    );
  }

  function get<T>(path: string, query: Record<string, string>, signal: AbortSignal) {
    const search = new URLSearchParams(query).toString();
    return send<T>(
      search === '' ? path : `${path}?${search}`,
      { method: 'GET', headers: { Accept: 'application/json' } },
      signal,
    );
  }

  return {
    async searchPlaces(query, language, signal, near) {
      const key = JSON.stringify([language, query, near ?? null]);
      const cached = placeCache.get(key);
      if (cached !== undefined) return { kind: 'ok', data: cached };
      // One request per spacing interval, shared by both fields. Superseded queries drop out.
      while (cooling !== null) await cooling;
      if (signal.aborted) return ABORTED;
      cooling = new Promise<void>((resolve) => {
        setTimeout(() => {
          cooling = null;
          resolve();
        }, spacingMs);
      });
      const body = near === undefined ? { query, language } : { query, language, near };
      const outcome = await post<PlacesData>('/api/v1/places/search', body, signal);
      if (outcome.kind === 'ok') placeCache.set(key, outcome.data);
      return outcome;
    },
    findRoutes: (origin, destination, signal) =>
      post<RoutesData>('/api/v1/routes', { origin, destination }, signal),
    browseVehicles: (query, signal) => get<VehiclesData>('/api/v1/vehicles', { ...query }, signal),
    getEnergyPrices: (country, energyType, signal) =>
      get<PricesData>('/api/v1/energy-prices', { country, energy_type: energyType }, signal),
    searchVehicles: (market, query, signal) =>
      get<VehicleSearchData>('/api/v1/vehicles/search', { market, q: query }, signal),
    predictConsumption: (request, signal) =>
      post<PredictionResponse>('/api/v1/predictions', request, signal),
  };
}
