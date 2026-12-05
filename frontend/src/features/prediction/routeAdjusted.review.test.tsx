// Agent 5 independent review of the route-adjusted panel and vehicle search. All figures are
// SYNTHETIC. Finding numbers refer to docs/reviews/prediction-review.md.
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { LookupApi, LookupOutcome, PredictionResponse } from '../../api/lookups';
import type { EvaluateOutcome } from '../../api/types';
import { App } from '../../App';
import { at, fakeApi, resultOf } from '../../test/fixtures';
import {
  PRICE,
  VARIANT,
  fakeLookups,
  ok,
  vehicleCatalogue,
  type FakeLookupOptions,
} from '../../test/lookups';
import { renderWithIntl } from '../../test/render';

const E1_OK: EvaluateOutcome = { kind: 'ok', origin: 'http', result: resultOf('E1') };
const WAIT = { timeout: 3000 };
const HEADING = 'Route-adjusted estimate (experimental)';

const predicted = (value: string): PredictionResponse => ({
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
  consumption: { value, unit: 'l_per_100km' },
  factors: [{ code: 'route_speed', effect_percent: '-9.5' }],
  limitations: ['experimental_model'],
});

function mount(options: FakeLookupOptions = {}) {
  const api = fakeApi({ evaluate: [E1_OK] });
  const predict = vi.fn(options.predict ?? (() => Promise.resolve(ok(predicted('6.13')))));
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

const estimate = () => screen.getByRole('button', { name: /Estimate the contribution|Update/ });

async function submit() {
  fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
  fireEvent.click(screen.getByRole('radio', { name: '3' }));
  fireEvent.change(screen.getByRole('textbox', { name: /^Price per passenger/ }), {
    target: { value: '15.00' },
  });
  fireEvent.click(estimate());
  await screen.findByRole('heading', { name: 'Your estimate' });
}

const panel = () => screen.findByRole('region', { name: HEADING }, WAIT);

async function shownPanel() {
  mount();
  await prepare();
  await pickVehicle();
  await submit();
  const region = await panel();
  await within(region).findByText('Per passenger, route-adjusted', {}, WAIT);
  return region;
}

describe('stale results and eligibility (hold)', () => {
  it('aborts the earlier prediction and never shows its late answer', async () => {
    const pending: ((outcome: LookupOutcome<PredictionResponse>) => void)[] = [];
    const signals: AbortSignal[] = [];
    mount({
      predict: (_request, signal) => {
        signals.push(signal);
        return new Promise((resolve) => pending.push(resolve));
      },
    });
    await prepare();
    await pickVehicle();
    await submit();
    await waitFor(() => {
      expect(pending).toHaveLength(1);
    });
    fireEvent.click(estimate());
    await waitFor(() => {
      expect(pending).toHaveLength(2);
    });
    expect(signals[0]?.aborted).toBe(true);
    await act(async () => {
      at(pending, 1)(ok(predicted('7.77')));
      at(pending, 0)(ok(predicted('1.11')));
      await Promise.resolve();
    });
    const region = await panel();
    await waitFor(() => {
      expect(region).toHaveTextContent('7.77');
    });
    expect(region).not.toHaveTextContent('1.11');
  });

  it('does not ask after the energy type was changed under a looked-up rating', async () => {
    const { predict } = mount();
    await prepare();
    await pickVehicle();
    fireEvent.click(screen.getByRole('button', { name: 'Use my own figure' }));
    fireEvent.click(screen.getByRole('radio', { name: 'Diesel' }));
    // The looked-up figure is removed with the energy type, so nothing can be predicted from it.
    expect(screen.getByRole('textbox', { name: 'Consumption' })).toHaveValue('');
    expect(predict).not.toHaveBeenCalled();
  });
});

describe('review findings (fixed)', () => {
  it('PR-01: draws no verdict from the experimental figure', async () => {
    const region = await shownPanel();
    expect(region).toHaveTextContent('No above or below verdict');
    expect(region).not.toHaveTextContent(/This offer is (above|below|within)/);
  });

  it('PR-03: an out-of-range trip shows the reason outside any collapsed section', async () => {
    mount({
      predict: () =>
        Promise.resolve(
          ok<PredictionResponse>({
            status: 'unavailable',
            reason: 'outside_model_range',
            generated_at: '2026-12-04T10:00:00Z',
          }),
        ),
    });
    await prepare();
    await pickVehicle();
    await submit();
    const region = await panel();
    const reason = await within(region).findByText(
      /outside what the model was tested on/,
      {},
      WAIT,
    );
    expect(reason.closest('details')).toBeNull();
    expect(region).not.toHaveTextContent('L/100 km');
  });

  it('PR-02: does not claim a comparison against the official rating', async () => {
    const region = await shownPanel();
    expect(region).not.toHaveTextContent('using the rating alone');
  });

  it('PR-09: scrolls the keyboard-highlighted vehicle match into view', async () => {
    const scroll = vi.fn();
    const original = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollIntoView');
    Element.prototype.scrollIntoView = scroll;
    try {
      const matches = Array.from({ length: 20 }, (_v, n) => ({
        make: 'Maker',
        model: `M${String(n)}`,
      }));
      mount({ search: () => Promise.resolve(ok({ matches })) });
      await prepare();
      await choose('Market', 'fr');
      const box = screen.getByRole('combobox', { name: 'Search make or model' });
      fireEvent.change(box, { target: { value: 'mak' } });
      await screen.findByRole('option', { name: 'Maker M19' }, WAIT);
      scroll.mockClear();
      fireEvent.keyDown(box, { key: 'ArrowUp' }); // the last option, far below an 18rem list
      expect(box.getAttribute('aria-activedescendant')).toMatch(/-option-19$/);
      expect(scroll).toHaveBeenCalled();
    } finally {
      if (original === undefined) Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
      else Object.defineProperty(Element.prototype, 'scrollIntoView', original);
    }
  });
});
