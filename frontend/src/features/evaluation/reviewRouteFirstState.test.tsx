// Agent 5 independent review (R1-01), with regression tests for R1-02 and R1-10.
import { describe, expect, it } from 'vitest';
import type { PriceReference } from '../../api/lookups';
import type { ReferenceData } from '../../api/types';
import {
  applyPriceReference,
  clearReferencePrice,
  editPrice,
  withEnergyType,
  type FormState,
} from './form/formState';

const REFERENCE: PriceReference = {
  amount: '3.505',
  currency: 'USD',
  per_unit: 'gal_us',
  observed_on: '2026-11-30',
  kind: 'national_average',
  source_name: 'MOCK',
  source_url: 'https://example.org',
  provider_id: 'mock',
  retrieved_at: '2026-12-04T00:00:00Z',
};

const BASE = {
  priceAmount: '',
  priceCurrency: '',
  pricePerUnit: 'l',
  observedOn: '',
  priceReference: undefined,
  advertisedAmount: '',
  advertisedCurrency: null,
  expenses: [],
} as unknown as FormState;

describe('reference price state', () => {
  it('editing an applied price drops the provider provenance and its date', () => {
    const edited = editPrice(applyPriceReference(BASE, REFERENCE), { priceAmount: '4' });
    expect(edited.priceReference).toBeUndefined();
    expect(edited.observedOn).toBe('');
  });

  it('R1: clearing a reference also restores the unit and currency it had set', () => {
    const cleared = clearReferencePrice(applyPriceReference(BASE, REFERENCE));
    expect([cleared.priceCurrency, cleared.pricePerUnit]).toEqual(['', 'l']);
  });

  it('restores the choice made before the first of several applied references', () => {
    const typed = { ...BASE, priceCurrency: 'TND' };
    const twice = applyPriceReference(applyPriceReference(typed, REFERENCE), {
      ...REFERENCE,
      currency: 'EUR',
    });
    expect(clearReferencePrice(twice).priceCurrency).toBe('TND');
  });

  it('R2: removes typed expense amounts instead of relabelling them, both ways', () => {
    const toll = { id: 'a', kind: 'toll' as const, amount: '10' };
    const applied = applyPriceReference(
      { ...BASE, priceCurrency: 'TND', expenses: [toll] },
      REFERENCE,
    );
    expect(applied.expenses).toEqual([{ ...toll, amount: '' }]);
    expect(applied.expensesCleared).toBe(true);

    // Typed in the reference's currency, then the reference no longer applies.
    const cleared = clearReferencePrice({
      ...applyPriceReference(BASE, REFERENCE),
      expenses: [toll],
      advertisedAmount: '15',
    });
    expect(cleared.expenses[0]?.amount).toBe('');
    expect(cleared.expensesCleared).toBe(true);
    expect(cleared.advertisedCurrency).toBe('USD');
  });

  it('R2: keeps expense amounts when the currency does not change', () => {
    const expenses = [{ id: 'a', kind: 'toll' as const, amount: '10' }];
    const applied = applyPriceReference({ ...BASE, priceCurrency: 'USD', expenses }, REFERENCE);
    expect(applied.expenses).toEqual(expenses);
    expect(clearReferencePrice(applied).expenses).toEqual(expenses);
  });

  it('R10: never rereads a typed price in another unit', () => {
    const reference = {
      energy_types: [
        { energy_type: 'diesel', consumption_units: [], price_units: ['l', 'gal_us'] },
        { energy_type: 'electricity', consumption_units: [], price_units: ['kwh'] },
      ],
    } as unknown as ReferenceData;
    const typed: FormState = {
      ...BASE,
      energyType: 'gasoline',
      priceAmount: '3',
      pricePerUnit: 'gal_us',
    };
    const compatible = withEnergyType(typed, reference, 'diesel');
    expect([compatible.priceAmount, compatible.pricePerUnit]).toEqual(['3', 'gal_us']);
    const other = withEnergyType(typed, reference, 'electricity');
    expect([other.priceAmount, other.pricePerUnit, other.priceCleared]).toEqual(['', 'kwh', true]);
  });
});
