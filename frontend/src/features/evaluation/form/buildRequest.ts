import type { EvaluationRequest, ExpenseInput, KnownFieldError } from '../../../api/types';
import { effectiveAdvertisedCurrency, type FormState } from './formState';

const USER_ENTERED = { kind: 'user_entered' } as const;

export type BuildResult =
  { ok: true; request: EvaluationRequest } | { ok: false; errors: KnownFieldError[] };

/**
 * Builds the contract request from the form, exactly as typed except for surrounding whitespace.
 *
 * The only client-side check is that required fields are not empty: those are reported with the
 * contract's own `required` code and pointer, so they display exactly like server errors. Every
 * other rule (decimal format, ranges, decimals per currency, dates) is the server's (plan §2).
 * Optional parts that are empty are omitted, never sent as empty strings or null.
 */
export function buildRequest(form: FormState): BuildResult {
  const distanceValue = form.distanceValue.trim();
  const consumptionValue = form.consumptionValue.trim();
  const priceAmount = form.priceAmount.trim();
  const observedOn = form.observedOn.trim();
  const advertisedAmount = form.advertisedAmount.trim();

  const missing: string[] = [];
  if (distanceValue === '') missing.push('/trip/distance/value');
  if (consumptionValue === '') missing.push('/vehicle/consumption/value');
  if (form.consumptionBasis === null) missing.push('/vehicle/consumption_basis');
  if (priceAmount === '') missing.push('/energy_price/amount');
  if (form.priceCurrency === '') missing.push('/energy_price/currency');
  form.expenses.forEach((row, index) => {
    if (row.amount.trim() === '') missing.push(`/additional_expenses/${String(index)}/amount`);
  });
  if (form.occupantCount === null) missing.push('/occupancy/occupant_count');

  if (missing.length > 0 || form.consumptionBasis === null || form.occupantCount === null) {
    return { ok: false, errors: missing.map((pointer) => ({ pointer, code: 'required' })) };
  }

  const expenses: ExpenseInput[] = form.expenses.map((row) => ({
    kind: row.kind,
    amount: row.amount.trim(),
    currency: form.priceCurrency,
    source: USER_ENTERED,
  }));

  const { officialCycle, officialPhases } = form;
  const request: EvaluationRequest = {
    trip: {
      distance: {
        value: distanceValue,
        unit: form.distanceUnit,
        source: form.distanceSource ?? USER_ENTERED,
      },
      ...(form.speedProfile === undefined ? {} : { speed_profile: form.speedProfile }),
      ...(form.hasToll === undefined ? {} : { has_toll: form.hasToll }),
    },
    vehicle: {
      energy_type: form.energyType,
      consumption: {
        value: consumptionValue,
        unit: form.consumptionUnit,
        source: form.consumptionSource ?? USER_ENTERED,
      },
      consumption_basis: form.consumptionBasis,
      ...(form.consumptionBasis !== 'official_rating' || officialCycle === null
        ? {}
        : {
            official_rating: {
              cycle: officialCycle,
              ...(officialPhases === undefined ? {} : { phases: officialPhases }),
            },
          }),
    },
    energy_price: {
      amount: priceAmount,
      currency: form.priceCurrency,
      per_unit: form.pricePerUnit,
      ...(observedOn === '' ? {} : { observed_on: observedOn }),
      source:
        form.priceReference === undefined
          ? USER_ENTERED
          : {
              kind: 'provider',
              provider_id: form.priceReference.provider_id,
              retrieved_at: form.priceReference.retrieved_at,
            },
    },
    ...(expenses.length === 0 ? {} : { additional_expenses: expenses }),
    occupancy: {
      occupant_count: form.occupantCount,
      cost_sharing_method: form.costSharingMethod,
    },
    ...(advertisedAmount === ''
      ? {}
      : {
          advertised_price: {
            amount: advertisedAmount,
            currency: effectiveAdvertisedCurrency(form),
          },
        }),
  };
  return { ok: true, request };
}
