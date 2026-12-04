import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { formatDecimal, formatMoney, type NumberFormatterFactory } from './decimal';

/** Simulates an engine without Intl.NumberFormat v3: decimal strings are converted to floats. */
const legacyFloatEngine: NumberFormatterFactory = (locale, options) => {
  const formatter = new Intl.NumberFormat(locale, options);
  return { formatToParts: (value) => formatter.formatToParts(Number(value)) };
};

/** All money values and presented-range values in fixture E20 (maximum valid inputs). */
function e20MoneyValues(): { amount: string; currency: string }[] {
  const path = resolve(
    process.cwd(),
    '../contracts/fixtures/evaluations/e20-maximum-valid-inputs.json',
  );
  const found: { amount: string; currency: string }[] = [];
  const visit = (node: unknown): void => {
    if (Array.isArray(node)) {
      node.forEach(visit);
    } else if (typeof node === 'object' && node !== null) {
      const record = node as Record<string, unknown>;
      if (typeof record['amount'] === 'string' && typeof record['currency'] === 'string') {
        found.push({ amount: record['amount'], currency: record['currency'] });
      }
      const currency = record['currency'];
      for (const key of ['low', 'point', 'high', 'step']) {
        const value = record[key];
        if (typeof value === 'string' && typeof currency === 'string') {
          found.push({ amount: value, currency });
        }
      }
      Object.values(record).forEach(visit);
    }
  };
  visit((JSON.parse(readFileSync(path, 'utf8')) as { expected: unknown }).expected);
  return found;
}

/** Strips everything except ASCII digits, '.' and '-' (en locale output). */
const digitsOf = (text: string) => text.replace(/[^0-9.-]/g, '');

describe('formatDecimal', () => {
  it.each([
    ['350', '350'],
    ['350.00', '350.00'],
    ['6.5', '6.5'],
    ['0.951030', '0.951030'],
    ['1234567.125', '1,234,567.125'],
    ['0', '0'],
    ['0.00', '0.00'],
  ])('keeps the exact digits of %s in en', (value, expected) => {
    expect(formatDecimal(value, 'en')).toBe(expected);
  });

  it('keeps 0, 2 and 3 decimals exactly as sent (no rounding, trailing zeros kept)', () => {
    expect(formatDecimal('630', 'en')).toBe('630');
    expect(formatDecimal('40.95', 'en')).toBe('40.95');
    expect(formatDecimal('40.10', 'en')).toBe('40.10');
    expect(formatDecimal('1.781', 'en')).toBe('1.781');
    expect(formatDecimal('2.005', 'en')).toBe('2.005');
  });

  it.each(['-0', '-0.0', '-0.00', '-0.000'])('never outputs negative zero for %s', (value) => {
    const formatted = formatDecimal(value, 'en');
    expect(formatted).toBe(value.slice(1));
    expect(formatted).not.toMatch(/[-−]/);
  });

  it('formats negative values with the locale minus sign', () => {
    expect(formatDecimal('-5.20', 'en')).toBe('-5.20');
  });

  it('localizes separators and digits while preserving every digit', () => {
    expect(formatDecimal('1234.50', 'de-DE')).toBe('1.234,50');
    expect(formatDecimal('1234.50', 'fr-FR')).toBe('1 234,50');
    expect(formatDecimal('1234.50', 'ar-EG')).toBe('١٬٢٣٤٫٥٠');
  });

  it('formats 18 significant digits exactly on an Intl.NumberFormat v3 engine', () => {
    expect(formatDecimal('123456789012.345678', 'en')).toBe('123,456,789,012.345678');
  });

  it('falls back to the backend string when an engine would lose precision', () => {
    expect(formatDecimal('123456789012.345678', 'en', legacyFloatEngine)).toBe(
      '123456789012.345678',
    );
    // Values a float represents exactly are still localized on such engines.
    expect(formatDecimal('40.95', 'en', legacyFloatEngine)).toBe('40.95');
  });

  it('returns non-contract strings unchanged instead of parsing them', () => {
    for (const value of ['1e3', ' 350', '350\n', 'abc', '', '01', '1.1234567']) {
      expect(formatDecimal(value, 'en')).toBe(value);
    }
  });
});

describe('formatMoney', () => {
  it('formats with the value currency and its exact decimals', () => {
    expect(formatMoney({ amount: '40.95', currency: 'EUR' }, 'en')).toBe('€40.95');
    expect(formatMoney({ amount: '630', currency: 'JPY' }, 'en')).toBe('¥630');
    expect(formatMoney({ amount: '1.781', currency: 'KWD' }, 'en')).toBe('KWD 1.781');
    expect(formatMoney({ amount: '13.65', currency: 'EUR' }, 'de-DE')).toBe('13,65 €');
  });

  it('keeps decimals beyond the currency minor units (canonical unit prices)', () => {
    expect(formatMoney({ amount: '1.800000', currency: 'EUR' }, 'en')).toBe('€1.800000');
    expect(formatMoney({ amount: '5', currency: 'EUR' }, 'en')).toBe('€5');
  });

  it('never outputs negative zero', () => {
    const formatted = formatMoney({ amount: '-0.00', currency: 'EUR' }, 'en');
    expect(formatted).toBe('€0.00');
  });

  it('keeps every digit of the E20 maximum values', () => {
    const values = e20MoneyValues();
    expect(values.map((value) => value.amount)).toEqual(
      expect.arrayContaining(['490000000000', '410000000000.00', '-57571428571.43']) as unknown,
    );
    for (const money of values) {
      const formatted = formatMoney(money, 'en');
      expect(digitsOf(formatted), money.amount).toBe(money.amount);
      expect(formatMoney(money, 'en', legacyFloatEngine)).toMatch(/[0-9]/);
    }
    expect(formatMoney({ amount: '490000000000', currency: 'EUR' }, 'en')).toBe('€490,000,000,000');
    expect(formatMoney({ amount: '490000000000.00', currency: 'EUR' }, 'en')).toBe(
      '€490,000,000,000.00',
    );
    expect(formatMoney({ amount: '-57571428571.43', currency: 'EUR' }, 'en')).toBe(
      '-€57,571,428,571.43',
    );
  });

  it('falls back to "<amount> <currency>" when precision cannot be guaranteed', () => {
    expect(
      formatMoney({ amount: '999999999999.999999', currency: 'EUR' }, 'en', legacyFloatEngine),
    ).toBe('999999999999.999999 EUR');
  });

  it('falls back for currency codes the engine rejects', () => {
    expect(formatMoney({ amount: '1.00', currency: 'E1R' }, 'en')).toBe('1.00 E1R');
  });
});
