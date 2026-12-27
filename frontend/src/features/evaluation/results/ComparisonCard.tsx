import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { EvaluationResult } from '../../../api/types';
import type { Powertrain } from '../../../api/lookups';
import { comparisonPresentation } from '../presentation/comparison';
import { POSITION_MESSAGES } from '../presentation/messageIds';
import { NoteText, UnitLabel } from '../presentation/NoteText';
import { Value, useFormat } from '../presentation/useFormat';
import { ConfidenceBadge } from './ConfidenceBadge';
import { PriceScale } from './PriceScale';

function SideBySide({ advertised, estimated }: { advertised: ReactNode; estimated: ReactNode }) {
  return (
    <dl className="side-by-side">
      <div>
        <dt>
          <FormattedMessage id="comparison.advertised" />
        </dt>
        <dd>{advertised}</dd>
      </div>
      <div>
        <dt>
          <FormattedMessage id="comparison.estimated" />
        </dt>
        <dd>{estimated}</dd>
      </div>
    </dl>
  );
}

export function ComparisonCard({
  result,
  powertrain,
}: {
  result: EvaluationResult;
  powertrain?: Powertrain | undefined;
}) {
  const fmt = useFormat();
  const context = comparisonPresentation(result, powertrain);
  const { presentation } = context;

  let body: ReactNode;
  switch (presentation.kind) {
    case 'not_requested':
      body = (
        <>
          <p className="comparison__title">
            <FormattedMessage id="comparison.notRequested.title" />
          </p>
          <p>
            <FormattedMessage id="comparison.notRequested.body" />
          </p>
        </>
      );
      break;
    case 'not_comparable':
      body = (
        <>
          <p className="comparison__title">
            <FormattedMessage id="comparison.notComparable.title" />
          </p>
          <p>
            <FormattedMessage
              id="comparison.notComparable.body"
              values={{
                advertised: <Value>{presentation.advertised.currency}</Value>,
                estimate: <Value>{presentation.estimateCurrency}</Value>,
              }}
            />
          </p>
          <SideBySide
            advertised={fmt.money(presentation.advertised)}
            estimated={fmt.range(result.estimate.suggested_contribution)}
          />
        </>
      );
      break;
    case 'label_withheld':
      body = (
        <>
          <p className="comparison__title">
            <FormattedMessage id="comparison.withheld.title" />
          </p>
          <p>
            {presentation.warning === undefined ? (
              <FormattedMessage
                id={
                  presentation.reason === 'plug_in_hybrid'
                    ? 'comparison.withheld.plugInHybrid'
                    : 'comparison.withheld.missing'
                }
              />
            ) : (
              <FormattedMessage
                id="comparison.withheld.officialRating"
                values={{
                  min: fmt.decimal(presentation.warning.params.typical_min),
                  max: fmt.decimal(presentation.warning.params.typical_max),
                  unit: <UnitLabel unit={presentation.warning.params.unit} />,
                }}
              />
            )}
          </p>
          <SideBySide
            advertised={fmt.money(presentation.advertised)}
            estimated={fmt.range(presentation.range)}
          />
        </>
      );
      break;
    case 'positioned':
      body = (
        <>
          <p className="comparison__title comparison__statement">
            <FormattedMessage id={POSITION_MESSAGES[presentation.position]} />
          </p>
          <PriceScale
            scale={result.comparison.scale}
            advertised={fmt.money(presentation.advertised)}
            range={fmt.range(presentation.range)}
          />
          {presentation.position === 'above_range' ? (
            <p>
              <FormattedMessage id="comparison.aboveContext" />
            </p>
          ) : null}
        </>
      );
      break;
  }

  return (
    <section className="section comparison" aria-labelledby="comparison-heading">
      <h3 className="section__title" id="comparison-heading">
        <FormattedMessage id="comparison.heading" />
      </h3>
      {body}
      {context.showZeroEnergyPriceNote ? (
        <p className="comparison__note">
          <FormattedMessage id="comparison.zeroPrice" />
        </p>
      ) : null}
      {context.showExclusionsAndConfidence ? (
        <div className="comparison__context">
          <div>
            <p className="comparison__context-title">
              <FormattedMessage id="comparison.exclusions" />
            </p>
            <ul className="plain-list">
              {result.limitations.map((note) => (
                <li key={note.code}>
                  <NoteText kind="limitation" note={note} />
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="comparison__context-title">
              <FormattedMessage id="comparison.confidence" />
            </p>
            <ConfidenceBadge level={result.confidence.level} />
          </div>
        </div>
      ) : null}
      {context.ratingNote === undefined ? null : (
        <p className="comparison__note">
          <NoteText kind="assumption" note={context.ratingNote} />
        </p>
      )}
    </section>
  );
}
