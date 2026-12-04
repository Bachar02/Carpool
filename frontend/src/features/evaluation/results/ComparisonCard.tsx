import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { ComparisonPosition, EvaluationResult } from '../../../api/types';
import type { Powertrain } from '../../../api/lookups';
import { comparisonPresentation } from '../presentation/comparison';
import { POSITION_MESSAGES } from '../presentation/messageIds';
import { NoteText, UnitLabel } from '../presentation/NoteText';
import { Value, useFormat } from '../presentation/useFormat';
import { ConfidenceBadge } from './ConfidenceBadge';

const ZONES: readonly { position: ComparisonPosition; label: string }[] = [
  { position: 'below_range', label: 'comparison.zone.below' },
  { position: 'within_range', label: 'comparison.zone.within' },
  { position: 'above_range', label: 'comparison.zone.above' },
];

/**
 * Three categorical zones with the advertised price in the zone named by `comparison.position`.
 * There is deliberately no proportional placement: that would need client arithmetic, and
 * distance from the range is not the headline (calculation-spec §10.2).
 */
function ZoneScale({
  position,
  advertisedText,
  rangeText,
}: {
  position: ComparisonPosition;
  advertisedText: ReactNode;
  rangeText: ReactNode;
}) {
  return (
    <div className="zone-scale">
      <p className="visually-hidden">
        <FormattedMessage id="comparison.scale.label" />
      </p>
      <ol className="zone-scale__zones">
        {ZONES.map((zone) => {
          const active = zone.position === position;
          return (
            <li
              key={zone.position}
              className={`zone zone--${zone.position}${active ? ' zone--active' : ''}`}
              aria-current={active ? 'true' : undefined}
            >
              <span className="zone__marker-slot">
                {active ? (
                  <span className="zone__marker">
                    <FormattedMessage
                      id="comparison.zone.marker"
                      values={{ price: advertisedText }}
                    />
                  </span>
                ) : null}
              </span>
              <span className="zone__bar" aria-hidden="true" />
              <span className="zone__label">
                <FormattedMessage id={zone.label} />
                {zone.position === 'within_range' ? (
                  <span className="zone__range">{rangeText}</span>
                ) : null}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="zone-scale__note">
        <FormattedMessage id="comparison.scale.note" />
      </p>
    </div>
  );
}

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
  let tone = 'neutral';
  switch (presentation.kind) {
    case 'not_requested':
      tone = 'invite';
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
          <ZoneScale
            position={presentation.position}
            advertisedText={fmt.money(presentation.advertised)}
            rangeText={fmt.range(presentation.range)}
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
    <section className={`card comparison comparison--${tone}`} aria-labelledby="comparison-heading">
      <h3 className="card__eyebrow" id="comparison-heading">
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
      {context.showOfficialRatingNote ? (
        <p className="comparison__note">
          <span className="comparison__note-title">
            <FormattedMessage id="comparison.officialRating" />
          </span>{' '}
          <NoteText kind="assumption" note={{ code: 'official_rating_may_understate' }} />
        </p>
      ) : null}
    </section>
  );
}
