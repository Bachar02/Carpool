"""Map domain results to contract JSON (``EvaluationResult``, ``ReferenceData``, ``Problem``).

Values are already formatted by the domain (calculation-spec §9); this module only arranges
them. ``inputs_used`` echoes the accepted request strings exactly as sent.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any, Final

from pydantic import BaseModel

from carpool_eval.api.models import EvaluationRequest
from carpool_eval.api.validation import FieldError
from carpool_eval.domain.evaluation import Comparison, Evaluation
from carpool_eval.domain.explanations import Note
from carpool_eval.domain.presentation import ComparisonStatus, PresentedRange
from carpool_eval.domain.reference import ReferenceData

type JsonObject = dict[str, Any]

CONTRACT_VERSION: Final = "1.1.0"
"""``info.version`` of ``contracts/openapi.yaml`` (calculation-spec §14)."""


def _echo(model: BaseModel) -> JsonObject:
    """Exactly the fields the client sent (no defaults added)."""
    return model.model_dump(mode="json", exclude_unset=True)


def _range(presented: PresentedRange) -> JsonObject:
    low, point, high, step = presented.formatted()
    return {
        "low": low,
        "point": point,
        "high": high,
        "step": step,
        "currency": presented.currency,
    }


def _note(note: Note) -> JsonObject:
    if note.params is None:
        return {"code": note.code}
    return {"code": note.code, "params": dict(note.params)}


def _comparison(comparison: Comparison, currency: str) -> JsonObject:
    advertised = comparison.advertised_price
    match comparison.status:
        case ComparisonStatus.NOT_REQUESTED:
            return {"status": comparison.status.value}
        case ComparisonStatus.NOT_COMPARABLE if advertised is not None:
            return {
                "status": comparison.status.value,
                "reason": "currency_mismatch",
                "advertised_price": {
                    "amount": advertised.amount.text,
                    "currency": advertised.currency,
                },
            }
        case ComparisonStatus.COMPARED if (
            advertised is not None
            and comparison.position is not None
            and comparison.difference_from_point is not None
        ):
            body: JsonObject = {
                "status": comparison.status.value,
                "advertised_price": {
                    "amount": advertised.amount.text,
                    "currency": advertised.currency,
                },
                "position": comparison.position.value,
                "difference_from_point": {
                    "amount": comparison.difference_from_point,
                    "currency": currency,
                },
            }
            if comparison.scale is not None:
                body["scale"] = asdict(comparison.scale)
            return body
        case _:
            raise AssertionError("unreachable: inconsistent comparison")


def evaluation_body(request: EvaluationRequest, result: Evaluation) -> JsonObject:
    detail = result.calculation
    estimate = result.estimate
    currency = result.currency
    inputs_used: JsonObject = {
        "distance": _echo(request.trip.distance),
        "consumption": _echo(request.vehicle.consumption),
        "consumption_basis": request.vehicle.consumption_basis,
        "energy_type": request.vehicle.energy_type,
        "energy_price": _echo(request.energy_price),
        "additional_expenses": [_echo(item) for item in request.additional_expenses],
        "occupancy": {
            "occupant_count": request.occupancy.occupant_count,
            "cost_sharing_method": request.occupancy.cost_sharing_method,
            "cost_sharing_divisor": result.divisor,
        },
    }
    if request.advertised_price is not None:
        inputs_used["advertised_price"] = _echo(request.advertised_price)
    if request.vehicle.official_rating is not None:
        inputs_used["official_rating"] = _echo(request.vehicle.official_rating)
    if request.trip.speed_profile is not None:
        inputs_used["speed_profile"] = [_echo(row) for row in request.trip.speed_profile]
    if request.trip.has_toll is not None:
        inputs_used["has_toll"] = request.trip.has_toll

    return {
        "contract_version": CONTRACT_VERSION,
        "methodology_version": result.methodology_version,
        "evaluated_at": result.evaluated_at,
        "currency": currency,
        "inputs_used": inputs_used,
        "calculation": {
            "distance": {"value": detail.distance_km, "unit": "km"},
            "consumption_canonical": {
                "value": detail.consumption_canonical,
                "unit": detail.consumption_unit.value,
            },
            "energy_quantity": {"value": detail.energy_quantity, "unit": detail.energy_unit.value},
            "energy_quantity_in_price_unit": {
                "value": detail.energy_quantity_in_price_unit,
                "unit": detail.price_unit.value,
            },
            "energy_price_canonical": {
                "amount": detail.energy_price_canonical,
                "currency": currency,
                "per_unit": detail.energy_unit.value,
            },
            "energy_cost": {"amount": detail.energy_cost, "currency": currency},
            "additional_expenses_total": {
                "amount": detail.additional_expenses_total,
                "currency": currency,
            },
            "trip_expenses": {"amount": detail.trip_expenses, "currency": currency},
            "suggested_contribution_per_passenger": {
                "amount": detail.contribution,
                "currency": currency,
            },
            "steps": [
                {"formula_id": step.formula_id, "params": dict(step.params)}
                for step in detail.steps
            ],
        },
        "estimate": {
            "energy_cost": _range(estimate.energy_cost),
            "trip_expenses": _range(estimate.trip_expenses),
            "suggested_contribution": _range(estimate.contribution),
            "range_basis": {
                "source": "consumption_basis",
                "basis": estimate.basis.value,
                "lower_pct": str(estimate.lower_pct),
                "upper_pct": str(estimate.upper_pct),
            },
            "contribution_by_occupant_count": [
                {
                    "occupant_count": row.occupant_count,
                    "cost_sharing_divisor": row.divisor,
                    "suggested_contribution": _range(row.contribution),
                }
                for row in estimate.scenarios
            ],
        },
        "comparison": _comparison(result.comparison, currency),
        "confidence": {
            "level": result.explanations.confidence.level.value,
            "factors": [factor.value for factor in result.explanations.confidence.factors],
        },
        "assumptions": [_note(note) for note in result.explanations.assumptions],
        "limitations": [_note(note) for note in result.explanations.limitations],
        "warnings": [_note(note) for note in result.explanations.warnings],
    }


def reference_body(reference: ReferenceData) -> JsonObject:
    bounds = reference.bounds
    return {
        "contract_version": CONTRACT_VERSION,
        "methodology_version": reference.methodology_version,
        "energy_types": [
            {
                "energy_type": item.energy_type.value,
                "consumption_units": [unit.value for unit in item.consumption_units],
                "price_units": [unit.value for unit in item.price_units],
            }
            for item in reference.energy_types
        ],
        "currencies": [
            {"code": code, "minor_units": minor_units} for code, minor_units in reference.currencies
        ],
        "consumption_units": [
            {
                "unit": item.unit.value,
                "hard_min": item.hard_min,
                "hard_max": item.hard_max,
                "typical_min": item.typical_min,
                "typical_max": item.typical_max,
            }
            for item in reference.consumption_units
        ],
        "consumption_bases": [
            {
                "basis": item.basis.value,
                "lower_pct": item.lower_pct,
                "upper_pct": item.upper_pct,
                "base_confidence": item.base_confidence.value,
            }
            for item in reference.consumption_bases
        ],
        "bounds": {
            "max_distance_km": bounds.max_distance_km,
            "occupant_count_min": bounds.occupant_count_min,
            "occupant_count_max": bounds.occupant_count_max,
            "max_additional_expenses": bounds.max_additional_expenses,
            "max_energy_price": bounds.max_energy_price,
            "max_expense_amount": bounds.max_expense_amount,
            "max_advertised_price": bounds.max_advertised_price,
        },
        "stale_price_threshold_days": reference.stale_price_threshold_days,
        "defaults": {"cost_sharing_method": reference.default_cost_sharing_method.value},
    }


# ---------------------------------------------------------------- problems (RFC 9457)

PROBLEM_MEDIA_TYPE: Final = "application/problem+json"

_TITLES: Final = {
    "malformed_request": "Malformed request",
    "payload_too_large": "Payload too large",
    "unsupported_media_type": "Unsupported media type",
    "validation_failed": "Validation failed",
    "rate_limited": "Too many requests",
    "not_found": "Not found",
    "method_not_allowed": "Method not allowed",
    "internal_error": "Internal error",
    "no_route": "No route",
    "provider_unavailable": "Provider unavailable",
    "provider_timeout": "Provider timeout",
}


def problem_body(
    status: int, code: str, detail: str, errors: Sequence[FieldError] = ()
) -> JsonObject:
    """A problem document. ``detail`` must never contain submitted values or secrets."""
    body: JsonObject = {
        "type": "about:blank",
        "title": _TITLES[code],
        "status": status,
        "detail": detail,
        "code": code,
    }
    if code == "validation_failed":
        body["errors"] = [{"pointer": e.pointer, "code": e.code.value} for e in errors]
    return body
