import type { Ref } from 'react';
import { FormattedMessage } from 'react-intl';
import type { ApiOrigin, EvaluationResult } from '../../../api/types';
import { CalculationDetails } from './CalculationDetails';
import { ComparisonCard } from './ComparisonCard';
import {
  AssumptionsAndLimitations,
  ConfidenceSection,
  Headline,
  KeyFigures,
  OccupancyTable,
  Provenance,
  Warnings,
} from './sections';

export function EmptyState() {
  const steps = [
    { n: '1', title: 'empty.step1.title', body: 'empty.step1.body' },
    { n: '2', title: 'empty.step2.title', body: 'empty.step2.body' },
    { n: '3', title: 'empty.step3.title', body: 'empty.step3.body' },
  ] as const;
  return (
    <div className="empty-state">
      <h2 className="results__heading">
        <FormattedMessage id="empty.heading" />
      </h2>
      <ol className="how-it-works">
        {steps.map((step) => (
          <li key={step.n}>
            <span className="how-it-works__number" aria-hidden="true">
              {step.n}
            </span>
            <div>
              <p className="how-it-works__title">
                <FormattedMessage id={step.title} />
              </p>
              <p className="how-it-works__body">
                <FormattedMessage id={step.body} />
              </p>
            </div>
          </li>
        ))}
      </ol>
      <div className="coverage">
        <div className="coverage__item">
          <p className="coverage__title">
            <FormattedMessage id="empty.covers.title" />
          </p>
          <p>
            <FormattedMessage id="empty.covers.body" />
          </p>
        </div>
        <div className="coverage__item coverage__item--muted">
          <p className="coverage__title">
            <FormattedMessage id="empty.excludes.title" />
          </p>
          <p>
            <FormattedMessage id="empty.excludes.body" />
          </p>
        </div>
      </div>
    </div>
  );
}

export interface ResultsViewProps {
  result: EvaluationResult;
  origin: ApiOrigin;
  /** The form changed since this result was calculated. */
  outdated: boolean;
  headingRef: Ref<HTMLHeadingElement>;
}

export function ResultsView({ result, origin, outdated, headingRef }: ResultsViewProps) {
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
        <ComparisonCard result={result} />
        <KeyFigures result={result} />
        <ConfidenceSection result={result} />
        <OccupancyTable result={result} />
        <AssumptionsAndLimitations result={result} />
        <CalculationDetails result={result} />
        <Provenance result={result} />
      </div>
    </div>
  );
}
