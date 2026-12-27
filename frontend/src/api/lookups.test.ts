import { afterEach, describe, expect, it, vi } from 'vitest';
import { createHttpLookupApi } from './lookups';

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });

const signal = () => new AbortController().signal;

describe('http lookup client', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('sends places and coordinates only in POST bodies, same origin', async () => {
    const fetchFn = vi.fn<typeof fetch>(() => Promise.resolve(json({ routes: [] })));
    const api = createHttpLookupApi({ fetchFn, spacingMs: 0 });
    await api.searchPlaces('Secret street', 'en', signal());
    await api.findRoutes({ lat: '1', lon: '2' }, { lat: '3', lon: '4' }, signal());
    await api.getEnergyPrices('TN', 'gasoline', signal());
    expect(fetchFn.mock.calls.map((call) => call[0])).toEqual([
      '/api/v1/places/search',
      '/api/v1/routes',
      '/api/v1/energy-prices?country=TN&energy_type=gasoline',
    ]);
    expect(fetchFn.mock.calls[0]?.[1]).toMatchObject({
      method: 'POST',
      body: '{"query":"Secret street","language":"en"}',
    });
  });

  it('sends the location bias in the body and caches per bias', async () => {
    const fetchFn = vi.fn<typeof fetch>(() => Promise.resolve(json({ places: [] })));
    const api = createHttpLookupApi({ fetchFn, spacingMs: 0 });
    const near = { lat: '36.879', lon: '10.3277' };
    await api.searchPlaces('Ariana', 'en', signal(), near);
    await api.searchPlaces('Ariana', 'en', signal());
    await api.searchPlaces('Ariana', 'en', signal(), near);
    expect(fetchFn).toHaveBeenCalledTimes(2);
    expect(fetchFn.mock.calls[0]?.[1]).toMatchObject({
      body: '{"query":"Ariana","language":"en","near":{"lat":"36.879","lon":"10.3277"}}',
    });
    expect(fetchFn.mock.calls[1]?.[1]).toMatchObject({
      body: '{"query":"Ariana","language":"en"}',
    });
  });

  it.each([
    [404, 'no_route', 'no_route'],
    [429, 'rate_limited', 'rate_limited'],
    [504, 'provider_timeout', 'timeout'],
    [502, 'provider_unavailable', 'unavailable'],
    [404, 'not_found', 'unavailable'],
  ])('classifies HTTP %i %s', async (status, code, reason) => {
    const api = createHttpLookupApi({
      fetchFn: () => Promise.resolve(json({ code }, status)),
    });
    await expect(api.browseVehicles({}, signal())).resolves.toEqual({ kind: 'failed', reason });
  });

  it('spaces place searches, drops superseded ones and remembers answers', async () => {
    vi.useFakeTimers();
    const fetchFn = vi.fn<typeof fetch>(() => Promise.resolve(json({ places: [] })));
    const api = createHttpLookupApi({ fetchFn, spacingMs: 1000 });
    await api.searchPlaces('aaa', 'en', signal());
    const superseded = new AbortController();
    const dropped = api.searchPlaces('bbb', 'en', superseded.signal);
    const kept = api.searchPlaces('ccc', 'en', signal());
    superseded.abort();
    await vi.advanceTimersByTimeAsync(999);
    expect(fetchFn).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(1);
    await expect(dropped).resolves.toEqual({ kind: 'aborted' });
    await expect(kept).resolves.toMatchObject({ kind: 'ok' });
    await api.searchPlaces('aaa', 'en', signal());
    expect(fetchFn).toHaveBeenCalledTimes(2);
  });
});
