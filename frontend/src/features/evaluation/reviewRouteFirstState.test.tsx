// Agent 5 independent review. `it.fails` marks an open finding: remove the marker once fixed.
import { describe, expect, it } from 'vitest';
import type { PriceReference } from '../../api/lookups';
import {
  applyPriceReference,
  clearReferencePrice,
  editPrice,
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
} as unknown as FormState;

describe('reference price state', () => {
  it('editing an applied price drops the provider provenance and its date', () => {
    const edited = editPrice(applyPriceReference(BASE, REFERENCE), { priceAmount: '4' });
    expect(edited.priceReference).toBeUndefined();
    expect(edited.observedOn).toBe('');
  });

  it.fails('R1: clearing a reference also restores the unit and currency it had set', () => {
    const cleared = clearReferencePrice(applyPriceReference(BASE, REFERENCE));
    expect([cleared.priceCurrency, cleared.pricePerUnit]).toEqual(['', 'l']);
  });
});
