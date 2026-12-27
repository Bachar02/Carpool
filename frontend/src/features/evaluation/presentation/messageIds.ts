/**
 * Contract code -> message id. Each map is a `Record` over the generated contract union, so
 * regenerating the schema with a new code fails typecheck until a message is added here (and the
 * catalogue test then requires the id in en.json). Codes a newer backend sends that this client
 * does not know fall back to generic messages at runtime (forward compatibility, review Q-92).
 */
import type {
  AssumptionCode,
  ComparisonPosition,
  ConfidenceFactor,
  ConfidenceLevel,
  ConsumptionBasis,
  ConsumptionUnit,
  CostSharingMethod,
  DistanceUnit,
  EnergyType,
  EnergyUnit,
  ExpenseKind,
  FieldErrorCode,
  FormulaId,
  LimitationCode,
  OfficialCycle,
  ProblemCode,
  SourceKind,
  WarningCode,
} from '../../../api/types';

export const ENERGY_TYPE_MESSAGES: Readonly<Record<EnergyType, string>> = {
  gasoline: 'energyType.gasoline',
  diesel: 'energyType.diesel',
  lpg: 'energyType.lpg',
  electricity: 'energyType.electricity',
};

export const DISTANCE_UNIT_MESSAGES: Readonly<Record<DistanceUnit, string>> = {
  km: 'distanceUnit.km',
  mi: 'distanceUnit.mi',
};

export const CONSUMPTION_UNIT_MESSAGES: Readonly<Record<ConsumptionUnit, string>> = {
  l_per_100km: 'consumptionUnit.l_per_100km',
  km_per_l: 'consumptionUnit.km_per_l',
  mpg_us: 'consumptionUnit.mpg_us',
  mpg_imp: 'consumptionUnit.mpg_imp',
  kwh_per_100km: 'consumptionUnit.kwh_per_100km',
  wh_per_km: 'consumptionUnit.wh_per_km',
  km_per_kwh: 'consumptionUnit.km_per_kwh',
  mi_per_kwh: 'consumptionUnit.mi_per_kwh',
};

/** Unit symbol after a quantity ("22.75 L"). */
export const ENERGY_UNIT_MESSAGES: Readonly<Record<EnergyUnit, string>> = {
  l: 'energyUnit.l',
  gal_us: 'energyUnit.gal_us',
  gal_imp: 'energyUnit.gal_imp',
  kwh: 'energyUnit.kwh',
};

/** Unit name after "per" ("per litre"). */
export const ENERGY_UNIT_PER_MESSAGES: Readonly<Record<EnergyUnit, string>> = {
  l: 'energyUnit.per.l',
  gal_us: 'energyUnit.per.gal_us',
  gal_imp: 'energyUnit.per.gal_imp',
  kwh: 'energyUnit.per.kwh',
};

export const BASIS_MESSAGES: Readonly<Record<ConsumptionBasis, { label: string; help: string }>> = {
  measured: { label: 'basis.measured', help: 'basis.measured.help' },
  official_rating: { label: 'basis.official_rating', help: 'basis.official_rating.help' },
  estimate: { label: 'basis.estimate', help: 'basis.estimate.help' },
};

export const METHOD_MESSAGES: Readonly<Record<CostSharingMethod, { label: string; help: string }>> =
  {
    equal_including_driver: {
      label: 'method.equal_including_driver',
      help: 'method.equal_including_driver.help',
    },
    equal_passengers_only: {
      label: 'method.equal_passengers_only',
      help: 'method.equal_passengers_only.help',
    },
  };

export const HEADLINE_METHOD_MESSAGES: Readonly<Record<CostSharingMethod, string>> = {
  equal_including_driver: 'headline.method.equal_including_driver',
  equal_passengers_only: 'headline.method.equal_passengers_only',
};

export const EXPENSE_KIND_MESSAGES: Readonly<Record<ExpenseKind, string>> = {
  toll: 'expenseKind.toll',
  parking: 'expenseKind.parking',
  ferry: 'expenseKind.ferry',
  other: 'expenseKind.other',
};

export const FIELD_ERROR_MESSAGES: Readonly<Record<FieldErrorCode | 'unrecognized', string>> = {
  required: 'fieldError.required',
  unknown_field: 'fieldError.unknown_field',
  invalid_type: 'fieldError.invalid_type',
  invalid_decimal: 'fieldError.invalid_decimal',
  value_out_of_range: 'fieldError.value_out_of_range',
  too_many_decimal_places: 'fieldError.too_many_decimal_places',
  too_many_items: 'fieldError.too_many_items',
  unknown_currency: 'fieldError.unknown_currency',
  currency_mismatch: 'fieldError.currency_mismatch',
  unit_incompatible_with_energy_type: 'fieldError.unit_incompatible_with_energy_type',
  unsupported_value: 'fieldError.unsupported_value',
  date_in_future: 'fieldError.date_in_future',
  unrecognized: 'fieldError.unrecognized',
};

export const PROBLEM_MESSAGES: Readonly<Record<ProblemCode | 'unrecognized', string>> = {
  malformed_request: 'submit.problem.malformed_request',
  payload_too_large: 'submit.problem.payload_too_large',
  unsupported_media_type: 'submit.problem.unsupported_media_type',
  validation_failed: 'submit.problem.validation_failed',
  rate_limited: 'submit.problem.rate_limited',
  not_found: 'submit.problem.not_found',
  method_not_allowed: 'submit.problem.method_not_allowed',
  internal_error: 'submit.problem.internal_error',
  unrecognized: 'submit.problem.unrecognized',
};

export const CONFIDENCE_LEVEL_MESSAGES: Readonly<Record<ConfidenceLevel, string>> = {
  high: 'confidence.level.high',
  medium: 'confidence.level.medium',
  low: 'confidence.level.low',
};

export const CONFIDENCE_FACTOR_MESSAGES: Readonly<Record<ConfidenceFactor, string>> = {
  consumption_measured: 'confidence.factor.consumption_measured',
  consumption_official_rating: 'confidence.factor.consumption_official_rating',
  consumption_estimate: 'confidence.factor.consumption_estimate',
  consumption_outside_typical_range: 'confidence.factor.consumption_outside_typical_range',
  energy_price_stale: 'confidence.factor.energy_price_stale',
  toll_not_included: 'confidence.factor.toll_not_included',
};

export const POSITION_MESSAGES: Readonly<Record<ComparisonPosition, string>> = {
  below_range: 'comparison.position.below_range',
  within_range: 'comparison.position.within_range',
  above_range: 'comparison.position.above_range',
};

/** Assumptions with params use a per-param message; see NoteText. */
export const ASSUMPTION_MESSAGES: Readonly<Record<AssumptionCode, string>> = {
  cost_sharing_method: 'assumption.cost_sharing_method.other',
  advertised_price_per_passenger: 'assumption.advertised_price_per_passenger',
  distance_as_provided: 'assumption.distance_as_provided',
  energy_price_as_provided: 'assumption.energy_price_as_provided',
  energy_price_date_unknown: 'assumption.energy_price_date_unknown',
  consumption_constant_conditions: 'assumption.consumption_constant_conditions',
  consumption_band: 'assumption.consumption_band',
  route_speed_matched: 'assumption.route_speed_matched',
  official_rating_may_understate: 'assumption.official_rating_may_understate',
  real_world_gap_applied: 'assumption.real_world_gap_applied',
  rating_already_adjusted: 'assumption.rating_already_adjusted',
  ev_charging_losses_may_be_excluded: 'assumption.ev_charging_losses_may_be_excluded',
};

export const COST_SHARING_ASSUMPTION_MESSAGES: Readonly<Record<CostSharingMethod, string>> = {
  equal_including_driver: 'assumption.cost_sharing_method.equal_including_driver',
  equal_passengers_only: 'assumption.cost_sharing_method.equal_passengers_only',
};

export const LIMITATION_MESSAGES: Readonly<Record<LimitationCode, string>> = {
  excludes_vehicle_operating_costs: 'limitation.excludes_vehicle_operating_costs',
  no_tolls_included: 'limitation.no_tolls_included',
  no_currency_conversion: 'limitation.no_currency_conversion',
};

export const WARNING_MESSAGES: Readonly<Record<WarningCode, string>> = {
  consumption_outside_typical_range: 'warning.consumption_outside_typical_range',
  official_rating_below_typical_range: 'warning.official_rating_below_typical_range',
  energy_price_stale: 'warning.energy_price_stale',
  energy_price_zero: 'warning.energy_price_zero',
  toll_on_route_not_included: 'warning.toll_on_route_not_included',
};

export const STEP_MESSAGES: Readonly<Record<FormulaId, string>> = {
  distance_to_km: 'details.step.distance_to_km',
  consumption_to_canonical: 'details.step.consumption_to_canonical',
  route_rating: 'details.step.route_rating',
  real_world_adjustment: 'details.step.real_world_adjustment',
  energy_quantity: 'details.step.energy_quantity',
  energy_price_to_canonical: 'details.step.energy_price_to_canonical',
  energy_cost: 'details.step.energy_cost',
  additional_expenses_total: 'details.step.additional_expenses_total',
  trip_expenses: 'details.step.trip_expenses',
  contribution_per_passenger: 'details.step.contribution_per_passenger',
  consumption_band: 'details.step.consumption_band',
};

export const SOURCE_KIND_MESSAGES: Readonly<Record<SourceKind, string>> = {
  user_entered: 'provenance.source.user_entered',
  provider: 'provenance.source.provider',
};

/** Looks up a code that may be unknown to this client version (never throws). */
export function lookup<T extends string, V>(
  map: Readonly<Record<T, V>>,
  code: string,
): V | undefined {
  return Object.hasOwn(map, code) ? map[code as T] : undefined;
}

export const CYCLE_MESSAGES: Readonly<Record<OfficialCycle, string>> = {
  wltp: 'cycle.wltp',
  epa_label: 'cycle.epa_label',
};
