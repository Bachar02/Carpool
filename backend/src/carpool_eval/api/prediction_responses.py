"""Map a prediction to the JSON of ``contracts/predictions.openapi.yaml``."""

from __future__ import annotations

from datetime import UTC
from fractions import Fraction
from typing import Any

from carpool_eval.application.predictions import PredictionOutcome
from carpool_eval.domain.numbers import format_fixed
from carpool_eval.domain.prediction import Prediction, RouteModel, UnavailableReason

type JsonObject = dict[str, Any]


def _quantity(value: Fraction, unit: str) -> JsonObject:
    return {"value": format_fixed(value, 2), "unit": unit}


def _consumption(value: Fraction) -> JsonObject:
    return _quantity(value, "l_per_100km")


def _model(model: RouteModel, result: Prediction) -> JsonObject:
    evaluation = result.evaluation
    return {
        "id": model.model_id,
        "version": model.version,
        "kind": model.kind.value,
        "maturity": model.maturity.value,
        "dataset_name": model.dataset.name,
        "dataset_url": model.dataset.url,
        "dataset_licence": model.dataset.licence,
        "evaluation": {
            "route_blind_mape_percent": evaluation.route_blind_mape_percent,
            "model_mape_percent": evaluation.model_mape_percent,
            "held_out_trips": evaluation.held_out_trips,
            "held_out_vehicles": evaluation.held_out_vehicles,
        },
    }


def _unavailable(
    outcome: PredictionOutcome, reason: UnavailableReason, generated_at: str
) -> JsonObject:
    body: JsonObject = {
        "status": "unavailable",
        "generated_at": generated_at,
        "reason": reason.value,
    }
    if reason is UnavailableReason.OUTSIDE_MODEL_RANGE and outcome.model is not None:
        fitted = outcome.model.powertrains[outcome.powertrain]
        body["supported_range"] = {
            "distance_max_km": format_fixed(fitted.distance_max_km, 1),
            "speed_min_kmh": format_fixed(fitted.speed_min_kmh, 1),
            "speed_max_kmh": format_fixed(fitted.speed_max_kmh, 1),
        }
    return body


def prediction_body(outcome: PredictionOutcome) -> JsonObject:
    moment = outcome.generated_at.astimezone(UTC).replace(microsecond=0, tzinfo=None)
    generated_at = moment.isoformat() + "Z"
    result = outcome.result
    if isinstance(result, UnavailableReason):
        return _unavailable(outcome, result, generated_at)
    if outcome.model is None:
        raise AssertionError("unreachable: a prediction implies a model")
    body: JsonObject = {
        "status": "predicted",
        "generated_at": generated_at,
        "model": _model(outcome.model, result),
        "consumption": _consumption(result.consumption_l_per_100km),
        "energy": _quantity(result.energy_l, "l"),
        "rated_consumption": _consumption(result.rated_l_per_100km),
        "average_speed_kmh": format_fixed(result.average_speed_kmh, 1),
        "factors": [
            {"code": f.code.value, "effect_percent": format_fixed(f.effect_percent, 1)}
            for f in result.factors
        ],
        "inputs": [{"name": n.value, "origin": o.value} for n, o in result.inputs],
        "limitations": [code.value for code in result.limitations],
    }
    if result.range is not None:
        body["range"] = {
            "low": _consumption(result.range.low),
            "high": _consumption(result.range.high),
            "coverage_percent": result.range.coverage_percent,
            "kind": "trip_variation",
        }
    return body
