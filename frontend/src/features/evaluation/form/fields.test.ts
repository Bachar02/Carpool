import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import en from '../../../i18n/messages/en.json';
import { fieldDomId, fieldErrorDomId, fieldForPointer, mapFieldErrors } from './fields';

describe('fieldForPointer', () => {
  it.each([
    ['/trip/distance/value', 'distanceValue'],
    ['/trip/distance/unit', 'distanceUnit'],
    ['/trip/distance/source/provider_id', 'distanceValue'],
    ['/trip', 'distanceValue'],
    ['/vehicle/energy_type', 'energyType'],
    ['/vehicle/consumption/value', 'consumptionValue'],
    ['/vehicle/consumption/unit', 'consumptionUnit'],
    ['/vehicle/consumption_basis', 'consumptionBasis'],
    ['/energy_price/amount', 'priceAmount'],
    ['/energy_price/currency', 'priceCurrency'],
    ['/energy_price/per_unit', 'pricePerUnit'],
    ['/energy_price/observed_on', 'observedOn'],
    ['/additional_expenses', 'expenses'],
    ['/additional_expenses/0/amount', 'expense.0.amount'],
    ['/additional_expenses/0/currency', 'expense.0.amount'],
    ['/additional_expenses/12/kind', 'expense.12.kind'],
    ['/additional_expenses/2/source/kind', 'expense.2.amount'],
    ['/occupancy/occupant_count', 'occupantCount'],
    ['/occupancy/cost_sharing_method', 'costSharingMethod'],
    ['/advertised_price', 'advertisedAmount'],
    ['/advertised_price/amount', 'advertisedAmount'],
    ['/advertised_price/currency', 'advertisedCurrency'],
  ])('maps %s to %s', (pointer, key) => {
    expect(fieldForPointer(pointer)).toBe(key);
  });

  it.each([[''], ['/'], ['/notes'], ['/tripx'], ['/vehicles']])('leaves %j unmapped', (pointer) => {
    expect(fieldForPointer(pointer)).toBeUndefined();
  });

  it('shows a non-canonical array index on the expenses group, not on a row', () => {
    expect(fieldForPointer('/additional_expenses/01/amount')).toBe('expenses');
  });

  it('maps every pointer used by the 422 contract fixtures, except unknown fields', () => {
    const dir = resolve(process.cwd(), '../contracts/fixtures/evaluations');
    const pointers = readdirSync(dir)
      .map(
        (name) => JSON.parse(readFileSync(resolve(dir, name), 'utf8')) as Record<string, unknown>,
      )
      .filter((file) => file['expected_status'] === 422)
      .flatMap(
        (file) => (file['expected'] as { errors: { pointer: string; code: string }[] }).errors,
      );
    expect(pointers.length).toBeGreaterThan(20);
    for (const { pointer, code } of pointers) {
      if (pointer === '/notes') {
        expect(fieldForPointer(pointer), pointer).toBeUndefined();
      } else {
        expect(fieldForPointer(pointer), `${pointer} (${code})`).toBeDefined();
      }
    }
  });

  it('has a summary label for every non-row field', () => {
    const catalogue: Record<string, string> = en;
    const keys = [
      'distanceValue',
      'distanceUnit',
      'energyType',
      'consumptionValue',
      'consumptionUnit',
      'consumptionBasis',
      'priceAmount',
      'priceCurrency',
      'pricePerUnit',
      'observedOn',
      'expenses',
      'occupantCount',
      'costSharingMethod',
      'advertisedAmount',
      'advertisedCurrency',
    ];
    for (const key of keys) expect(catalogue[`field.${key}`], key).toBeTypeOf('string');
  });
});

describe('mapFieldErrors', () => {
  it('keeps the first error per field, lists unmapped ones and preserves order', () => {
    const mapped = mapFieldErrors([
      { pointer: '/trip/distance/value', code: 'invalid_decimal' },
      { pointer: '/notes', code: 'unknown_field' },
      { pointer: '/trip/distance/source/kind', code: 'unrecognized', received_code: 'x' },
    ]);
    expect(mapped.byField).toEqual({
      distanceValue: { pointer: '/trip/distance/value', code: 'invalid_decimal' },
    });
    expect(mapped.unmapped).toEqual([{ pointer: '/notes', code: 'unknown_field' }]);
    expect(mapped.ordered.map((entry) => entry.key)).toEqual([
      'distanceValue',
      undefined,
      'distanceValue',
    ]);
  });

  it('builds DOM ids without dots', () => {
    expect(fieldDomId('expense.3.amount')).toBe('field-expense-3-amount');
    expect(fieldErrorDomId('distanceValue')).toBe('field-distanceValue-error');
  });
});
