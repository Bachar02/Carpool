import type { Ref } from 'react';
import { FormattedMessage } from 'react-intl';
import type { ApiOrigin, EvaluationResult } from '../../../api/types';
import { comparisonPresentation } from '../presentation/comparison';
import { CalculationDetails } from './CalculationDetails';
import { ComparisonCard } from './ComparisonCard';
import { JourneySection, type TripContext } from './JourneySection';
import {
  Assumptions,
  ConfidenceSection,
  Disclosure,
  Headline,
  Limitations,
  OccupancyTable,
  Provenance,
  Receipt,
  Warnings,
} from './sections';

export interface ResultsViewProps {
  result: EvaluationResult;
  origin: ApiOrigin;
  /** The form changed since this result was calculated. */
  outdated: boolean;
  headingRef: Ref<HTMLHeadingElement>;
  /** What the user selected when this result was requested (route, vehicle, price source). */
  context?: TripContext | undefined;
}

export function ResultsView({ result, origin, outdated, headingRef, context }: ResultsViewProps) {
  const { showExclusionsAndConfidence } = comparisonPresentation(result, context?.powertrain);
  return (
    <div className={`results${outdated ? ' results--outdated' : ''}`}>
      <h2 className="results__heading" ref={headingRef} tabIndex={-1}>
        <FormattedMessage id="results.heading" />
      </h2>
      {origin === 'mock' ? (
        <p className="callout callout--mock">
          <FormattedMessage id="results.mock" />
        </p>
      ) : null}
      {outdated ? (
        <p className="callout callout--outdated" role="status">
          <FormattedMessage id="results.outdated" />
        </p>
      ) : null}
      <div className="results__body">
        {context === undefined ? null : <JourneySection context={context} />}
        <Headline result={result} />
        <Warnings result={result} />
        <ComparisonCard result={result} powertrain={context?.powertrain} />
        <Receipt result={result} />
        <ConfidenceSection result={result} />
        {/* The comparison lists them itself when it shows an offer above the range (§10.3). */}
        {showExclusionsAndConfidence ? null : <Limitations result={result} />}
        <div className="disclosures">
          <Disclosure summary="occupancy.heading">
            <OccupancyTable result={result} />
          </Disclosure>
          <Disclosure summary="notes.assumptions">
            <Assumptions result={result} />
          </Disclosure>
          <Disclosure summary="details.summary">
            <CalculationDetails result={result} />
          </Disclosure>
          <Disclosure summary="provenance.heading">
            <Provenance result={result} context={context} />
          </Disclosure>
        </div>
      </div>
    </div>
  );
}
