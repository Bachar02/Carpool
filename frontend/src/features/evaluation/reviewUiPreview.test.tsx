// Agent 5 review tests for the UI preview (docs/reviews/UI-preview-review.md).
// They target gaps in the existing suite: client recomputation canaries, the plug-in hybrid
// safeguard rendered for every position, pointer coverage for every contract X-fixture, the
// required pre-check and exact request shape, and the copy terminology finding U-01.
import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { EvaluationResult } from '../../api/types';
import en from '../../i18n/messages/en.json';
import { referenceData, resultOf } from '../../test/fixtures';
import { renderWithIntl } from '../../test/render';
import { buildRequest } from './form/buildRequest';
import { fieldForPointer } from './form/fields';
import { createInitialFormState, type FormState } from './form/formState';
import { ResultsView } from './results/ResultsPanel';

const catalogue: Record<string, string> = en;
const reference = referenceData();
const POSITION_TEXT = /This offer is (above|below|within) the estimated/;

function renderResult(result: EvaluationResult) {
  return renderWithIntl(
    <ResultsView result={result} origin="http" outdated={false} headingRef={{ current: null }} />,
  );
}

/** The disclosure "How this was calculated". */
function breakdown(container: HTMLElement) {
  return container.querySelector('.steps')?.closest('details');
}

function comparisonCard() {
  return screen.getByRole('region', { name: 'The price you were quoted' });
}

function completeForm(): FormState {
  return {
    ...createInitialFormState(reference),
    distanceValue: '350',
    consumptionValue: '6.5',
    consumptionBasis: 'measured',
    priceAmount: '1.85',
    priceCurrency: 'EUR',
    occupantCount: 4,
  };
}

describe('review: the UI shows backend values verbatim and never recomputes them', () => {
  /**
   * Canary: a response whose numbers are deliberately inconsistent with each other. A client that
   * recomputed a range, a contribution, a total or the position would show different values.
   */
  function inconsistentE1(): EvaluationResult {
    const base = resultOf('E1');
    return {
      ...base,
      estimate: {
        ...base.estimate,
        suggested_contribution: {
          low: '111.11',
          point: '222.22',
          high: '333.33',
          step: '0.01',
          currency: 'EUR',
        },
      },
      calculation: {
        ...base.calculation,
        trip_expenses: { amount: '7.77', currency: 'EUR' },
        suggested_contribution_per_passenger: { amount: '1.01', currency: 'EUR' },
      },
      comparison: {
        status: 'compared',
        // 999.00 is numerically far above 333.33, yet the backend says below_range.
        advertised_price: { amount: '999.00', currency: 'EUR' },
        position: 'below_range',
        difference_from_point: { amount: '-0.42', currency: 'EUR' },
      },
    };
  }

  it('headline, comparison and breakdown show the response strings, not derived values', () => {
    const { container } = renderResult(inconsistentE1());
    const headline = container.querySelector('.headline');
    expect(headline?.textContent).toContain('€111.11 – €333.33');
    expect(headline?.textContent).toContain('about €222.22');
    // The backend position is shown, even though the numbers would suggest "above".
    expect(within(comparisonCard()).getByText(/This offer is below the estimated/)).toBeVisible();
    expect(comparisonCard().textContent).toContain('€999.00');
    const details = breakdown(container);
    expect(details?.textContent).toContain('€7.77');
    expect(details?.textContent).toContain('€1.01');
  });

  it('difference_from_point appears only inside the breakdown (spec §10.2 D4)', () => {
    const { container } = renderResult(inconsistentE1());
    const all = container.textContent;
    const details = breakdown(container)?.textContent ?? '';
    expect(details).toMatch(/-€0\.42|−€0\.42/);
    const outside = all.replace(details, '');
    expect(outside).not.toMatch(/0\.42/);
  });
});

describe('review: plug-in hybrid safeguard (PO Q-80) in the rendered DOM, every position', () => {
  it.each(['below_range', 'within_range', 'above_range'] as const)(
    'E24 with position %s: no label, no price scale, no aria-current in the comparison card',
    (position) => {
      const base = resultOf('E24');
      const result: EvaluationResult = {
        ...base,
        comparison: { ...base.comparison, status: 'compared', position },
      };
      const { container } = renderResult(result);
      expect(container.textContent).not.toMatch(POSITION_TEXT);
      expect(container.textContent).not.toMatch(/Below the range|Above the range/);
      const card = comparisonCard();
      expect(card.querySelector('.price-scale, [aria-current]')).toBeNull();
      expect(within(card).getByText('No comparison label for this offer')).toBeVisible();
      // Exclusions and confidence sit next to the withheld comparison.
      expect(within(card).getByText('Not included in the estimate')).toBeVisible();
      expect(within(card).getByText(/confidence/i, { selector: '.confidence' })).toBeVisible();
      // No accessible name anywhere carries the position.
      for (const element of container.querySelectorAll('[aria-label],[title]')) {
        expect(element.getAttribute('aria-label') ?? '').not.toMatch(/below|within|above/i);
        expect(element.getAttribute('title') ?? '').not.toMatch(/below|within|above/i);
      }
    },
  );

  it('the safeguard also applies when the warning is not the first warning', () => {
    const base = resultOf('E24');
    const result: EvaluationResult = {
      ...base,
      comparison: { ...base.comparison, status: 'compared', position: 'below_range' },
      warnings: [{ code: 'energy_price_zero' }, ...base.warnings],
    };
    const { container } = renderResult(result);
    expect(container.textContent).not.toMatch(POSITION_TEXT);
  });
});

describe('review: every pointer the contract fixtures emit maps to a visible form field', () => {
  const dir = resolve(process.cwd(), '../contracts/fixtures/evaluations');
  const pointers = readdirSync(dir)
    .filter((name) => name.endsWith('.json'))
    .flatMap((name) => {
      const data = JSON.parse(readFileSync(resolve(dir, name), 'utf8')) as {
        expected?: { errors?: { pointer: string }[] };
      };
      return (data.expected?.errors ?? []).map((error) => [name, error.pointer] as const);
    });

  it('has error fixtures to check', () => {
    expect(pointers.length).toBeGreaterThan(20);
  });

  it.each(pointers)('%s: %s', (_name, pointer) => {
    const key = fieldForPointer(pointer);
    if (pointer === '/notes') {
      // An unknown top-level member has no field; it is listed in the summary as "Other".
      expect(key).toBeUndefined();
    } else {
      expect(key).toBeDefined();
    }
  });

  it('maps the remaining server-reachable pointers (sources, root, expense subfields)', () => {
    expect(fieldForPointer('/trip/distance/source/kind')).toBe('distanceValue');
    expect(fieldForPointer('/vehicle/consumption/source/retrieved_at')).toBe('consumptionValue');
    expect(fieldForPointer('/energy_price/source/provider_id')).toBe('priceAmount');
    expect(fieldForPointer('/additional_expenses/3/source/kind')).toBe('expense.3.amount');
    expect(fieldForPointer('/additional_expenses/3/kind')).toBe('expense.3.kind');
    expect(fieldForPointer('/additional_expenses/03/amount')).toBe('expenses');
    expect(fieldForPointer('')).toBeUndefined();
    expect(fieldForPointer('/trips')).toBeUndefined();
  });
});

describe('review: request builder versus the server', () => {
  it('sends exactly the contract members, integer occupant_count, user_entered sources', () => {
    const built = buildRequest(completeForm());
    expect(built.ok).toBe(true);
    if (!built.ok) return;
    const { request } = built;
    expect(Object.keys(request).sort()).toEqual(['energy_price', 'occupancy', 'trip', 'vehicle']);
    expect(Object.keys(request.energy_price).sort()).toEqual([
      'amount',
      'currency',
      'per_unit',
      'source',
    ]);
    expect(JSON.stringify(request.occupancy)).toContain('"occupant_count":4,');
    expect(JSON.stringify(request)).not.toMatch(/null|""/);
    expect(request.trip.distance.source).toEqual({ kind: 'user_entered' });
    expect(request.vehicle.consumption.source).toEqual({ kind: 'user_entered' });
    expect(request.energy_price.source).toEqual({ kind: 'user_entered' });
  });

  it('keeps inner text as typed and leaves "0" and "6,5" to the server', () => {
    const built = buildRequest({
      ...completeForm(),
      distanceValue: '  0 ',
      consumptionValue: '6,5',
      priceAmount: '1 85',
    });
    expect(built.ok).toBe(true);
    if (!built.ok) return;
    expect(built.request.trip.distance.value).toBe('0');
    expect(built.request.vehicle.consumption.value).toBe('6,5');
    expect(built.request.energy_price.amount).toBe('1 85');
  });

  it('reports whitespace-only required text as required (server would say invalid_decimal)', () => {
    const built = buildRequest({ ...completeForm(), distanceValue: ' \t ' });
    expect(built).toEqual({
      ok: false,
      errors: [{ pointer: '/trip/distance/value', code: 'required' }],
    });
  });

  it('does not pre-check optional members: whitespace-only observed_on and advertised are omitted', () => {
    const built = buildRequest({ ...completeForm(), observedOn: '  ', advertisedAmount: ' ' });
    expect(built.ok).toBe(true);
    if (!built.ok) return;
    expect(built.request.energy_price).not.toHaveProperty('observed_on');
    expect(built.request).not.toHaveProperty('advertised_price');
  });

  it('expenses always carry the energy-price currency, also after the currency changes', () => {
    const built = buildRequest({
      ...completeForm(),
      priceCurrency: 'JPY',
      expenses: [{ id: 'a', kind: 'toll', amount: '1200' }],
      advertisedAmount: '900',
    });
    expect(built.ok).toBe(true);
    if (!built.ok) return;
    expect(built.request.additional_expenses).toEqual([
      { kind: 'toll', amount: '1200', currency: 'JPY', source: { kind: 'user_entered' } },
    ]);
    expect(built.request.advertised_price).toEqual({ amount: '900', currency: 'JPY' });
  });
});

describe('review: copy (spec §10.3, CLAUDE.md §5 terminology)', () => {
  const BANNED =
    /unfair|overcharg|over-charg|rip.?off|scam|dishonest|too expensive|greedy|fair price|profit/i;

  it('no message uses judgemental or "profit" wording', () => {
    for (const [id, text] of Object.entries(catalogue)) {
      expect(text, id).not.toMatch(BANNED);
    }
  });

  // Regression for U-01: the hero copy once called the estimate the ride's "running cost" and what
  // it "really costs to run", although it excludes vehicle operating costs and is not exact.
  it('U-01: hero copy does not present trip expenses as running/operating cost', () => {
    const hero = `${catalogue['app.tagline'] ?? ''} ${catalogue['app.description'] ?? ''}`;
    expect(hero).not.toMatch(/running cost|costs to run|really costs/i);
  });
});
