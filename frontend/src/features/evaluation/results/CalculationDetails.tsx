import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { CalculationStep, EvaluationResult } from '../../../api/types';
import {
  CONSUMPTION_UNIT_MESSAGES,
  ENERGY_UNIT_PER_MESSAGES,
  lookup,
} from '../presentation/messageIds';
import { Value, useFormat, type Formatters } from '../presentation/useFormat';
import { Quantity } from './receipt';
import { EnergyUnitLabel } from './sections';

function ConsumptionUnit({ unit }: { unit: string }) {
  const id = lookup(CONSUMPTION_UNIT_MESSAGES, unit);
  return id === undefined ? <Value>{unit}</Value> : <FormattedMessage id={id} />;
}

function PerUnit({ unit }: { unit: string }) {
  const id = lookup(ENERGY_UNIT_PER_MESSAGES, unit);
  return id === undefined ? <Value>{unit}</Value> : <FormattedMessage id={id} />;
}

/**
 * One calculation step in words, with the backend's own display values (calculation-spec §6).
 * Values are rounded independently by the backend; nothing here recomputes or "fixes" them.
 */
function StepText({ step, fmt }: { step: CalculationStep; fmt: Formatters }) {
  const money = (amount: string, currency: string) => fmt.money({ amount, currency });
  switch (step.formula_id) {
    case 'distance_to_km': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.distance_to_km"
          values={{
            input: <Quantity value={p.input_value} unit={<Value>{p.input_unit}</Value>} />,
            km: <Quantity value={p.distance_km} unit={<FormattedMessage id="distanceUnit.km" />} />,
          }}
        />
      );
    }
    case 'consumption_to_canonical': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.consumption_to_canonical"
          values={{
            input: (
              <Quantity value={p.input_value} unit={<ConsumptionUnit unit={p.input_unit} />} />
            ),
            canonical: (
              <Quantity
                value={p.canonical_value}
                unit={<ConsumptionUnit unit={p.canonical_unit} />}
              />
            ),
          }}
        />
      );
    }
    case 'route_rating': {
      const p = step.params;
      const unit = <ConsumptionUnit unit={p.unit} />;
      return (
        <FormattedMessage
          id="details.step.route_rating"
          values={{
            rated: <Quantity value={p.rated_value} unit={unit} />,
            route: <Quantity value={p.route_value} unit={unit} />,
            low: fmt.decimal(p.low_share_percent),
            medium: fmt.decimal(p.medium_share_percent),
            high: fmt.decimal(p.high_share_percent),
            extraHigh: fmt.decimal(p.extra_high_share_percent),
          }}
        />
      );
    }
    case 'real_world_adjustment': {
      const p = step.params;
      const unit = <ConsumptionUnit unit={p.unit} />;
      return (
        <FormattedMessage
          id="details.step.real_world_adjustment"
          values={{
            input: <Quantity value={p.input_value} unit={unit} />,
            percent: fmt.decimal(p.gap_percent),
            adjusted: <Quantity value={p.adjusted_value} unit={unit} />,
          }}
        />
      );
    }
    case 'energy_quantity': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.energy_quantity"
          values={{
            distance: (
              <Quantity value={p.distance_km} unit={<FormattedMessage id="distanceUnit.km" />} />
            ),
            consumption: (
              <Quantity
                value={p.consumption}
                unit={<ConsumptionUnit unit={p.consumption_unit} />}
              />
            ),
            quantity: (
              <Quantity value={p.energy_quantity} unit={<EnergyUnitLabel unit={p.energy_unit} />} />
            ),
          }}
        />
      );
    }
    case 'energy_price_to_canonical': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.energy_price_to_canonical"
          values={{
            input: money(p.input_amount, p.currency),
            inputUnit: <PerUnit unit={p.input_per_unit} />,
            canonical: money(p.canonical_amount, p.currency),
            canonicalUnit: <PerUnit unit={p.canonical_per_unit} />,
          }}
        />
      );
    }
    case 'energy_cost': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.energy_cost"
          values={{
            quantity: (
              <Quantity value={p.energy_quantity} unit={<EnergyUnitLabel unit={p.energy_unit} />} />
            ),
            price: money(p.unit_price, p.currency),
            unit: <PerUnit unit={p.energy_unit} />,
            cost: money(p.energy_cost, p.currency),
          }}
        />
      );
    }
    case 'additional_expenses_total': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.additional_expenses_total"
          values={{ total: money(p.total, p.currency), count: fmt.decimal(p.item_count) }}
        />
      );
    }
    case 'trip_expenses': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.trip_expenses"
          values={{
            energy: money(p.energy_cost, p.currency),
            additional: money(p.additional_expenses_total, p.currency),
            total: money(p.trip_expenses, p.currency),
          }}
        />
      );
    }
    case 'contribution_per_passenger': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.contribution_per_passenger"
          values={{
            total: money(p.trip_expenses, p.currency),
            divisor: fmt.decimal(p.divisor),
            contribution: money(p.contribution, p.currency),
          }}
        />
      );
    }
    case 'consumption_band': {
      const p = step.params;
      return (
        <FormattedMessage
          id="details.step.consumption_band"
          values={{ lower: fmt.decimal(p.lower_pct), upper: fmt.decimal(p.upper_pct) }}
        />
      );
    }
    default: {
      // Forward compatibility: a step this client does not know.
      const unknown: { formula_id: string } = step;
      return (
        <FormattedMessage
          id="details.step.unknown"
          values={{ id: <Value>{unknown.formula_id}</Value> }}
        />
      );
    }
  }
}

function Row({ label, value, hint }: { label: ReactNode; value: ReactNode; hint?: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        {value}
        {hint === undefined ? null : <span className="definition-list__sub">{hint}</span>}
      </dd>
    </div>
  );
}

/** "How this was calculated": the steps in order, then detail-level values (§9.1). */
export function CalculationDetails({ result }: { result: EvaluationResult }) {
  const fmt = useFormat();
  const { calculation, comparison } = result;
  const steps: readonly CalculationStep[] = calculation.steps;
  return (
    <>
      <p className="section__note">
        <FormattedMessage id="details.intro" />
      </p>
      <h4 className="details__heading">
        <FormattedMessage id="details.steps" />
      </h4>
      <ol className="steps">
        {steps.map((step) => (
          <li key={step.formula_id}>
            <StepText step={step} fmt={fmt} />
          </li>
        ))}
      </ol>
      <h4 className="details__heading">
        <FormattedMessage id="details.values" />
      </h4>
      <dl className="definition-list">
        <Row
          label={<FormattedMessage id="details.value.energyQuantityInPriceUnit" />}
          value={
            <Quantity
              value={calculation.energy_quantity_in_price_unit.value}
              unit={<EnergyUnitLabel unit={calculation.energy_quantity_in_price_unit.unit} />}
            />
          }
        />
        <Row
          label={
            <FormattedMessage
              id="details.value.energyPriceCanonical"
              values={{ unit: <PerUnit unit={calculation.energy_price_canonical.per_unit} /> }}
            />
          }
          value={fmt.money(calculation.energy_price_canonical)}
        />
        <Row
          label={<FormattedMessage id="details.value.energyCost" />}
          value={fmt.money(calculation.energy_cost)}
        />
        <Row
          label={<FormattedMessage id="details.value.additionalExpensesTotal" />}
          value={fmt.money(calculation.additional_expenses_total)}
        />
        <Row
          label={<FormattedMessage id="details.value.tripExpenses" />}
          value={fmt.money(calculation.trip_expenses)}
        />
        <Row
          label={<FormattedMessage id="details.value.contribution" />}
          value={fmt.money(calculation.suggested_contribution_per_passenger)}
        />
        {comparison.difference_from_point === undefined ? null : (
          <Row
            label={<FormattedMessage id="details.value.difference" />}
            value={fmt.money(comparison.difference_from_point)}
            hint={<FormattedMessage id="details.value.difference.hint" />}
          />
        )}
      </dl>
    </>
  );
}
