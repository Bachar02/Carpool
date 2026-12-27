import { describe, expect, it } from 'vitest';
import type { EvaluationResult } from '../../../api/types';
import { resultOf, successFixtureIds } from '../../../test/fixtures';
import { comparisonPresentation } from './comparison';

describe('comparisonPresentation (presentation rule, not a calculation)', () => {
  it.each([
    ['E1', 'within_range'],
    ['E9', 'below_range'],
    ['E2', 'above_range'],
  ] as const)('%s: shows the backend position %s against the presented range', (id, position) => {
    const result = resultOf(id);
    const context = comparisonPresentation(result);
    expect(context.presentation).toEqual({
      kind: 'positioned',
      position,
      advertised: result.comparison.advertised_price,
      range: result.estimate.suggested_contribution,
    });
    expect(context.showExclusionsAndConfidence).toBe(position === 'above_range');
  });

  it('E24: withholds the label for an official rating below the typical range (PO, Q-80)', () => {
    const result = resultOf('E24');
    expect(result.comparison.position).toBe('above_range');
    const context = comparisonPresentation(result);
    expect(context.presentation).toEqual({
      kind: 'label_withheld',
      reason: 'official_rating_below_typical_range',
      advertised: { amount: '2.00', currency: 'EUR' },
      range: result.estimate.suggested_contribution,
      warning: {
        code: 'official_rating_below_typical_range',
        params: { typical_min: '2.00', typical_max: '25.00', unit: 'l_per_100km' },
      },
    });
    expect(context.presentation).not.toHaveProperty('position');
    expect(context.ratingNote?.code).toBe('official_rating_may_understate');
    expect(context.showExclusionsAndConfidence).toBe(true);
  });

  it.each(['within_range', 'below_range', 'above_range'] as const)(
    'withholds the label whatever the position (%s)',
    (position) => {
      const base = resultOf('E24');
      const result: EvaluationResult = {
        ...base,
        comparison: { ...base.comparison, status: 'compared', position },
      };
      expect(comparisonPresentation(result).presentation.kind).toBe('label_withheld');
    },
  );

  it('E5: currency mismatch is not comparable, with both currencies', () => {
    expect(comparisonPresentation(resultOf('E5')).presentation).toEqual({
      kind: 'not_comparable',
      advertised: { amount: '15.00', currency: 'USD' },
      estimateCurrency: 'EUR',
    });
  });

  it('E7: no advertised price', () => {
    const context = comparisonPresentation(resultOf('E7'));
    expect(context.presentation).toEqual({ kind: 'not_requested' });
    expect(context.showExclusionsAndConfidence).toBe(false);
  });

  it('E14: flags the zero energy price from the warning code', () => {
    const context = comparisonPresentation(resultOf('E14'));
    expect(context.showZeroEnergyPriceNote).toBe(true);
    expect(comparisonPresentation(resultOf('E1')).showZeroEnergyPriceNote).toBe(false);
  });

  it('says how the rating was treated exactly when the basis is official_rating', () => {
    for (const id of successFixtureIds()) {
      const result = resultOf(id);
      expect(comparisonPresentation(result).ratingNote !== undefined, id).toBe(
        result.inputs_used.consumption_basis === 'official_rating',
      );
    }
    expect(comparisonPresentation(resultOf('E32')).ratingNote).toEqual({
      code: 'real_world_gap_applied',
      params: { gap_percent: '20.4' },
    });
  });

  it('never shows a position label when the safeguard warning is present (all fixtures)', () => {
    for (const id of successFixtureIds()) {
      const result = resultOf(id);
      const safeguard = result.warnings.some(
        (note) => note.code === 'official_rating_below_typical_range',
      );
      const { presentation } = comparisonPresentation(result);
      if (safeguard) expect(presentation.kind, id).not.toBe('positioned');
    }
  });

  it('withholds the label if a compared result lacks a position', () => {
    const base = resultOf('E1');
    const comparison = { ...base.comparison };
    delete comparison.position;
    const context = comparisonPresentation({ ...base, comparison });
    expect(context.presentation).toMatchObject({
      kind: 'label_withheld',
      reason: 'position_missing',
    });
  });
});
