import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { EvaluationResult } from '../../../api/types';
import { resultOf, successFixtureIds } from '../../../test/fixtures';
import { renderWithIntl } from '../../../test/render';
import { ResultsView } from './ResultsPanel';

function renderResult(
  result: EvaluationResult,
  options: { outdated?: boolean; origin?: 'http' | 'mock' } = {},
) {
  const view = renderWithIntl(
    <ResultsView
      result={result}
      origin={options.origin ?? 'http'}
      outdated={options.outdated ?? false}
      headingRef={{ current: null }}
    />,
  );
  return view;
}

function comparisonCard() {
  return screen.getByRole('region', { name: 'Comparison with the advertised price' });
}

const POSITION_TEXT = /This offer is (above|below|within) the estimated/;

describe('ResultsView', () => {
  it.each(successFixtureIds())('renders %s without message errors or raw codes', (id) => {
    const { consoleError, container } = renderResult(resultOf(id));
    expect(consoleError).not.toHaveBeenCalled();
    expect(screen.getByRole('heading', { level: 2, name: 'Your estimate' })).toBeInTheDocument();
    // Provider identifiers are provenance and are shown as the backend sends them.
    const text = container.textContent.replaceAll('mock_router', '');
    expect(text).not.toMatch(/\b[a-z]+_[a-z_]+\b/);
    expect(container.textContent).not.toMatch(/NaN|undefined|null/);
  });

  it('E1: headline range, point, key figures and the within label', () => {
    const { container } = renderResult(resultOf('E1'));
    const headline = container.querySelector('.headline');
    expect(headline).toHaveTextContent('Suggested contribution per passenger');
    expect(headline).toHaveTextContent('€12 – €17');
    expect(headline).toHaveTextContent('about €14');
    expect(headline).toHaveTextContent('3 people in the car, including the driver');
    expect(within(comparisonCard()).getByText(POSITION_TEXT)).toHaveTextContent(
      'This offer is within the estimated cost-sharing contribution range.',
    );
    const active = comparisonCard().querySelector('[aria-current="true"]');
    expect(active).toHaveTextContent('Advertised €15.00');
    expect(active).toHaveTextContent('Estimated range');
    // official rating: the may-understate assumption sits next to the comparison
    expect(comparisonCard()).toHaveTextContent('Official ratings often understate');
    // not above: no exclusions block in the card
    expect(comparisonCard()).not.toHaveTextContent('Not included in the estimate');

    const figures = screen.getByRole('region', { name: 'Key figures' });
    expect(figures).toHaveTextContent('22.75 L');
    expect(figures).toHaveTextContent('€36 – €50');
    expect(figures).toHaveTextContent('350.00 km');
    // values are bidi-isolated
    expect(container.querySelectorAll('bdi.value').length).toBeGreaterThan(20);
  });

  it('E2: above_range shows the exclusions and the confidence level next to it', () => {
    renderResult(resultOf('E2'));
    const card = comparisonCard();
    expect(card).toHaveTextContent(
      'This offer is above the estimated cost-sharing contribution range.',
    );
    expect(card).toHaveTextContent('Not included in the estimate');
    expect(card).toHaveTextContent(
      'Vehicle wear, maintenance, insurance and depreciation are not included.',
    );
    expect(card).toHaveTextContent('Confidence in this estimate');
    expect(card).toHaveTextContent('High confidence');
    expect(card.querySelector('[aria-current="true"]')).toHaveTextContent('Above the range');
    // energy in the price unit as well
    expect(screen.getByRole('region', { name: 'Key figures' })).toHaveTextContent(
      '27.76 L (7.33 US gal)',
    );
  });

  it('E9: below_range label in the below zone', () => {
    renderResult(resultOf('E9'));
    const card = comparisonCard();
    expect(card).toHaveTextContent('This offer is below the estimated');
    expect(card.querySelector('[aria-current="true"]')).toHaveTextContent('Below the range');
  });

  it('E24: plug-in hybrid safeguard withholds every position label and zone marker', () => {
    renderResult(resultOf('E24'));
    const card = comparisonCard();
    expect(card).not.toHaveTextContent(POSITION_TEXT);
    expect(card.querySelector('.zone-scale')).toBeNull();
    expect(card.querySelector('[aria-current]')).toBeNull();
    expect(card).toHaveTextContent('No comparison label for this offer');
    expect(card).toHaveTextContent('common for plug-in hybrids');
    expect(card).toHaveTextContent('2.00–25.00 L/100 km');
    expect(card).toHaveTextContent('Advertised per passenger€2.00');
    expect(card).toHaveTextContent('Estimated range€1.2 – €1.7');
    expect(card).toHaveTextContent('Official ratings often understate');
    // the warning itself is listed prominently too
    expect(screen.getByRole('region', { name: 'Check these points' })).toHaveTextContent(
      'below the typical range for fuel vehicles',
    );
  });

  it('E5: not comparable, both currencies, no label, no conversion', () => {
    renderResult(resultOf('E5'));
    const card = comparisonCard();
    expect(card).toHaveTextContent('Different currencies');
    expect(card).toHaveTextContent('The advertised price is in USD and the estimate is in EUR.');
    expect(card).toHaveTextContent('$15.00');
    expect(card).not.toHaveTextContent(POSITION_TEXT);
    expect(screen.getByRole('region', { name: 'Limitations' })).toHaveTextContent(
      'The advertised price (USD) and the estimate (EUR) are in different currencies.',
    );
  });

  it('E7: not requested invites the user to add an advertised price', () => {
    renderResult(resultOf('E7'));
    expect(comparisonCard()).toHaveTextContent('Add the advertised price per passenger');
  });

  it('E10: stale price warning with the date and age', () => {
    renderResult(resultOf('E10'));
    expect(screen.getByRole('region', { name: 'Check these points' })).toHaveTextContent(
      'The price was seen on November 1, 2026, 32 days before this estimate.',
    );
    const confidence = screen.getByRole('region', { name: 'Confidence' });
    expect(confidence).toHaveTextContent('Medium confidence');
    expect(confidence).toHaveTextContent('may be out of date');
    expect(confidence).toHaveTextContent('not a probability');
  });

  it('E14: zero energy price explains the estimate covers only listed expenses', () => {
    renderResult(resultOf('E14'));
    expect(comparisonCard()).toHaveTextContent(
      'The fuel or energy price is zero, so this estimate covers only the other trip expenses you listed.',
    );
  });

  it('highlights the occupancy row of the submitted occupant count', () => {
    renderResult(resultOf('E2'));
    const table = screen.getByRole('table');
    const rows = within(table).getAllByRole('row');
    expect(rows).toHaveLength(8);
    const current = table.querySelectorAll('tbody tr[aria-current="true"]');
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent('4');
    expect(current[0]).toHaveTextContent('Your trip');
  });

  it('lists the nine calculation steps in order and keeps difference_from_point in the details', () => {
    const { container } = renderResult(resultOf('E1'));
    const steps = container.querySelectorAll('.steps > li');
    expect(steps).toHaveLength(9);
    expect(steps[0]).toHaveTextContent('Distance: 350 km = 350.00 km');
    expect(steps[2]).toHaveTextContent('Energy used: 350.00 km × 6.50 L/100 km ÷ 100 = 22.75 L');
    expect(steps[4]).toHaveTextContent('Energy cost: 22.75 L × €1.800000 per litre = €40.95');
    expect(steps[7]).toHaveTextContent('Contribution per passenger: €40.95 ÷ 3 = €13.65');
    expect(steps[8]).toHaveTextContent('10% lower to 20% higher');
    const details = container.querySelector('details');
    expect(details).toHaveTextContent('Advertised price minus this contribution€1.35');
    // the difference is never outside the breakdown
    const outside = [...container.querySelectorAll('.results__body > :not(details)')];
    expect(outside.some((node) => node.textContent.includes('€1.35'))).toBe(false);
  });

  it('shows provenance: sources, versions and the evaluation time', () => {
    renderResult(resultOf('E10'));
    const section = screen.getByRole('region', { name: 'Inputs and sources' });
    expect(section).toHaveTextContent('350 km — entered by you');
    expect(section).toHaveTextContent('Seen on November 1, 2026');
    expect(section).toHaveTextContent('Methodology 1.0.0 · API contract 1.0.0');
    expect(section).toHaveTextContent(/Calculated December 3, 2026/);
  });

  it('marks an outdated result and labels mock data', () => {
    renderResult(resultOf('E1'), { outdated: true, origin: 'mock' });
    expect(screen.getByRole('status')).toHaveTextContent('Inputs changed — update the estimate');
    expect(
      screen.getByText(/Mock data: this result is a synthetic contract fixture/),
    ).toBeInTheDocument();
  });

  it('never crashes on codes this client does not know', () => {
    const base = resultOf('E1');
    const result = {
      ...base,
      warnings: [{ code: 'brand_new_warning' }],
      assumptions: [...base.assumptions, { code: 'brand_new_assumption', params: { x: '1' } }],
      limitations: [{ code: 'brand_new_limitation' }],
      confidence: { level: 'medium', factors: ['brand_new_factor'] },
    } as unknown as EvaluationResult;
    const { consoleError } = renderResult(result);
    expect(consoleError).not.toHaveBeenCalled();
    expect(screen.getByRole('region', { name: 'Check these points' })).toHaveTextContent(
      'An additional note applies to this estimate (brand_new_warning).',
    );
    expect(screen.getByRole('region', { name: 'Confidence' })).toHaveTextContent(
      'Another factor affected the confidence level.',
    );
  });
});
