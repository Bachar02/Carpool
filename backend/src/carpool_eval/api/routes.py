"""HTTP routes (contract paths without the ``/api`` prefix, which the proxy strips).

``POST /v1/evaluations`` reads the raw body itself instead of using FastAPI's body parsing, so
that every failure maps to the contract's problem documents: 415 for a non-JSON content type,
400 for malformed JSON, 422 with the §5.4 error set. FastAPI's default 422 shape never appears.
"""

from __future__ import annotations

import json
from typing import Any, Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from carpool_eval.api.middleware import STATE_KEY
from carpool_eval.api.responses import (
    PROBLEM_MEDIA_TYPE,
    evaluation_body,
    problem_body,
    reference_body,
)
from carpool_eval.api.validation import (
    ValidationFailure,
    error_codes,
    validate_evaluation_request,
)
from carpool_eval.application.evaluate_offer import EvaluationService

SERVICE_STATE_KEY: Final = "evaluation_service"

router = APIRouter()


class MalformedJsonError(ValueError):
    pass


def problem_response(status: int, code: str, detail: str, **kwargs: Any) -> JSONResponse:
    return JSONResponse(
        problem_body(status, code, detail, **kwargs),
        status_code=status,
        media_type=PROBLEM_MEDIA_TYPE,
    )


def _service(request: Request) -> EvaluationService:
    service: EvaluationService = getattr(request.app.state, SERVICE_STATE_KEY)
    return service


def is_json_content_type(value: str | None) -> bool:
    if value is None:
        return False
    media_type = value.split(";", 1)[0].strip().lower()
    return media_type == "application/json"


def _reject_constant(name: str) -> None:
    raise MalformedJsonError(f"non-standard JSON constant {name}")


MAX_INTEGER_DIGITS: Final = 20
"""Integers longer than this are far outside every integer field's range (occupant_count is
2-8). They are replaced by a same-signed 10^20 so validation reports the right code, without
ever converting thousands of digits (CPython limits int() to 4300 digits; review Q-56)."""


def _parse_bounded_int(text: str) -> int:
    digits = text.removeprefix("-")
    if len(digits) <= MAX_INTEGER_DIGITS:
        return int(text)
    surrogate = 10**MAX_INTEGER_DIGITS
    return -surrogate if text.startswith("-") else surrogate


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        try:
            key.encode("utf-8")
        except UnicodeEncodeError:  # a key escaping a lone UTF-16 surrogate (review Q-59)
            raise MalformedJsonError("object key is not valid Unicode") from None
        if key in result:
            raise MalformedJsonError("duplicate object key")
        result[key] = value
    return result


def parse_json_object(body: bytes) -> dict[str, Any]:
    """Strict JSON: UTF-8, no NaN/Infinity, no duplicate keys, top level must be an object."""
    try:
        text = body.decode("utf-8")
        value = json.loads(
            text,
            parse_constant=_reject_constant,
            parse_int=_parse_bounded_int,
            object_pairs_hook=_unique_object,
        )
    except (ValueError, RecursionError) as exc:  # includes JSON and Unicode decode errors
        raise MalformedJsonError("body is not valid JSON") from exc
    if not isinstance(value, dict):
        raise MalformedJsonError("body must be a JSON object")
    return value


# Every property name in contracts/openapi.yaml (checked by a test). Any other pointer segment
# is client text, possibly a place, and is logged as "?" (review SEC-02); array indices are kept.
_CONTRACT_FIELD_NAMES: Final = frozenset(
    {
        "additional_expenses",
        "additional_expenses_total",
        "adjusted_value",
        "advertised_currency",
        "advertised_percent",
        "advertised_price",
        "age_days",
        "amount",
        "assumptions",
        "base_confidence",
        "basis",
        "bounds",
        "calculation",
        "canonical_amount",
        "canonical_per_unit",
        "canonical_unit",
        "canonical_value",
        "code",
        "comparison",
        "confidence",
        "consumption",
        "consumption_bases",
        "consumption_basis",
        "consumption_canonical",
        "consumption_unit",
        "consumption_units",
        "contract_version",
        "contribution",
        "contribution_by_occupant_count",
        "cost_sharing_divisor",
        "cost_sharing_method",
        "currencies",
        "currency",
        "cycle",
        "defaults",
        "detail",
        "difference_from_point",
        "distance",
        "distance_km",
        "divisor",
        "energy_cost",
        "energy_price",
        "energy_price_canonical",
        "energy_quantity",
        "energy_quantity_in_price_unit",
        "energy_type",
        "energy_types",
        "energy_unit",
        "errors",
        "estimate",
        "estimate_currency",
        "evaluated_at",
        "extra_high",
        "extra_high_share_percent",
        "factors",
        "formula_id",
        "gap_percent",
        "hard_max",
        "hard_min",
        "has_toll",
        "high",
        "high_percent",
        "high_share_percent",
        "input_amount",
        "input_per_unit",
        "input_unit",
        "input_value",
        "inputs_used",
        "item_count",
        "kind",
        "level",
        "limitations",
        "low",
        "low_percent",
        "low_share_percent",
        "lower_pct",
        "max_additional_expenses",
        "max_advertised_price",
        "max_distance_km",
        "max_energy_price",
        "max_expense_amount",
        "medium",
        "medium_share_percent",
        "method",
        "methodology_version",
        "minor_units",
        "observed_on",
        "occupancy",
        "occupant_count",
        "occupant_count_max",
        "occupant_count_min",
        "official_rating",
        "params",
        "per_unit",
        "phases",
        "point",
        "point_percent",
        "pointer",
        "position",
        "price_units",
        "provider_id",
        "range_basis",
        "rated_value",
        "reason",
        "retrieved_at",
        "route_value",
        "scale",
        "source",
        "speed_band",
        "speed_profile",
        "stale_price_threshold_days",
        "status",
        "step",
        "steps",
        "suggested_contribution",
        "suggested_contribution_per_passenger",
        "title",
        "total",
        "trip",
        "trip_expenses",
        "type",
        "typical_max",
        "typical_min",
        "unit",
        "unit_price",
        "upper_pct",
        "value",
        "vehicle",
        "warnings",
    }
)


def _loggable_pointer(pointer: str) -> str:
    return "".join(
        "/" + (part if part in _CONTRACT_FIELD_NAMES or part.isdigit() else "?")
        for part in pointer.split("/")[1:]
    )


def _record_errors(request: Request, failure: ValidationFailure) -> None:
    state = request.scope.get("state", {}).get(STATE_KEY)
    if isinstance(state, dict):
        state["errors"] = [
            f"{_loggable_pointer(pointer)}:{code}" for pointer, code in error_codes(failure)
        ]


@router.post("/v1/evaluations")
async def evaluate_offer(request: Request) -> Response:
    if not is_json_content_type(request.headers.get("content-type")):
        return problem_response(
            415, "unsupported_media_type", "Content-Type must be application/json."
        )
    try:
        raw = parse_json_object(await request.body())
    except MalformedJsonError:
        return problem_response(400, "malformed_request", "Body must be a JSON object.")

    service = _service(request)
    evaluated_at = service.now()
    outcome = validate_evaluation_request(
        raw, currencies=service.currencies, evaluation_date=evaluated_at.date()
    )
    if isinstance(outcome, ValidationFailure):
        _record_errors(request, outcome)
        return problem_response(
            422,
            "validation_failed",
            "One or more fields are invalid; see errors.",
            errors=outcome.errors,
        )
    model, evaluation = outcome
    result = service.evaluate(evaluation, evaluated_at)
    return JSONResponse(evaluation_body(model, result))


@router.get("/v1/reference")
async def get_reference(request: Request) -> Response:
    return JSONResponse(reference_body(_service(request).reference()))


@router.get("/health")
async def get_health() -> Response:
    return JSONResponse({"status": "ok"})
