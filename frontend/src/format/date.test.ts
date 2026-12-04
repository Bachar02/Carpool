import { describe, expect, it } from 'vitest';
import { formatDateOnly, formatUtcTimestamp } from './date';
import { createCurrencyNamer } from './names';

describe('formatDateOnly', () => {
  it('formats a contract date in UTC (no local-time shift)', () => {
    expect(formatDateOnly('2026-11-01', 'en')).toBe('November 1, 2026');
    expect(formatDateOnly('2026-12-31', 'en')).toBe('December 31, 2026');
  });

  it('returns anything that is not a valid contract date unchanged', () => {
    expect(formatDateOnly('2026-02-30', 'en')).toBe('2026-02-30');
    expect(formatDateOnly('01/11/2026', 'en')).toBe('01/11/2026');
    expect(formatDateOnly('', 'en')).toBe('');
  });
});

describe('formatUtcTimestamp', () => {
  it('formats evaluated_at in UTC with a zone label', () => {
    expect(formatUtcTimestamp('2026-12-03T12:00:00Z', 'en')).toMatch(
      /^December 3, 2026(,| at) 12:00\s?PM UTC$/,
    );
  });

  it('returns non-contract timestamps unchanged', () => {
    expect(formatUtcTimestamp('2026-12-03T12:00:00+00:00', 'en')).toBe('2026-12-03T12:00:00+00:00');
    expect(formatUtcTimestamp('2026-12-03T25:00:00Z', 'en')).toBe('2026-12-03T25:00:00Z');
  });
});

describe('createCurrencyNamer', () => {
  it('names known currencies and returns undefined otherwise', () => {
    const name = createCurrencyNamer('en');
    expect(name('EUR')).toBe('Euro');
    expect(name('QQQ')).toBeUndefined();
  });
});
