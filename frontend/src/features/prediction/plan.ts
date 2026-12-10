// Decides whether, and with what, to ask for a route-adjusted prediction. Values are copied as the
// exact strings; nothing is computed.
import type { PredictionRequest, Route } from '../../api/lookups';
import type { EvaluationRequest } from '../../api/types';
import type { FormState } from '../evaluation/form/formState';
import type { VehicleSelection } from '../vehicle/VehiclePicker';

type RatingCycle = Exclude<PredictionRequest['vehicle']['rating_cycle'], 'none'>;

/** Official test cycle of each market's dataset. Other markets get no prediction. */
const RATING_CYCLES: Readonly<Partial<Record<string, RatingCycle>>> = {
  us: 'epa_label',
  fr: 'wltp',
};

/** Only for a selected version whose official rating is still untouched. */
export function ratingCycleFor(
  vehicle: VehicleSelection,
  form: FormState,
): RatingCycle | undefined {
  const untouched =
    form.consumptionSource !== undefined &&
    form.consumptionSource.provider_id === vehicle.variant?.provenance.provider_id &&
    form.consumptionBasis === 'official_rating';
  return untouched ? RATING_CYCLES[vehicle.market] : undefined;
}

export type PredictionPlan =
  /** Manual distance or no selected version: nothing is said. */
  | { kind: 'not_applicable' }
  /** A route and a version, but no untouched official rating of a supported market. */
  | { kind: 'not_eligible' }
  | {
      kind: 'request';
      /** Unique per submission, so that each one is asked anew. */
      id: string;
      request: PredictionRequest;
      /** The rating-based evaluation request; the second evaluation is derived from it. */
      evaluation: EvaluationRequest;
    };

export function planPrediction({
  request,
  route,
  vehicle,
  form,
}: {
  request: EvaluationRequest;
  /** The route whose distance is being sent; undefined in manual-distance mode. */
  route: Route | undefined;
  vehicle: VehicleSelection;
  form: FormState;
}): PredictionPlan {
  const { variant } = vehicle;
  if (route === undefined || variant === null) {
    return { kind: 'not_applicable' };
  }
  const cycle = ratingCycleFor(vehicle, form);
  if (cycle === undefined) return { kind: 'not_eligible' };
  // A zero-length route has nothing to predict (compared as text: no arithmetic here).
  if (route.duration_seconds === 0 || /^0(\.0+)?$/.test(route.distance.value)) {
    return { kind: 'not_applicable' };
  }
  const { consumption } = request.vehicle;
  return {
    kind: 'request',
    id: crypto.randomUUID(),
    evaluation: request,
    request: {
      vehicle: {
        powertrain: variant.powertrain,
        consumption: { value: consumption.value, unit: consumption.unit },
        rating_cycle: cycle,
      },
      route: {
        distance_km: route.distance.value,
        duration_seconds: route.duration_seconds,
        ...(route.elevation === undefined
          ? {}
          : { ascent_m: route.elevation.ascent_m, descent_m: route.elevation.descent_m }),
      },
      occupant_count: request.occupancy.occupant_count,
    },
  };
}
