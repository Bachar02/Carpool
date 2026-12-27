import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { EvaluateOutcome } from '../../api/types';
import type { LookupApi, Variant } from '../../api/lookups';
import { App } from '../../App';
import { at, fakeApi, resultOf } from '../../test/fixtures';
import {
  PRICE,
  PROVENANCE,
  VARIANT,
  down,
  fakeLookups,
  ok,
  vehicleCatalogue,
  type FakeLookupOptions,
} from '../../test/lookups';
import { RICH_ROUTE } from '../../test/journey';
import { renderWithIntl } from '../../test/render';

const E1_OK: EvaluateOutcome = { kind: 'ok', origin: 'http', result: resultOf('E1') };
const WAIT = { timeout: 3000 };

function mount(options: FakeLookupOptions = {}) {
  const api = fakeApi({ evaluate: [E1_OK] });
  const lookups: LookupApi = fakeLookups({
    vehicles: vehicleCatalogue(VARIANT),
    prices: () => Promise.resolve(ok({ prices: [PRICE] })),
    ...options,
  });
  renderWithIntl(
    <App createApi={() => Promise.resolve(api)} createLookups={() => Promise.resolve(lookups)} />,
  );
  return api;
}

async function pickPlace(field: 'From' | 'To', text: string, name: RegExp) {
  const input = await screen.findByRole('combobox', { name: field });
  fireEvent.focus(input);
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(await screen.findByRole('option', { name }, WAIT));
}

async function pickJourney() {
  await pickPlace('From', 'Alpha', /Alphaville/);
  await pickPlace('To', 'Beta', /Betaville/);
}

async function choose(label: string, value: string) {
  const select = screen.getByRole('combobox', { name: label });
  await waitFor(() => {
    expect(select).toBeEnabled();
  });
  fireEvent.change(select, { target: { value } });
}

async function pickVehicle() {
  await screen.findByRole('combobox', { name: 'Market' });
  await choose('Market', 'fr');
  await choose('Make', 'Maker');
  await choose('Model', 'Model T');
  await choose('Year and version', 'v1');
}

const click = (name: string | RegExp) => {
  fireEvent.click(screen.getByRole('button', { name }));
};
const change = (name: string | RegExp, value: string) => {
  fireEvent.change(screen.getByRole('textbox', { name }), { target: { value } });
};

function finish(advertised = '15.00') {
  fireEvent.click(screen.getByRole('radio', { name: '3' }));
  change(/^Price per passenger/, advertised);
  click(/Estimate the contribution|Update the estimate/);
}

/** The secondary link under the search (the form repeats it next to the route distance). */
const enterDistance = () => {
  fireEvent.click(at(screen.getAllByRole('button', { name: 'Enter the distance yourself' }), 0));
};

const ROUTE_SOURCE = { kind: 'provider', ...PROVENANCE };
const VEHICLE_SOURCE = { kind: 'provider', ...VARIANT.provenance };
const PRICE_SOURCE = {
  kind: 'provider',
  provider_id: PRICE.provider_id,
  retrieved_at: PRICE.retrieved_at,
};

describe('route-first journey', () => {
  it('copies untouched looked-up values with their provenance and shows the journey', async () => {
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const api = mount();
    await pickJourney();
    expect(await screen.findByRole('radio', { name: /Suggested route/ })).toBeChecked();
    await pickVehicle();
    // Nothing is applied to the price until the user asks.
    expect(screen.getByRole('textbox', { name: 'Price' })).toHaveValue('');
    expect(screen.getByRole('combobox', { name: 'Currency' })).toHaveValue('');
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    finish();
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(api.requests[0]).toMatchObject({
      trip: { distance: { value: '143.512', unit: 'km', source: ROUTE_SOURCE } },
      vehicle: {
        energy_type: 'gasoline',
        consumption: { value: '5.4', unit: 'l_per_100km', source: VEHICLE_SOURCE },
        consumption_basis: 'official_rating',
      },
      energy_price: {
        amount: '2.525',
        currency: 'TND',
        per_unit: 'l',
        observed_on: '2026-11-30',
        source: PRICE_SOURCE,
      },
    });
    expect(api.requests[0]?.advertised_price).toEqual({ amount: '15.00', currency: 'TND' });
    expect(document.querySelector('.journey-line')).toHaveTextContent('Alphaville to Betaville');
    expect(setItem).not.toHaveBeenCalled();
  });

  it('turns edited values into user-entered ones', async () => {
    const api = mount();
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    await pickVehicle();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    click('Use my own figure');
    change('Consumption', '6');
    change('Price', '2.6');
    enterDistance();
    expect(screen.getByRole('textbox', { name: 'Distance' })).toHaveValue('143.512');
    change('Distance', '150');
    finish();
    await waitFor(() => {
      expect(api.requests).toHaveLength(1);
    });
    const request = api.requests[0];
    const user = { kind: 'user_entered' };
    expect(request?.trip.distance).toEqual({ value: '150', unit: 'km', source: user });
    expect(request?.vehicle.consumption.source).toEqual(user);
    expect(request?.energy_price).toEqual({
      amount: '2.6',
      currency: 'TND',
      per_unit: 'l',
      source: user,
    });
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(document.querySelector('.journey-line')).not.toHaveTextContent('Alphaville');
  });

  it('keeps the provider source when manual distance is opened but not edited', async () => {
    const api = mount();
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    enterDistance();
    click(/My car isn’t listed/);
    change('Consumption', '6');
    fireEvent.click(screen.getByRole('radio', { name: /^Measured/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    finish();
    await waitFor(() => {
      expect(api.requests).toHaveLength(1);
    });
    expect(api.requests[0]?.trip.distance.source).toEqual(ROUTE_SOURCE);
  });

  it('uses the chosen alternative route', async () => {
    const api = mount();
    await pickJourney();
    fireEvent.click(await screen.findByRole('radio', { name: /Avoiding motorways/ }));
    click(/My car isn’t listed/);
    change('Consumption', '6');
    fireEvent.click(screen.getByRole('radio', { name: /^Measured/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    finish();
    await waitFor(() => {
      expect(api.requests[0]?.trip.distance.value).toBe('156.04');
    });
  });

  it('never relabels a typed advertised price when a reference switches currency', async () => {
    const api = mount();
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    await pickVehicle();
    await choose('Currency', 'EUR');
    change(/^Price per passenger/, '15.00');
    await screen.findByRole('button', { name: 'Use this price' });
    expect(document.body).toHaveTextContent('price currency from EUR to TND');
    click('Use this price');
    fireEvent.click(screen.getByRole('radio', { name: '3' }));
    click('Estimate the contribution');
    await waitFor(() => {
      expect(api.requests[0]?.advertised_price).toEqual({ amount: '15.00', currency: 'EUR' });
    });
    expect(api.requests[0]?.energy_price.currency).toBe('TND');
  });

  it('says before use that a reference may be outdated, and that typed expenses go', async () => {
    mount();
    await pickJourney();
    await choose('Currency', 'EUR');
    click('Add the toll');
    change('Amount', '10');
    await screen.findByRole('button', { name: 'Use this price' });
    expect(document.body).toHaveTextContent('Observed November 30, 2026');
    expect(document.body).toHaveTextContent('May be outdated: regulated prices');
    expect(document.body).toHaveTextContent('expense amounts you typed will be cleared');
    click('Use this price');
    expect(screen.getByRole('textbox', { name: 'Amount' })).toHaveValue('');
    expect(document.body).toHaveTextContent('so the expense amounts you typed were cleared');
    change('Amount', '3');
    expect(document.body).not.toHaveTextContent('were cleared');
  });

  it('says that a replaced vehicle figure is the user’s own', async () => {
    mount();
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    await pickVehicle();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    click('Use my own figure');
    change('Consumption', '6');
    fireEvent.click(screen.getByRole('radio', { name: /^Measured/ }));
    finish();
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(document.querySelector('.journey-line')).toHaveTextContent(
      'uses the consumption figure you entered',
    );
  });

  it('clears a typed price, visibly, when the chosen vehicle uses another unit', async () => {
    mount({
      vehicles: vehicleCatalogue({
        ...VARIANT,
        powertrain: 'electric',
        energy_type: 'electricity',
        consumption: { value: '15', unit: 'kwh_per_100km', basis: 'official_rating' },
      }),
    });
    await pickJourney();
    change('Price', '2.6');
    await pickVehicle();
    expect(screen.getByRole('textbox', { name: 'Price' })).toHaveValue('');
    expect(document.body).toHaveTextContent('The price you typed was cleared');
  });

  it('asks for the consumption when the dataset has none', async () => {
    const bare: Variant = { ...VARIANT };
    delete bare.consumption;
    mount({ vehicles: vehicleCatalogue(bare) });
    await pickJourney();
    await pickVehicle();
    expect(screen.getByText(/no usable consumption figure/)).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Consumption' })).toHaveValue('');
  });

  it('withholds the position label for a plug-in hybrid, even without the warning', async () => {
    const api = mount({
      vehicles: vehicleCatalogue({ ...VARIANT, powertrain: 'plug_in_hybrid' }),
    });
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    await pickVehicle();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    finish();
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(api.requests).toHaveLength(1);
    const card = screen.getByRole('region', { name: 'The price you were quoted' });
    expect(within(card).getByText('No comparison label for this offer')).toBeInTheDocument();
    expect(card).toHaveTextContent('The selected vehicle is a plug-in hybrid');
    expect(card).not.toHaveTextContent(/This offer is (above|below|within)/);
    expect(card.querySelector('.price-scale, [aria-current]')).toBeNull();
  });

  it('offers manual distance when routing fails, and retries', async () => {
    const routes = vi
      .fn<LookupApi['findRoutes']>()
      .mockResolvedValueOnce({ kind: 'failed', reason: 'no_route' })
      .mockResolvedValue(down());
    mount({ routes });
    await pickJourney();
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('No driving route');
    fireEvent.click(within(alert).getByRole('button', { name: 'Try again' }));
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('not available');
    });
    fireEvent.click(
      within(screen.getByRole('alert')).getByRole('button', {
        name: 'Enter the distance yourself',
      }),
    );
    expect(screen.getByRole('textbox', { name: 'Distance' })).toHaveFocus();
  });

  it('keeps the manual path open when vehicle and price lookups fail', async () => {
    mount({
      vehicles: () => Promise.resolve(down()),
      prices: () => Promise.resolve(down()),
    });
    await pickJourney();
    await waitFor(() => {
      expect(screen.getAllByRole('alert')).toHaveLength(2);
    });
    fireEvent.click(at(screen.getAllByRole('button', { name: /My car isn’t listed/ }), 0));
    expect(screen.getByRole('textbox', { name: 'Consumption' })).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Price' })).toBeEnabled();
  });

  it('drops the looked-up distance and price when the journey changes', async () => {
    mount();
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    fireEvent.change(screen.getByRole('combobox', { name: 'From' }), { target: { value: 'x' } });
    expect(screen.queryByRole('radio', { name: /Suggested route/ })).toBeNull();
    expect(screen.getByText(/No route selected yet/)).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Price' })).toHaveValue('');
  });

  /** The suggested route with speeds and tolls, for a car whose rating has speed phases. */
  const detailed = {
    routes: () =>
      Promise.resolve(
        ok({
          routes: [{ ...RICH_ROUTE, has_toll: true }],
          provenance: PROVENANCE,
          attribution: { text: 'Synthetic attribution', url: 'https://example.test/' },
        }),
      ),
    vehicles: vehicleCatalogue({
      ...VARIANT,
      consumption: {
        value: '5.4',
        unit: 'l_per_100km',
        basis: 'official_rating',
        cycle: 'wltp',
        phases: { low: '7.0', medium: '5.2', high: '4.7', extra_high: '5.9' },
      },
    }),
  } satisfies FakeLookupOptions;

  it('sends the route’s speeds and tolls and the rating’s test and phases', async () => {
    const api = mount(detailed);
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    await pickVehicle();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    finish();
    await waitFor(() => {
      expect(api.requests).toHaveLength(1);
    });
    expect(api.requests[0]?.trip.speed_profile).toEqual([
      { speed_band: 'under_30', distance_km: '10' },
      { speed_band: 'over_90', distance_km: '133.512' },
    ]);
    expect(api.requests[0]?.trip.has_toll).toBe(true);
    expect(api.requests[0]?.vehicle.official_rating).toEqual({
      cycle: 'wltp',
      phases: { low: '7.0', medium: '5.2', high: '4.7', extra_high: '5.9' },
    });
  });

  it('drops what no longer holds when the distance or the figure is the user’s own', async () => {
    const api = mount(detailed);
    await pickJourney();
    await screen.findByRole('radio', { name: /Suggested route/ });
    await pickVehicle();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    click('Use my own figure');
    change('Consumption', '6');
    expect(screen.getByRole('combobox', { name: 'Test behind the rating' })).toHaveValue('wltp');
    enterDistance();
    change('Distance', '150');
    finish();
    await waitFor(() => {
      expect(api.requests).toHaveLength(1);
    });
    expect(api.requests[0]?.trip).not.toHaveProperty('speed_profile');
    expect(api.requests[0]?.trip).not.toHaveProperty('has_toll');
    // The test behind the figure stays visible in the form, so it is still sent; phases are not.
    expect(api.requests[0]?.vehicle.official_rating).toEqual({ cycle: 'wltp' });
  });

  it('asks for the toll of a toll route until one is entered', async () => {
    mount(detailed);
    await pickJourney();
    const expenses = await screen.findByRole('region', { name: 'Other trip expenses' });
    // The section is there before the route is; the notice follows the route.
    await waitFor(() => {
      expect(expenses).toHaveTextContent('The selected route has tolls');
    });
    click('Add the toll');
    expect(screen.getByRole('combobox', { name: 'Type' })).toHaveValue('toll');
    expect(expenses).not.toHaveTextContent('The selected route has tolls');
    expect(screen.getByRole('button', { name: 'Add an expense' })).toBeInTheDocument();
  });

  it('shows a reference currency that is missing from the currency list', async () => {
    mount({ prices: () => Promise.resolve(ok({ prices: [{ ...PRICE, currency: 'ZMW' }] })) });
    await pickJourney();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this price' }));
    expect(screen.getByRole('combobox', { name: 'Currency' })).toHaveValue('ZMW');
    expect(screen.getByRole('combobox', { name: 'Advertised price currency' })).toHaveValue('ZMW');
  });
});
