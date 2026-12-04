import { describe, expect, it } from 'vitest';
import {
  barSegments,
  formatApproxKm,
  formatApproxMetres,
  formatApproxPercent,
  formatDuration,
} from './approx';

describe('presentation-only route formatters', () => {
  it.each([
    [0, '0 min'],
    [89, '1 min'],
    [90, '2 min'],
    [3600, '1 hr'],
    [3599, '1 hr'],
    [12_300, '3 hr 25 min'],
  ])('formats %i seconds as %s', (seconds, text) => {
    expect(formatDuration(seconds, 'en')).toBe(text);
  });

  it('rounds distances for reading only', () => {
    expect(formatApproxKm('270.512', 'en')).toBe('271 km');
    expect(formatApproxKm('4.25', 'en')).toBe('4.3 km');
    expect(formatApproxKm('1234.4', 'de')).toBe('1.234 km');
    expect(formatApproxKm('n/a', 'en')).toBe('n/a');
  });

  it('formats elevation and shares', () => {
    expect(formatApproxMetres('812.6', 'en')).toBe('813 m');
    expect(formatApproxPercent('61.4', 'en')).toBe('61%');
  });

  it('lays shares out on a 0-100 axis', () => {
    expect(barSegments(['60', '30', 'x'])).toEqual([
      { x: '0', width: '60' },
      { x: '60', width: '30' },
      { x: '90', width: '0' },
    ]);
  });
});
