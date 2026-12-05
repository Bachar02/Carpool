import type { ReactNode, Ref } from 'react';
import { FormattedMessage } from 'react-intl';
import type { ApiOrigin, EvaluationResult } from '../../../api/types';
import { CalculationDetails } from './CalculationDetails';
import { ComparisonCard } from './ComparisonCard';
import { JourneySection, type TripContext } from './JourneySection';
import {
  AssumptionsAndLimitations,
  ConfidenceSection,
  Headline,
  KeyFigures,
  OccupancyTable,
  Provenance,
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
  /** The experimental route-adjusted panel, shown after the rating-based comparison. */
  routeAdjusted?: ReactNode;
}

export function ResultsView({
  result,
  origin,
  outdated,
  headingRef,
  context,
  routeAdjusted,
}: ResultsViewProps) {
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
        <Headline result={result} />
        <Warnings result={result} />
        <ComparisonCard result={result} powertrain={context?.powertrain} />
        {routeAdjusted}
        <KeyFigures result={result} />
        {context === undefined ? null : <JourneySection context={context} />}
        <ConfidenceSection result={result} />
        <OccupancyTable result={result} />
        <AssumptionsAndLimitations result={result} />
        <CalculationDetails result={result} />
        <Provenance result={result} context={context} />
      </div>
    </div>
  );
}
