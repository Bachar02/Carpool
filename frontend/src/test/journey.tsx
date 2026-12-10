// Drives the whole route-first journey in any catalogue locale (accessibility tests, M4a).
// Every place, route, vehicle, price and prediction below is SYNTHETIC (see ./lookups.ts).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createIntl } from 'react-intl';
import { vi } from 'vitest';
import type { LookupApi, PredictionResponse, Route } from '../api/lookups';
import type { EvaluateOutcome } from '../api/types';
import { App } from '../App';
import { fieldDomId } from '../features/evaluation/form/fields';
import { LocaleRoot } from '../i18n/LocaleRoot';
import { formattingLocale, getMessages } from '../i18n/locales';
import { at, fakeApi, resultOf, type FakeApi } from './fixtures';
import { PRICE, PROVENANCE, ROUTES, VARIANT, fakeLookups, ok, vehicleCatalogue } from './lookups';
import type { FakeLookupOptions } from './lookups';

export const LOCALES = ['en', 'fr', 'ar'] as const;
export type Locale = (typeof LOCALES)[number];
export const WAIT = { timeout: 3000 };
export const E1_OK: EvaluateOutcome = { kind: 'ok', origin: 'http', result: resultOf('E1') };

/** A route with the optional enrichments, so that every route fact and bar is rendered. */
export const RICH_ROUTE: Route = {
  ...at(ROUTES, 0),
  elevation: { ascent_m: '310', descent_m: '290' },
  speed_profile: [
    { speed_band: 'under_30', distance_km: '10', share_percent: '7' },
    { speed_band: 'over_90', distance_km: '133.512', share_percent: '93' },
  ],
};

export const PREDICTED: PredictionResponse = {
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
  factors: [{ code: 'route_speed', effect_percent: '-8.4' }],
  inputs: [
    { name: 'distance', origin: 'supplied' },
    { name: 'traffic', origin: 'unavailable' },
  ],
  limitations: ['experimental_model', 'no_live_traffic'],
};

/** Message text in a locale, formatted exactly as the app formats it. */
export function messageIn(locale: Locale) {
  const intl = createIntl({
    locale: formattingLocale(locale),
    defaultLocale: 'en',
    messages: getMessages(locale),
  });
  return (id: string, values?: Record<string, string | number>) =>
    intl.formatMessage({ id }, values);
}

/** Lookups with every provider answering (vehicle, price, routes with enrichments, prediction). */
export function richLookups(options: FakeLookupOptions = {}): LookupApi {
  return fakeLookups({
    vehicles: vehicleCatalogue(VARIANT),
    prices: () => Promise.resolve(ok({ prices: [PRICE] })),
    routes: () =>
      Promise.resolve(
        ok({
          routes: [RICH_ROUTE, at(ROUTES, 1)],
          provenance: PROVENANCE,
          attribution: { text: 'Synthetic attribution', url: 'https://example.test/' },
        }),
      ),
    predict: () => Promise.resolve(ok(PREDICTED)),
    ...options,
  });
}

/** Mounts the app as main.tsx does (LocaleRoot sets the document's lang, dir and title). */
export function mountApp(
  locale: Locale,
  lookups: LookupApi = richLookups(),
  evaluate: EvaluateOutcome[] = [E1_OK],
): FakeApi {
  const api = fakeApi({ evaluate });
  vi.spyOn(console, 'error');
  render(
    <LocaleRoot initial={locale}>
      <App createApi={() => Promise.resolve(api)} createLookups={() => Promise.resolve(lookups)} />
    </LocaleRoot>,
  );
  return api;
}

/** Undoes what LocaleRoot did to the document. */
export function resetDocument() {
  document.documentElement.lang = '';
  document.documentElement.dir = '';
  document.title = '';
}

export function byId(id: string): HTMLElement {
  const element = document.getElementById(id);
  if (element === null) throw new Error(`No element #${id}`);
  return element;
}

export async function pickPlace(locale: Locale, field: 'journey.from' | 'journey.to', text: string) {
  const t = messageIn(locale);
  const input = await screen.findByRole('combobox', { name: t(field) });
  fireEvent.focus(input);
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(await screen.findByRole('option', { name: new RegExp(text) }, WAIT));
}

export async function pickJourney(locale: Locale) {
  await pickPlace(locale, 'journey.from', 'Alpha');
  await pickPlace(locale, 'journey.to', 'Beta');
  await screen.findByRole(
    'radio',
    { name: new RegExp(messageIn(locale)('route.variant.recommended')) },
    WAIT,
  );
}

async function choose(label: string, value: string) {
  const select = await screen.findByRole('combobox', { name: label }, WAIT);
  await waitFor(() => {
    if (!(select as HTMLSelectElement).disabled) return;
    throw new Error(`${label} is still disabled`);
  }, WAIT);
  fireEvent.change(select, { target: { value } });
}

export async function pickVehicle(locale: Locale) {
  const t = messageIn(locale);
  await choose(t('vehicle.market'), 'fr');
  await choose(t('vehicle.make'), 'Maker');
  await choose(t('vehicle.model'), 'Model T');
  await choose(t('vehicle.variant'), 'v1');
}

/** Applies the price reference, three occupants, an advertised price, then submits. */
export async function finishAndSubmit(locale: Locale) {
  const t = messageIn(locale);
  fireEvent.click(await screen.findByRole('button', { name: t('price.use') }, WAIT));
  fireEvent.click(byId(`${fieldDomId('occupantCount')}-3`));
  fireEvent.change(byId(fieldDomId('advertisedAmount')), { target: { value: '15.00' } });
  fireEvent.click(screen.getByRole('button', { name: t('form.submit') }));
  await screen.findByRole('heading', { name: t('results.heading') }, WAIT);
}
