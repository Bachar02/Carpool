import type { RefObject } from 'react';
import type { LookupApi, PredictionResponse } from '../../api/lookups';
import type { EvaluationApi, EvaluationRequest, EvaluationResult } from '../../api/types';
import { useLookup, type LookupState } from '../lookup/useLookup';
import type { PredictionPlan } from './plan';

export interface RouteAdjusted {
  prediction: PredictionResponse;
  /** The second evaluation; null when there is no prediction or the evaluation failed. */
  result: EvaluationResult | null;
}

export type RouteAdjustedState = LookupState<RouteAdjusted> & { retry: () => void };

/**
 * The rating-based request with the predicted consumption. It keeps the official-rating band
 * (-10/+20 %) and its understatement note: the figure is the rating times a route factor, so it
 * inherits the rating's gap to real use (ADR-0011 amendment 2).
 */
export function predictedEvaluation(
  request: EvaluationRequest,
  prediction: PredictionResponse,
): EvaluationRequest | undefined {
  const { consumption, model, generated_at: generatedAt } = prediction;
  if (consumption === undefined || model === undefined) return undefined;
  // No advertised price: no above/below verdict is ever drawn from a predicted figure.
  const withoutPrice = { ...request };
  delete withoutPrice.advertised_price;
  return {
    ...withoutPrice,
    vehicle: {
      ...request.vehicle,
      consumption: {
        value: consumption.value,
        unit: consumption.unit as EvaluationRequest['vehicle']['consumption']['unit'],
        source: { kind: 'provider', provider_id: model.id, retrieved_at: generatedAt },
      },
      consumption_basis: 'official_rating',
    },
  };
}

/**
 * Prediction, then the second evaluation. A new submission aborts the pending one, and a late
 * answer for an earlier submission is never shown (useLookup).
 */
export function useRouteAdjusted(
  lookups: LookupApi | null,
  evaluationApi: RefObject<EvaluationApi | null>,
  plan: PredictionPlan | undefined,
): RouteAdjustedState {
  const active = plan?.kind === 'request' && lookups !== null ? plan : undefined;
  return useLookup<RouteAdjusted>(active?.id ?? null, async (signal) => {
    const api = evaluationApi.current;
    if (active === undefined || lookups === null || api === null) return { kind: 'aborted' };
    const outcome = await lookups.predictConsumption(active.request, signal);
    if (outcome.kind !== 'ok') return outcome;
    const prediction = outcome.data;
    const request =
      prediction.status === 'predicted'
        ? predictedEvaluation(active.evaluation, prediction)
        : undefined;
    if (signal.aborted) return { kind: 'aborted' };
    const evaluation = request === undefined ? undefined : await api.evaluate(request);
    const result = evaluation?.kind === 'ok' ? evaluation.result : null;
    return { kind: 'ok', data: { prediction, result } };
  });
}
