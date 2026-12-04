import { describe, expect, it } from 'vitest';
import { fixture, referenceData, requestWithoutExpenses } from '../../../test/fixtures';
import { buildRequest } from './buildRequest';
import { createInitialFormState, withEnergyType, type FormState } from './formState';

const reference = referenceData();

function e1Form(): FormState {
  return {
    ...createInitialFormState(reference),
    distanceValue: '350',
    consumptionValue: '6.5',
    consumptionBasis: 'official_rating',
    priceAmount: '1.80',
    priceCurrency: 'EUR',
    occupantCount: 3,
    advertisedAmount: '15.00',
  };
}

describe('createInitialFormState', () => {
  it('pre-selects only visible, neutral defaults and leaves basis and occupants to the user', () => {
    const form = createInitialFormState(reference);
    expect(form).toMatchObject({
      distanceUnit: 'km',
      energyType: 'gasoline',
      consumptionUnit: 'l_per_100km',
      consumptionBasis: null,
      priceCurrency: '',
      pricePerUnit: 'l',
      occupantCount: null,
      costSharingMethod: reference.defaults.cost_sharing_method,
      expenses: [],
      advertisedCurrency: null,
    });
  });

  it('resets both units to the first valid ones when the energy type changes', () => {
    const form = { ...createInitialFormState(reference), consumptionUnit: 'mpg_us' as const };
    const electric = withEnergyType(form, reference, 'electricity');
    expect(electric.consumptionUnit).toBe('kwh_per_100km');
    expect(electric.pricePerUnit).toBe('kwh');
    expect(withEnergyType(electric, reference, 'diesel')).toMatchObject({
      consumptionUnit: 'l_per_100km',
      pricePerUnit: 'l',
    });
  });
});

describe('buildRequest', () => {
  it('builds exactly the E1 contract request (minus the optional empty expenses array)', () => {
    const built = buildRequest(e1Form());
    const expected = requestWithoutExpenses('E1');
    expect(built).toEqual({ ok: true, request: expected });
  });

  it('omits every optional part that is empty', () => {
    const built = buildRequest({ ...e1Form(), advertisedAmount: '   ', observedOn: '' });
    expect(built.ok).toBe(true);
    if (!built.ok) return;
    expect(built.request).not.toHaveProperty('advertised_price');
    expect(built.request).not.toHaveProperty('additional_expenses');
    expect(built.request.energy_price).not.toHaveProperty('observed_on');
    expect(JSON.stringify(built.request)).not.toContain('null');
  });

  it('sends trimmed strings exactly as typed, never parsed or normalized', () => {
    const built = buildRequest({
      ...e1Form(),
      distanceValue: ' 0350.50 ',
      consumptionValue: '6,5',
      priceAmount: '1e3',
    });
    expect(built.ok && built.request.trip.distance.value).toBe('0350.50');
    expect(built.ok && built.request.vehicle.consumption.value).toBe('6,5');
    expect(built.ok && built.request.energy_price.amount).toBe('1e3');
  });

  it('builds the E2 request: miles, US units, a toll in the price currency, passengers only', () => {
    const form: FormState = {
      ...createInitialFormState(reference),
      distanceValue: '220',
      distanceUnit: 'mi',
      consumptionValue: '30',
      consumptionUnit: 'mpg_us',
      consumptionBasis: 'measured',
      priceAmount: '3.60',
      priceCurrency: 'USD',
      pricePerUnit: 'gal_us',
      expenses: [{ id: 'a', kind: 'toll', amount: '12.00' }],
      occupantCount: 4,
      costSharingMethod: 'equal_passengers_only',
      advertisedAmount: '20.00',
    };
    expect(buildRequest(form)).toEqual({ ok: true, request: fixture('E2').request });
  });

  it('sends observed_on as typed and the advertised currency when changed (E5, E10)', () => {
    const e10 = buildRequest({
      ...e1Form(),
      consumptionBasis: 'measured',
      observedOn: '2026-11-01',
    });
    const expectedE10 = requestWithoutExpenses('E10');
    expect(e10).toEqual({ ok: true, request: expectedE10 });

    const e5 = buildRequest({ ...e1Form(), advertisedCurrency: 'USD' });
    const expectedE5 = requestWithoutExpenses('E5');
    expect(e5).toEqual({ ok: true, request: expectedE5 });
  });

  it('defaults the advertised currency to the energy-price currency', () => {
    const built = buildRequest({ ...e1Form(), priceCurrency: 'GBP' });
    expect(built.ok && built.request.advertised_price).toEqual({
      amount: '15.00',
      currency: 'GBP',
    });
  });

  it('reports empty required fields with the contract code and pointers, without a request', () => {
    const form: FormState = {
      ...createInitialFormState(reference),
      priceCurrency: 'EUR',
      expenses: [
        { id: 'a', kind: 'toll', amount: '3' },
        { id: 'b', kind: 'parking', amount: ' ' },
      ],
    };
    expect(buildRequest(form)).toEqual({
      ok: false,
      errors: [
        { pointer: '/trip/distance/value', code: 'required' },
        { pointer: '/vehicle/consumption/value', code: 'required' },
        { pointer: '/vehicle/consumption_basis', code: 'required' },
        { pointer: '/energy_price/amount', code: 'required' },
        { pointer: '/additional_expenses/1/amount', code: 'required' },
        { pointer: '/occupancy/occupant_count', code: 'required' },
      ],
    });
  });
});
