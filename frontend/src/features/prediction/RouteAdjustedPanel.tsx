import { useId, type ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { PredictionRequest, PredictionResponse } from '../../api/lookups';
import type { EvaluationResult } from '../../api/types';
import { lookup } from '../evaluation/presentation/messageIds';
import { NoteText, UnitLabel } from '../evaluation/presentation/NoteText';
import { Value, useFormat } from '../evaluation/presentation/useFormat';
import { ConfidenceBadge } from '../evaluation/results/ConfidenceBadge';
import { EnergyUnitLabel, Quantity } from '../evaluation/results/sections';
import { FOCUS_LANDING, LookupLoading, retryKeepingFocus } from '../lookup/LookupStatus';
import type { PredictionPlan } from './plan';
import type { RouteAdjustedState } from './useRouteAdjusted';

type RatingCycle = PredictionRequest['vehicle']['rating_cycle'];
type Factor = NonNullable<PredictionResponse['factors']>[number];
type Input = NonNullable<PredictionResponse['inputs']>[number];
type Model = NonNullable<PredictionResponse['model']>;

const ZERO = /^-?0(\.0+)?$/;
const ORIGINS = ['supplied', 'assumed', 'unavailable', 'not_used'] as const;

const REASONS: Readonly<Record<NonNullable<PredictionResponse['reason']>, string>> = {
  unsupported_powertrain: 'prediction.reason.unsupported_powertrain',
  needs_official_rating: 'prediction.reason.needs_official_rating',
  model_not_available: 'prediction.reason.model_not_available',
  outside_model_range: 'prediction.reason.outside_model_range',
};

/** Direction and size of one effect, read from the signed string without parsing it. */
function FactorText({ factor }: { factor: Factor }) {
  const fmt = useFormat();
  const value = factor.effect_percent;
  const negative = value.startsWith('-');
  const direction = ZERO.test(value) ? 'same' : negative ? 'lower' : 'higher';
  return (
    <FormattedMessage
      id={`prediction.factor.${factor.code}`}
      values={{
        effect: (
          <FormattedMessage
            id={`prediction.effect.${direction}`}
            values={{ percent: fmt.decimal(negative ? value.slice(1) : value) }}
          />
        ),
      }}
    />
  );
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="prediction__block">
      <h4 className="prediction__subtitle">
        <FormattedMessage id={title} />
      </h4>
      {children}
    </div>
  );
}

function Inputs({ inputs }: { inputs: readonly Input[] }) {
  return (
    <dl className="prediction__inputs">
      {ORIGINS.map((origin) => {
        const named = inputs.filter((input) => input.origin === origin);
        if (named.length === 0) return null;
        return (
          <div key={origin}>
            <dt>
              <FormattedMessage id={`prediction.origin.${origin}`} />
            </dt>
            {named.map((input) => (
              <dd key={input.name}>
                <FormattedMessage id={`prediction.input.${input.name}`} />
              </dd>
            ))}
          </div>
        );
      })}
    </dl>
  );
}

function ModelFacts({ model }: { model: Model }) {
  const fmt = useFormat();
  const { evaluation } = model;
  const name = <bdi>{model.dataset_name}</bdi>;
  return (
    <>
      <p>
        <FormattedMessage
          id={`prediction.maturity.${model.maturity}`}
          values={{ version: <Value>{model.version}</Value> }}
        />{' '}
        <FormattedMessage id={`prediction.kind.${model.kind}`} />
      </p>
      <p>
        <FormattedMessage
          id="prediction.dataset"
          values={{
            dataset: /^https?:\/\//.test(model.dataset_url) ? (
              <a href={model.dataset_url} target="_blank" rel="noreferrer">
                {name}
              </a>
            ) : (
              name
            ),
            licence: <bdi>{model.dataset_licence}</bdi>,
          }}
        />
      </p>
      <p>
        {evaluation === undefined ? (
          <FormattedMessage id="prediction.evaluation.none" />
        ) : (
          <FormattedMessage
            id="prediction.evaluation"
            values={{
              vehicles: fmt.decimal(String(evaluation.held_out_vehicles)),
              trips: fmt.decimal(String(evaluation.held_out_trips)),
              model: fmt.decimal(evaluation.model_mape_percent),
              baseline: fmt.decimal(evaluation.route_blind_mape_percent),
            }}
          />
        )}
      </p>
    </>
  );
}

/**
 * Cost and contribution from the second evaluation. Deliberately no above/below verdict: the
 * comparison with the advertised price stays with the established rating-based result.
 */
function Costs({ result }: { result: EvaluationResult }) {
  const fmt = useFormat();
  const { estimate } = result;
  return (
    <>
      <dl className="side-by-side">
        <div>
          <dt>
            <FormattedMessage id="prediction.contribution" />
          </dt>
          <dd>{fmt.range(estimate.suggested_contribution)}</dd>
          <dd className="prediction__about">
            <FormattedMessage
              id="headline.about"
              values={{ point: fmt.point(estimate.suggested_contribution) }}
            />
          </dd>
        </div>
        <div>
          <dt>
            <FormattedMessage id="figures.energyCost" />
          </dt>
          <dd>{fmt.range(estimate.energy_cost)}</dd>
          <dd className="prediction__about">
            <FormattedMessage
              id="headline.about"
              values={{ point: fmt.point(estimate.energy_cost) }}
            />
          </dd>
        </div>
      </dl>
      <p className="section__note">
        <FormattedMessage id="prediction.costRange" />
      </p>
      <p>
        <FormattedMessage id="prediction.noVerdict" />
      </p>
      {result.warnings.length === 0 ? null : (
        <ul className="plain-list">
          {result.warnings.map((note) => (
            <li key={note.code}>
              <NoteText kind="warning" note={note} />
            </li>
          ))}
        </ul>
      )}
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
      {/* Always Low: the predicted figure's error against official ratings has never been
          measured, whatever the evaluation says of its inputs (ADR-0011 amendment 2, RR-02). */}
      <ConfidenceBadge level="low" />
    </>
  );
}

function Predicted({
  prediction,
  result,
  ratingCycle,
  onRetry,
}: {
  prediction: PredictionResponse;
  result: EvaluationResult | null;
  ratingCycle: RatingCycle;
  onRetry: () => void;
}) {
  const fmt = useFormat();
  const { consumption, energy, range, model, rated_consumption: rated } = prediction;
  const speed = prediction.average_speed_kmh;
  const factors = prediction.factors ?? [];
  const limitations = prediction.limitations ?? [];
  if (consumption === undefined || model === undefined) {
    return (
      <p>
        <FormattedMessage id="prediction.failed" />
      </p>
    );
  }
  return (
    <>
      <p className="prediction__value">
        <Quantity value={consumption.value} unit={<UnitLabel unit={consumption.unit} />} />
      </p>
      {rated === undefined ? null : (
        <p className="section__note">
          <FormattedMessage
            id="prediction.rated"
            values={{
              rating: <Quantity value={rated.value} unit={<UnitLabel unit={rated.unit} />} />,
            }}
          />
        </p>
      )}
      {/* The figure is the rating times a factor, so the rating's own gap to real use remains. */}
      <p className="section__note">
        <FormattedMessage id="prediction.ratingMayUnderstate" />
        {ratingCycle === 'wltp' ? (
          <>
            {' '}
            <FormattedMessage id="prediction.ratingUpperValue" />
          </>
        ) : null}
      </p>
      {energy === undefined ? null : (
        <p>
          <FormattedMessage
            id="prediction.energy"
            values={{
              energy: (
                <Quantity value={energy.value} unit={<EnergyUnitLabel unit={energy.unit} />} />
              ),
            }}
          />
        </p>
      )}
      {range === undefined ? (
        <p className="section__note">
          <FormattedMessage id="prediction.range.none" />
        </p>
      ) : (
        <>
          <p>
            <FormattedMessage
              id="prediction.range"
              values={{
                low: fmt.decimal(range.low.value),
                high: fmt.decimal(range.high.value),
                unit: <UnitLabel unit={range.high.unit} />,
              }}
            />
          </p>
          <p className="section__note">
            <FormattedMessage id="prediction.range.explain" />
          </p>
        </>
      )}
      {result === null ? (
        <div className="lookup-error" role="alert">
          <p>
            <FormattedMessage id="prediction.costFailed" />
          </p>
          <div className="lookup-error__actions">
            <button
              type="button"
              className="button button--secondary"
              onClick={(event) => {
                retryKeepingFocus(event.currentTarget, onRetry);
              }}
            >
              <FormattedMessage id="lookup.retry" />
            </button>
          </div>
        </div>
      ) : (
        <Costs result={result} />
      )}
      <Block title="prediction.factors">
        {speed === undefined ? null : (
          <p>
            <FormattedMessage id="prediction.speed" values={{ speed: fmt.decimal(speed) }} />
          </p>
        )}
        {factors.length === 0 ? (
          <p>
            <FormattedMessage id="prediction.factors.none" />
          </p>
        ) : (
          <ul className="plain-list">
            {factors.map((factor) => (
              <li key={factor.code}>
                <FactorText factor={factor} />
              </li>
            ))}
          </ul>
        )}
      </Block>
      <details className="prediction__details">
        <summary>
          <FormattedMessage id="prediction.details" />
        </summary>
        <Block title="prediction.inputs">
          <Inputs inputs={prediction.inputs ?? []} />
        </Block>
        <Block title="notes.limitations">
          <ul className="plain-list">
            {limitations.map((code) => (
              <li key={code}>
                <FormattedMessage id={`prediction.limitation.${code}`} />
              </li>
            ))}
          </ul>
        </Block>
        <Block title="prediction.model">
          <ModelFacts model={model} />
        </Block>
      </details>
    </>
  );
}

/** Why there is no figure, with the tested limits when the trip is outside them. */
function Unavailable({ prediction }: { prediction: PredictionResponse }) {
  const fmt = useFormat();
  const supported = prediction.supported_range;
  return (
    <>
      <p>
        <FormattedMessage id={lookup(REASONS, prediction.reason ?? '') ?? 'prediction.failed'} />
      </p>
      {supported === undefined ? null : (
        <p className="section__note">
          <FormattedMessage
            id="prediction.supportedRange"
            values={{
              distance: fmt.decimal(supported.distance_max_km),
              min: fmt.decimal(supported.speed_min_kmh),
              max: fmt.decimal(supported.speed_max_kmh),
            }}
          />
        </p>
      )}
    </>
  );
}

/** Shown beside, never instead of, the rating-based result (ADR-0011 decision 6). */
export function RouteAdjustedPanel({
  plan,
  state,
}: {
  plan: PredictionPlan;
  state: RouteAdjustedState;
}) {
  const heading = useId();
  if (plan.kind === 'not_applicable') return null;
  if (plan.kind === 'request' && state.status === 'idle') return null;

  let body: ReactNode = null;
  if (plan.kind === 'not_eligible') {
    body = (
      <p>
        <FormattedMessage id="prediction.notEligible" />
      </p>
    );
  } else if (state.status === 'loading') {
    body = <LookupLoading id="prediction.loading" />;
  } else if (state.status === 'failed') {
    body = (
      <div className="lookup-error" role="alert">
        <p>
          <FormattedMessage id="prediction.failed" />
        </p>
        <div className="lookup-error__actions">
          <button
            type="button"
            className="button button--secondary"
            onClick={(event) => {
              retryKeepingFocus(event.currentTarget, state.retry);
            }}
          >
            <FormattedMessage id="lookup.retry" />
          </button>
        </div>
      </div>
    );
  } else if (state.status === 'ok') {
    const { prediction, result } = state.data;
    if (prediction.status === 'predicted') {
      body = (
        <Predicted
          prediction={prediction}
          result={result}
          ratingCycle={plan.request.vehicle.rating_cycle}
          onRetry={state.retry}
        />
      );
    } else {
      body = <Unavailable prediction={prediction} />;
    }
  }

  return (
    <section className="card prediction" aria-labelledby={heading}>
      <h3 className="prediction__title" id={heading} tabIndex={-1} {...FOCUS_LANDING}>
        <FormattedMessage id="prediction.heading" />
      </h3>
      <p className="section__note">
        <FormattedMessage id="prediction.intro" />
      </p>
      {body}
    </section>
  );
}
