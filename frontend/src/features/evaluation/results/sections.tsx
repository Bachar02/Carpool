import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { EvaluationResult } from '../../../api/types';
import {
  BASIS_MESSAGES,
  CONFIDENCE_FACTOR_MESSAGES,
  CONSUMPTION_UNIT_MESSAGES,
  CYCLE_MESSAGES,
  DISTANCE_UNIT_MESSAGES,
  ENERGY_TYPE_MESSAGES,
  ENERGY_UNIT_MESSAGES,
  ENERGY_UNIT_PER_MESSAGES,
  EXPENSE_KIND_MESSAGES,
  HEADLINE_METHOD_MESSAGES,
  METHOD_MESSAGES,
  SOURCE_KIND_MESSAGES,
  lookup,
} from '../presentation/messageIds';
import { NoteText } from '../presentation/NoteText';
import { PROVIDER_NAMES } from '../presentation/providers';
import { Value, useFormat } from '../presentation/useFormat';
import { ConfidenceBadge } from './ConfidenceBadge';
import type { TripContext } from './JourneySection';
import { Quantity, ReceiptRow } from './receipt';

/** A message id that may be unknown to this client (new enum value): falls back to the raw code. */
function Code({ id, code }: { id: string | undefined; code: string }) {
  return id === undefined ? <Value>{code}</Value> : <FormattedMessage id={id} />;
}

export function EnergyUnitLabel({ unit }: { unit: string }) {
  return <Code id={lookup(ENERGY_UNIT_MESSAGES, unit)} code={unit} />;
}

function EnergyUnitPerLabel({ unit }: { unit: string }) {
  return <Code id={lookup(ENERGY_UNIT_PER_MESSAGES, unit)} code={unit} />;
}

function ConsumptionUnitLabel({ unit }: { unit: string }) {
  return <Code id={lookup(CONSUMPTION_UNIT_MESSAGES, unit)} code={unit} />;
}

function MethodPhrase({ method }: { method: string }) {
  return (
    <FormattedMessage id={lookup(HEADLINE_METHOD_MESSAGES, method) ?? 'headline.method.other'} />
  );
}

/** Headline (calculation-spec §9.2): the presented range, then "about {point}". */
export function Headline({ result }: { result: EvaluationResult }) {
  const fmt = useFormat();
  const range = result.estimate.suggested_contribution;
  const { occupancy } = result.inputs_used;
  return (
    <div className="headline">
      <p className="headline__label">
        <FormattedMessage id="headline.label" />
      </p>
      <p className="headline__range">{fmt.range(range)}</p>
      <p className="headline__point">
        <FormattedMessage id="headline.about" values={{ point: fmt.point(range) }} />
      </p>
      <p className="headline__basis">
        <FormattedMessage
          id="headline.basis"
          values={{
            method: <MethodPhrase method={occupancy.cost_sharing_method} />,
            occupants: (
              <FormattedMessage
                id="headline.occupants"
                values={{ count: occupancy.occupant_count }}
              />
            ),
          }}
        />
      </p>
    </div>
  );
}

export function Warnings({ result }: { result: EvaluationResult }) {
  if (result.warnings.length === 0) return null;
  return (
    <section className="callout callout--warning" aria-labelledby="warnings-heading">
      <h3 className="callout__title" id="warnings-heading">
        <FormattedMessage id="notes.warnings" />
      </h3>
      <ul className="plain-list">
        {result.warnings.map((note) => (
          <li key={note.code}>
            <NoteText kind="warning" note={note} />
          </li>
        ))}
      </ul>
    </section>
  );
}

const SHARED_MESSAGES = {
  equal_including_driver: 'receipt.shared.equal_including_driver',
  equal_passengers_only: 'receipt.shared.equal_passengers_only',
} as const;

/** The rated figure and what became of it, in one line (only when it was changed). */
function ConsumptionRow({ result }: { result: EvaluationResult }) {
  const { steps, consumption_canonical: used } = result.calculation;
  const rated = steps.find((step) => step.formula_id === 'consumption_to_canonical');
  const route = steps.find((step) => step.formula_id === 'route_rating');
  const gap = steps.find((step) => step.formula_id === 'real_world_adjustment');
  const fmt = useFormat();
  const unit = <ConsumptionUnitLabel unit={used.unit} />;
  const changed = route !== undefined || gap !== undefined;
  return (
    <ReceiptRow
      label={<FormattedMessage id="receipt.consumption" />}
      detail={
        changed && rated !== undefined ? (
          <>
            <FormattedMessage
              id="receipt.consumption.rated"
              values={{ rated: <Quantity value={rated.params.canonical_value} unit={unit} /> }}
            />
            {route === undefined ? null : (
              <>
                {' '}
                <FormattedMessage
                  id="receipt.consumption.route"
                  values={{ value: <Quantity value={route.params.route_value} unit={unit} /> }}
                />
              </>
            )}
            {gap === undefined ? null : (
              <>
                {' '}
                <FormattedMessage
                  id="receipt.consumption.gap"
                  values={{ percent: fmt.decimal(gap.params.gap_percent) }}
                />
              </>
            )}
          </>
        ) : undefined
      }
      value={<Quantity value={used.value} unit={unit} />}
    />
  );
}

/**
 * How the estimate adds up, line by line. Amounts are the presented (rounded) figures of
 * calculation-spec §9.2; exact values are in "How this was calculated".
 */
export function Receipt({ result }: { result: EvaluationResult }) {
  const fmt = useFormat();
  const { calculation, estimate, inputs_used: inputs } = result;
  const about = (amount: ReactNode) => <FormattedMessage id="receipt.about" values={{ amount }} />;
  const share = calculation.steps.find((step) => step.formula_id === 'contribution_per_passenger');
  const used = calculation.energy_quantity;
  const inPriceUnit = calculation.energy_quantity_in_price_unit;
  const quantity = (
    <Quantity value={inPriceUnit.value} unit={<EnergyUnitLabel unit={inPriceUnit.unit} />} />
  );
  return (
    <section className="section" aria-labelledby="figures-heading">
      <h3 className="section__title" id="figures-heading">
        <FormattedMessage id="receipt.heading" />
      </h3>
      <dl className="receipt">
        <ReceiptRow
          label={<FormattedMessage id="receipt.distance" />}
          value={
            <Quantity
              value={calculation.distance.value}
              unit={<FormattedMessage id="distanceUnit.km" />}
            />
          }
        />
        <ConsumptionRow result={result} />
        <ReceiptRow
          label={
            <Code id={lookup(ENERGY_TYPE_MESSAGES, inputs.energy_type)} code={inputs.energy_type} />
          }
          detail={
            <FormattedMessage
              id="receipt.energy.detail"
              values={{
                quantity:
                  inPriceUnit.unit === used.unit ? (
                    quantity
                  ) : (
                    <FormattedMessage
                      id="receipt.energy.converted"
                      values={{
                        quantity,
                        original: (
                          <Quantity
                            value={used.value}
                            unit={<EnergyUnitLabel unit={used.unit} />}
                          />
                        ),
                      }}
                    />
                  ),
                price: fmt.money(inputs.energy_price),
                unit: <EnergyUnitPerLabel unit={inputs.energy_price.per_unit} />,
              }}
            />
          }
          value={about(fmt.point(estimate.energy_cost))}
        />
        {inputs.additional_expenses.map((expense, index) => (
          <ReceiptRow
            key={`${expense.kind}-${String(index)}`}
            label={<Code id={lookup(EXPENSE_KIND_MESSAGES, expense.kind)} code={expense.kind} />}
            value={fmt.money(expense)}
          />
        ))}
        <ReceiptRow
          label={<FormattedMessage id="receipt.total" />}
          detail={
            <FormattedMessage
              id="receipt.range"
              values={{ range: fmt.range(estimate.trip_expenses) }}
            />
          }
          value={about(fmt.point(estimate.trip_expenses))}
        />
        <ReceiptRow
          total
          label={<FormattedMessage id="receipt.perPassenger" />}
          detail={
            share === undefined ? undefined : (
              <FormattedMessage
                id={
                  lookup(SHARED_MESSAGES, inputs.occupancy.cost_sharing_method) ??
                  'receipt.shared.other'
                }
                values={{ divisor: fmt.decimal(share.params.divisor) }}
              />
            )
          }
          value={about(fmt.point(estimate.suggested_contribution))}
        />
      </dl>
      <p className="section__note">
        <FormattedMessage id="receipt.note" />
      </p>
    </section>
  );
}

/** What the estimate leaves out: always visible, never folded away (here or beside the offer). */
export function Limitations({ result }: { result: EvaluationResult }) {
  return (
    <section className="section" aria-labelledby="limitations-heading">
      <h3 className="section__title" id="limitations-heading">
        <FormattedMessage id="notes.limitations" />
      </h3>
      <ul className="plain-list">
        {result.limitations.map((note) => (
          <li key={note.code}>
            <NoteText kind="limitation" note={note} />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** A native disclosure for the parts most people do not need. */
export function Disclosure({
  summary,
  className,
  children,
}: {
  summary: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <details className={`details${className === undefined ? '' : ` ${className}`}`}>
      <summary className="details__summary">
        <h3 className="details__title">
          <FormattedMessage id={summary} />
        </h3>
      </summary>
      <div className="details__body">{children}</div>
    </details>
  );
}

export function OccupancyTable({ result }: { result: EvaluationResult }) {
  const fmt = useFormat();
  const { occupancy } = result.inputs_used;
  return (
    <table className="occupancy-table">
      <caption>
        <FormattedMessage
          id="occupancy.caption"
          values={{ method: <MethodPhrase method={occupancy.cost_sharing_method} /> }}
        />
      </caption>
      <thead>
        <tr>
          <th scope="col">
            <FormattedMessage id="occupancy.column.people" />
          </th>
          <th scope="col">
            <FormattedMessage id="occupancy.column.contribution" />
          </th>
          <th scope="col">
            <FormattedMessage id="occupancy.column.point" />
          </th>
        </tr>
      </thead>
      <tbody>
        {result.estimate.contribution_by_occupant_count.map((row) => {
          const current = row.occupant_count === occupancy.occupant_count;
          return (
            <tr
              key={row.occupant_count}
              className={current ? 'occupancy-table__current' : undefined}
              aria-current={current ? 'true' : undefined}
            >
              <th scope="row">
                <span className="occupancy-table__count">
                  <FormattedMessage id="occupancy.people" values={{ count: row.occupant_count }} />
                </span>
                {current ? (
                  <span className="tag tag--accent">
                    <FormattedMessage id="occupancy.current" />
                  </span>
                ) : null}
              </th>
              <td>{fmt.range(row.suggested_contribution)}</td>
              <td>{fmt.point(row.suggested_contribution)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function ConfidenceSection({ result }: { result: EvaluationResult }) {
  return (
    <section className="section" aria-labelledby="confidence-heading">
      <div className="section__header">
        <h3 className="section__title" id="confidence-heading">
          <FormattedMessage id="confidence.heading" />
        </h3>
        <ConfidenceBadge level={result.confidence.level} />
      </div>
      <p className="section__lead">
        <FormattedMessage id="confidence.explanation" />
      </p>
      <ul className="plain-list">
        {result.confidence.factors.map((factor) => (
          <li key={factor}>
            <FormattedMessage
              id={lookup(CONFIDENCE_FACTOR_MESSAGES, factor) ?? 'confidence.factor.unknown'}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Assumptions({ result }: { result: EvaluationResult }) {
  return (
    <ul className="plain-list">
      {result.assumptions.map((note) => (
        <li key={note.code}>
          <NoteText kind="assumption" note={note} />
        </li>
      ))}
    </ul>
  );
}

function SourceLabel({ kind }: { kind: string }) {
  return (
    <FormattedMessage id={lookup(SOURCE_KIND_MESSAGES, kind) ?? 'provenance.source.unknown'} />
  );
}

function WithSource({
  value,
  source,
}: {
  value: ReactNode;
  source: { kind: string; provider_id?: string; retrieved_at?: string };
}) {
  const fmt = useFormat();
  return (
    <>
      <FormattedMessage
        id="provenance.withSource"
        values={{ value, source: <SourceLabel kind={source.kind} /> }}
      />
      {source.provider_id === undefined || source.retrieved_at === undefined ? null : (
        <span className="definition-list__sub">
          <FormattedMessage
            id="provenance.retrieved"
            values={{
              // Unknown providers are shown as the service names them.
              provider: (
                <bdi>{lookup(PROVIDER_NAMES, source.provider_id) ?? source.provider_id}</bdi>
              ),
              date: fmt.timestamp(source.retrieved_at),
            }}
          />
        </span>
      )}
    </>
  );
}

export function Provenance({
  result,
  context,
}: {
  result: EvaluationResult;
  context?: TripContext | undefined;
}) {
  const fmt = useFormat();
  const inputs = result.inputs_used;
  const price = inputs.energy_price;
  return (
    <>
      <dl className="definition-list">
        <div>
          <dt>
            <FormattedMessage id="provenance.distance" />
          </dt>
          <dd>
            <WithSource
              source={inputs.distance.source}
              value={
                <Quantity
                  value={inputs.distance.value}
                  unit={
                    <Code
                      id={lookup(DISTANCE_UNIT_MESSAGES, inputs.distance.unit)}
                      code={inputs.distance.unit}
                    />
                  }
                />
              }
            />
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="provenance.consumption" />
          </dt>
          <dd>
            <WithSource
              source={inputs.consumption.source}
              value={
                <>
                  <Code
                    id={lookup(ENERGY_TYPE_MESSAGES, inputs.energy_type)}
                    code={inputs.energy_type}
                  />
                  {' · '}
                  <Quantity
                    value={inputs.consumption.value}
                    unit={<ConsumptionUnitLabel unit={inputs.consumption.unit} />}
                  />
                </>
              }
            />
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="provenance.basis" />
          </dt>
          <dd>
            <Code
              id={lookup(BASIS_MESSAGES, inputs.consumption_basis)?.label}
              code={inputs.consumption_basis}
            />
            {inputs.official_rating === undefined ? null : (
              <span className="definition-list__sub">
                <Code
                  id={lookup(CYCLE_MESSAGES, inputs.official_rating.cycle)}
                  code={inputs.official_rating.cycle}
                />
              </span>
            )}
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="provenance.price" />
          </dt>
          <dd>
            <WithSource
              source={price.source}
              value={
                <FormattedMessage
                  id="provenance.pricePer"
                  values={{
                    amount: fmt.money(price),
                    unit: <EnergyUnitPerLabel unit={price.per_unit} />,
                  }}
                />
              }
            />
            {price.observed_on === undefined ? null : (
              <span className="definition-list__sub">
                <FormattedMessage
                  id="provenance.observedOn"
                  values={{ date: fmt.date(price.observed_on) }}
                />
              </span>
            )}
            {context?.priceReference === undefined ? null : (
              <span className="definition-list__sub">
                <a href={context.priceReference.source_url} rel="noreferrer" target="_blank">
                  <bdi>{context.priceReference.source_name}</bdi>
                </a>
              </span>
            )}
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="provenance.occupancy" />
          </dt>
          <dd>
            <FormattedMessage
              id="headline.occupants"
              values={{ count: inputs.occupancy.occupant_count }}
            />
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="provenance.method" />
          </dt>
          <dd>
            <Code
              id={lookup(METHOD_MESSAGES, inputs.occupancy.cost_sharing_method)?.label}
              code={inputs.occupancy.cost_sharing_method}
            />
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="provenance.expenses" />
          </dt>
          <dd>
            {inputs.additional_expenses.length === 0 ? (
              <FormattedMessage id="provenance.expenses.none" />
            ) : (
              <ul className="plain-list plain-list--compact">
                {inputs.additional_expenses.map((expense, index) => (
                  <li key={`${expense.kind}-${String(index)}`}>
                    <WithSource
                      source={expense.source}
                      value={
                        <>
                          <Code
                            id={lookup(EXPENSE_KIND_MESSAGES, expense.kind)}
                            code={expense.kind}
                          />{' '}
                          {fmt.money(expense)}
                        </>
                      }
                    />
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </div>
        {inputs.advertised_price === undefined ? null : (
          <div>
            <dt>
              <FormattedMessage id="provenance.advertised" />
            </dt>
            <dd>{fmt.money(inputs.advertised_price)}</dd>
          </div>
        )}
      </dl>
      <p className="section__note">
        <FormattedMessage
          id="provenance.versions"
          values={{
            methodology: <Value>{result.methodology_version}</Value>,
            contract: <Value>{result.contract_version}</Value>,
          }}
        />
        <br />
        <FormattedMessage
          id="provenance.evaluatedAt"
          values={{ date: fmt.timestamp(result.evaluated_at) }}
        />
      </p>
    </>
  );
}
