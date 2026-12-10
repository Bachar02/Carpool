// All figures below are SYNTHETIC: no real model, dataset or vehicle is described.
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { LookupApi, PredictionResponse, Route, Variant } from '../../api/lookups';
import type { EvaluateOutcome } from '../../api/types';
import { App } from '../../App';
import { at, fakeApi, resultOf } from '../../test/fixtures';
import {
  PRICE,
  PROVENANCE,
  ROUTES,
  VARIANT,
  down,
  fakeLookups,
  ok,
  vehicleCatalogue,
  type FakeLookupOptions,
} from '../../test/lookups';
import { renderWithIntl } from '../../test/render';

const E1_OK: EvaluateOutcome = { kind: 'ok', origin: 'http', result: resultOf('E1') };
const WAIT = { timeout: 3000 };
const HEADING = 'Route-adjusted estimate (experimental)';

const PREDICTED: PredictionResponse = {
  status: 'predicted',
  generated_at: '2026-12-04T10:00:00Z',
  model: {
    id: 'test.model',
    version: '0.0.1',
    kind: 'physics_informed_regression',
    maturity: 'experimental',
    dataset_name: 'Synthetic driving data',
    dataset_url: 'https://example.test/data',
    dataset_licence: 'Synthetic licence',
    evaluation: {
      route_blind_mape_percent: '21.5',
      model_mape_percent: '17.2',
      held_out_trips: 120,
      held_out_vehicles: 7,
    },
  },
  consumption: { value: '6.13', unit: 'l_per_100km' },
  energy: { value: '8.80', unit: 'l' },
  rated_consumption: { value: '5.40', unit: 'l_per_100km' },
  average_speed_kmh: '90.6',
  range: {
    low: { value: '5.20', unit: 'l_per_100km' },
    high: { value: '7.40', unit: 'l_per_100km' },
    coverage_percent: 80,
    kind: 'trip_variation',
  },
  factors: [
    { code: 'route_speed', effect_percent: '-8.4' },
    { code: 'temperature', effect_percent: '3.0' },
  ],
  inputs: [
    { name: 'distance', origin: 'supplied' },
    { name: 'vehicle_mass', origin: 'assumed' },
    { name: 'traffic', origin: 'unavailable' },
  ],
  limitations: ['experimental_model', 'no_live_traffic'],
};

const ROUTE: Route = {
  ...at(ROUTES, 0),
  elevation: { ascent_m: '310', descent_m: '290' },
  speed_profile: [
    { speed_band: 'under_30', distance_km: '10', share_percent: '7' },
    { speed_band: 'over_90', distance_km: '133.512', share_percent: '93' },
  ],
};

function mount(options: FakeLookupOptions = {}, evaluate: EvaluateOutcome[] = [E1_OK]) {
  const api = fakeApi({ evaluate });
  const predict = vi.fn(options.predict ?? (() => Promise.resolve(ok(PREDICTED))));
  const lookups: LookupApi = fakeLookups({
    vehicles: vehicleCatalogue(VARIANT),
    prices: () => Promise.resolve(ok({ prices: [PRICE] })),
    routes: () =>
      Promise.resolve(
        ok({
          routes: [ROUTE],
          provenance: PROVENANCE,
          attribution: { text: 'Synthetic attribution', url: 'https://example.test/' },
        }),
      ),
    ...options,
    predict,
  });
  renderWithIntl(
    <App createApi={() => Promise.resolve(api)} createLookups={() => Promise.resolve(lookups)} />,
  );
  return { api, predict };
}

async function pickPlace(field: 'From' | 'To', text: string, name: RegExp) {
  const input = await screen.findByRole('combobox', { name: field });
  fireEvent.focus(input);
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(await screen.findByRole('option', { name }, WAIT));
}

async function choose(label: string, value: string) {
  const select = screen.getByRole('combobox', { name: label });
  await waitFor(() => {
    expect(select).toBeEnabled();
  });
  fireEvent.change(select, { target: { value } });
}

async function prepare() {
  await pickPlace('From', 'Alpha', /Alphaville/);
  await pickPlace('To', 'Beta', /Betaville/);
  await screen.findByRole('radio', { name: /Suggested route/ }, WAIT);
  await screen.findByRole('combobox', { name: 'Market' });
}

async function pickVehicle() {
  await choose('Market', 'fr');
  await choose('Make', 'Maker');
  await choose('Model', 'Model T');
  await choose('Year and version', 'v1');
}

async function submit() {
  fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
  fireEvent.click(screen.getByRole('radio', { name: '3' }));
  fireEvent.change(screen.getByRole('textbox', { name: /^Price per passenger/ }), {
    target: { value: '15.00' },
  });
  fireEvent.click(screen.getByRole('button', { name: /Estimate the contribution|Update/ }));
  await screen.findByRole('heading', { name: 'Your estimate' });
}

const panel = () => screen.findByRole('region', { name: HEADING }, WAIT);

describe('route features', () => {
  it('shows the modelled speed bands with climb and descent', async () => {
    mount();
    await prepare();
    const card = screen.getByRole('radio', { name: /Suggested route/ }).closest('label');
    expect(card).toHaveTextContent('Under 30 km/h 7%');
    expect(card).toHaveTextContent('Over 90 km/h 93%');
    expect(card).toHaveTextContent('Climb');
    expect(screen.getByText(/They are not live traffic/)).toBeInTheDocument();
  });
});

describe('vehicle search', () => {
  it('fills make and model but never chooses a version', async () => {
    const search = vi.fn<LookupApi['searchVehicles']>(() =>
      Promise.resolve(ok({ matches: [{ make: 'Maker', model: 'Model T' }] })),
    );
    mount({ search });
    await prepare();
    const input = screen.getByRole('combobox', { name: 'Search make or model' });
    expect(input).toBeDisabled();
    await choose('Market', 'fr');
    const box = screen.getByRole('combobox', { name: 'Search make or model' });
    fireEvent.change(box, { target: { value: 'mod' } });
    await screen.findByRole('option', { name: 'Maker Model T' }, WAIT);
    fireEvent.keyDown(box, { key: 'ArrowDown' });
    fireEvent.keyDown(box, { key: 'Enter' });
    expect(box).toHaveValue('Maker Model T');
    expect(box).toHaveAttribute('aria-expanded', 'false');
    await waitFor(() => {
      expect(screen.getByRole('combobox', { name: 'Year and version' })).toBeEnabled();
    });
    expect(screen.getByRole('combobox', { name: 'Make' })).toHaveValue('Maker');
    expect(screen.getByRole('combobox', { name: 'Model' })).toHaveValue('Model T');
    expect(screen.getByRole('combobox', { name: 'Year and version' })).toHaveValue('');
    expect(search).toHaveBeenCalledWith('fr', 'mod', expect.anything());
  });
});

describe('route-adjusted estimate', () => {
  it('predicts, evaluates a second time and keeps the rating result', async () => {
    const { api, predict } = mount();
    await prepare();
    await pickVehicle();
    await submit();
    const region = await panel();
    await within(region).findByText('Per passenger, route-adjusted', {}, WAIT);
    expect(predict.mock.calls[0]?.[0]).toEqual({
      vehicle: {
        powertrain: 'petrol',
        consumption: { value: '5.4', unit: 'l_per_100km' },
        rating_cycle: 'wltp',
      },
      route: {
        distance_km: '143.512',
        duration_seconds: 5700,
        ascent_m: '310',
        descent_m: '290',
      },
      occupant_count: 3,
    });
    expect(api.requests).toHaveLength(2);
    expect(api.requests[0]?.vehicle.consumption_basis).toBe('official_rating');
    expect(api.requests[1]?.vehicle).toEqual({
      energy_type: 'gasoline',
      consumption: {
        value: '6.13',
        unit: 'l_per_100km',
        source: {
          kind: 'provider',
          provider_id: 'test.model',
          retrieved_at: '2026-12-04T10:00:00Z',
        },
      },
      consumption_basis: 'official_rating',
    });
    expect(api.requests[1]?.trip).toEqual(api.requests[0]?.trip);
    expect(api.requests[1]).not.toHaveProperty('advertised_price');
    for (const text of [
      '6.13 L/100 km',
      '5.20 to 7.40 L/100 km',
      'the real figure can easily fall outside this',
      '8.4% less fuel',
      '3.0% more fuel',
      'Vehicle weight',
      'Synthetic licence',
      '17.2% with this model, against 21.5% when ignoring the route',
      'No above or below verdict',
      'often understate real-world consumption',
      'highest value of the published range',
      'Low confidence',
    ]) {
      expect(region).toHaveTextContent(text);
    }
    expect(within(region).getByRole('link', { name: 'Synthetic driving data' })).toHaveAttribute(
      'href',
      'https://example.test/data',
    );
    expect(screen.getByText('Suggested contribution per passenger')).toBeInTheDocument();
  });

  it.each([
    [
      'says why when unavailable',
      () =>
        Promise.resolve(
          ok<PredictionResponse>({
            status: 'unavailable',
            reason: 'model_not_available',
            generated_at: '2026-12-04T10:00:00Z',
          }),
        ),
      /prediction model is not installed/,
    ],
    [
      'gives the tested limits for a trip outside them',
      () =>
        Promise.resolve(
          ok<PredictionResponse>({
            status: 'unavailable',
            reason: 'outside_model_range',
            generated_at: '2026-12-04T10:00:00Z',
            supported_range: {
              distance_max_km: '20.1',
              speed_min_kmh: '13.1',
              speed_max_kmh: '87.9',
            },
          }),
        ),
      /Tested trips: up to 20\.1 km, with average speeds from 13\.1 to 87\.9 km\/h/,
    ],
    ['says so when the call fails', () => Promise.resolve(down<PredictionResponse>()), /could not/],
  ])('%s and leaves the rating result', async (_name, predict, text) => {
    const { api } = mount({ predict });
    await prepare();
    await pickVehicle();
    await submit();
    const region = await panel();
    await waitFor(() => {
      expect(region).toHaveTextContent(text);
    });
    expect(api.requests).toHaveLength(1);
    expect(screen.getByText('Suggested contribution per passenger')).toBeInTheDocument();
  });

  it('keeps the prediction but says so when its cost cannot be calculated', async () => {
    const { api } = mount({}, [E1_OK, { kind: 'network_error', reason: 'network' }]);
    await prepare();
    await pickVehicle();
    await submit();
    const region = await panel();
    await within(region).findByText(/cost for this predicted consumption could not/, {}, WAIT);
    expect(region).toHaveTextContent('6.13');
    expect(api.requests).toHaveLength(2);
  });

  it('does not call for an overridden figure', async () => {
    const { predict } = mount();
    await prepare();
    await pickVehicle();
    fireEvent.click(screen.getByRole('button', { name: 'Use my own figure' }));
    fireEvent.change(screen.getByRole('textbox', { name: 'Consumption' }), {
      target: { value: '6' },
    });
    await submit();
    expect(await panel()).toHaveTextContent('Not available');
    expect(predict).not.toHaveBeenCalled();
  });

  it('does not call, and shows no panel, for a typed distance', async () => {
    const { predict } = mount();
    await prepare();
    await pickVehicle();
    fireEvent.click(at(screen.getAllByRole('button', { name: 'Enter the distance yourself' }), 0));
    await submit();
    expect(screen.queryByRole('region', { name: HEADING })).not.toBeInTheDocument();
    expect(predict).not.toHaveBeenCalled();
  });

  it('asks with the EPA cycle for the US market only', async () => {
    const us: Variant = { ...VARIANT };
    const catalogue = vehicleCatalogue(us);
    const { predict } = mount({
      vehicles: async (query, signal) => {
        const outcome = await catalogue(query, signal);
        if (outcome.kind !== 'ok' || outcome.data.markets === undefined) return outcome;
        return ok({ markets: outcome.data.markets.map((m) => ({ ...m, id: 'us' })) });
      },
    });
    await prepare();
    await choose('Market', 'us');
    await choose('Make', 'Maker');
    await choose('Model', 'Model T');
    await choose('Year and version', 'v1');
    await submit();
    await waitFor(() => {
      expect(predict).toHaveBeenCalled();
    });
    expect(predict.mock.calls[0]?.[0].vehicle.rating_cycle).toBe('epa_label');
  });
});
