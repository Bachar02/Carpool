// Agent 5 second review of the prediction fixes (docs/reviews/prediction-rereview.md). All figures
// are SYNTHETIC. Finding numbers refer to docs/reviews/prediction-review.md.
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
  fakeLookups,
  ok,
  vehicleCatalogue,
  type FakeLookupOptions,
} from '../../test/lookups';
import { renderWithIntl } from '../../test/render';

const WAIT = { timeout: 3000 };
const HEADING = 'Route-adjusted estimate (experimental)';
const outcome = (id: string): EvaluateOutcome => ({
  kind: 'ok',
  origin: 'http',
  result: resultOf(id),
});

const predicted: PredictionResponse = {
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
  rated_consumption: { value: '6.70', unit: 'l_per_100km' },
  factors: [{ code: 'route_speed', effect_percent: '-8.4' }],
  limitations: ['experimental_model'],
};

const unavailable = (reason: NonNullable<PredictionResponse['reason']>): PredictionResponse => ({
  status: 'unavailable',
  reason,
  generated_at: '2026-12-04T10:00:00Z',
  ...(reason === 'outside_model_range'
    ? {
        supported_range: {
          distance_max_km: '20.1',
          speed_min_kmh: '13.1',
          speed_max_kmh: '87.9',
        },
      }
    : {}),
});

/** One market, as the shared catalogue, but with a chosen id. */
function catalogueFor(market: string, variant: Variant): LookupApi['browseVehicles'] {
  const base = vehicleCatalogue(variant);
  return (query, signal) => {
    if (query.market !== undefined || query.make !== undefined || query.model !== undefined) {
      return base(query, signal);
    }
    return Promise.resolve(
      ok({
        markets: [
          {
            id: market,
            dataset_name: 'Synthetic dataset',
            dataset_url: 'https://example.test/vehicles',
            retrieved_on: '2026-11-01',
          },
        ],
      }),
    );
  };
}

function mount(
  options: FakeLookupOptions & { second?: EvaluateOutcome; prediction?: PredictionResponse } = {},
) {
  const api = fakeApi({ evaluate: [outcome('E1'), options.second ?? outcome('E1')] });
  const predict = vi.fn(
    options.predict ?? (() => Promise.resolve(ok(options.prediction ?? predicted))),
  );
  const lookups: LookupApi = fakeLookups({
    vehicles: vehicleCatalogue(VARIANT),
    prices: () => Promise.resolve(ok({ prices: [PRICE] })),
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

async function journey(market = 'fr') {
  await pickPlace('From', 'Alpha', /Alphaville/);
  await pickPlace('To', 'Beta', /Betaville/);
  await screen.findByRole('radio', { name: /Suggested route/ }, WAIT);
  await screen.findByRole('combobox', { name: 'Market' });
  await choose('Market', market);
  await choose('Make', 'Maker');
  await choose('Model', 'Model T');
  await choose('Year and version', 'v1');
  fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
  fireEvent.click(screen.getByRole('radio', { name: '3' }));
  fireEvent.change(screen.getByRole('textbox', { name: /^Price per passenger/ }), {
    target: { value: '15.00' },
  });
  fireEvent.click(screen.getByRole('button', { name: /Estimate the contribution|Update/ }));
  await screen.findByRole('heading', { name: 'Your estimate' });
}

const panel = () => screen.findByRole('region', { name: HEADING }, WAIT);

async function shownPanel() {
  const region = await panel();
  await within(region).findByText('Per passenger, route-adjusted', {}, WAIT);
  return region;
}

describe('amendment 2: the predicted figure as an official rating', () => {
  it('PR-04: sends basis official_rating and shows the understatement note exactly once', async () => {
    const { api } = mount();
    await journey();
    const region = await shownPanel();
    expect(api.requests[1]?.vehicle.consumption_basis).toBe('official_rating');
    // E1's result carries the official_rating_may_understate assumption.
    expect(resultOf('E1').assumptions.map((note) => note.code)).toContain(
      'official_rating_may_understate',
    );
    expect(region.textContent.match(/often understate/g)).toHaveLength(1);
  });

  it('PR-01: no verdict in the panel even when the second evaluation says above or below', async () => {
    for (const id of ['E3', 'E9']) {
      expect(resultOf(id).comparison.status).toBe('compared');
    }
    mount({ second: outcome('E3') });
    await journey();
    const region = await shownPanel();
    expect(region).not.toHaveTextContent(/This offer is (above|below|within)/);
    expect(region).toHaveTextContent('No above or below verdict');
  });

  // Defect (re-review RR-01): prediction.costRange still attributes the cost range to "an
  // estimated consumption", which is no longer the basis sent. Expected to fail until fixed.
  it('RR-01: the cost-range note matches the official-rating basis', async () => {
    mount();
    await journey();
    const region = await shownPanel();
    expect(region).not.toHaveTextContent('allowance for an estimated consumption');
  });

  it('PR-06: the upper-value wording appears for a WLTP (fr) rating only', async () => {
    mount();
    await journey('fr');
    const region = await shownPanel();
    expect(region).toHaveTextContent('highest value of the published range');
  });

  it('PR-06: no upper-value wording for an EPA (us) rating', async () => {
    const { predict } = mount({ vehicles: catalogueFor('us', VARIANT) });
    await journey('us');
    const region = await shownPanel();
    expect(predict.mock.calls[0]?.[0].vehicle.rating_cycle).toBe('epa_label');
    expect(region).toHaveTextContent('often understate');
    expect(region).not.toHaveTextContent('published range');
  });
});

describe('no figure where none is supported', () => {
  it('hybrid: the withheld powertrain gets a reason and no second evaluation', async () => {
    const hybrid: Variant = { ...VARIANT, powertrain: 'hybrid' };
    const { api, predict } = mount({
      vehicles: vehicleCatalogue(hybrid),
      prediction: unavailable('unsupported_powertrain'),
    });
    await journey();
    const region = await panel();
    await within(region).findByText(/does not cover this type of fuel/, {}, WAIT);
    expect(predict.mock.calls[0]?.[0].vehicle.powertrain).toBe('hybrid');
    expect(api.requests).toHaveLength(1);
    expect(region).not.toHaveTextContent('L/100 km');
  });

  it('range gate: tested limits shown outside the details, no figure, no second evaluation', async () => {
    const { api } = mount({ prediction: unavailable('outside_model_range') });
    await journey();
    const region = await panel();
    const limits = await within(region).findByText(
      (_content, element) =>
        element?.tagName === 'P' && element.textContent.startsWith('Tested trips: up to 20.1 km'),
      {},
      WAIT,
    );
    expect(limits.closest('details')).toBeNull();
    expect(limits).toHaveTextContent('from 13.1 to 87.9 km/h');
    expect(api.requests).toHaveLength(1);
    expect(region).not.toHaveTextContent('L/100 km');
    expect(region).not.toHaveTextContent('often understate');
  });
});

describe('PR-10: zero-length routes', () => {
  const route = (distance: string, seconds: number): Route => ({
    ...at(ROUTES, 0),
    id: 'r0',
    distance: { value: distance, unit: 'km' },
    duration_seconds: seconds,
  });

  it.each([
    ['zero duration', route('12.5', 0)],
    ['zero distance', route('0.00', 600)],
  ])('%s: no prediction is asked and no panel is shown', async (_name, zero) => {
    const { predict } = mount({
      routes: () =>
        Promise.resolve(
          ok({
            routes: [zero],
            provenance: PROVENANCE,
            attribution: { text: 'x', url: 'https://example.test/' },
          }),
        ),
    });
    await pickPlace('From', 'Alpha', /Alphaville/);
    await pickPlace('To', 'Beta', /Betaville/);
    await screen.findByRole('radio', { name: /Suggested route/ }, WAIT);
    await choose('Market', 'fr');
    await choose('Make', 'Maker');
    await choose('Model', 'Model T');
    await choose('Year and version', 'v1');
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    fireEvent.click(screen.getByRole('button', { name: /Estimate the contribution|Update/ }));
    await new Promise((resolve) => setTimeout(resolve, 300));
    expect(predict).not.toHaveBeenCalled();
    expect(screen.queryByRole('region', { name: HEADING })).toBeNull();
  });
});

describe('PR-09: keyboard highlight stays visible', () => {
  it('scrolls the active option itself, with block nearest, on every move', async () => {
    const calls: { id: string; options: unknown }[] = [];
    const original = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollIntoView');
    Element.prototype.scrollIntoView = function record(this: Element, options?: unknown) {
      calls.push({ id: this.id, options });
    };
    try {
      const matches = Array.from({ length: 20 }, (_v, n) => ({
        make: 'Maker',
        model: `M${String(n)}`,
      }));
      mount({ search: () => Promise.resolve(ok({ matches })) });
      await pickPlace('From', 'Alpha', /Alphaville/);
      await pickPlace('To', 'Beta', /Betaville/);
      await screen.findByRole('combobox', { name: 'Market' }, WAIT);
      await choose('Market', 'fr');
      const box = screen.getByRole('combobox', { name: 'Search make or model' });
      fireEvent.change(box, { target: { value: 'mak' } });
      await screen.findByRole('option', { name: 'Maker M19' }, WAIT);
      Array.from({ length: 8 }).forEach(() => {
        fireEvent.keyDown(box, { key: 'ArrowDown' });
      });
      const active = box.getAttribute('aria-activedescendant');
      expect(active).toMatch(/-option-7$/);
      expect(calls).toHaveLength(8);
      expect(calls.at(-1)).toEqual({ id: active, options: { block: 'nearest' } });
    } finally {
      if (original === undefined) Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
      else Object.defineProperty(Element.prototype, 'scrollIntoView', original);
    }
  });
});
