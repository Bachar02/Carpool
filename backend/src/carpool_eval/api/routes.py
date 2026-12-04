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


def _is_json_content_type(value: str | None) -> bool:
    if value is None:
        return False
    media_type = value.split(";", 1)[0].strip().lower()
    return media_type == "application/json"


def _reject_constant(name: str) -> None:
    raise MalformedJsonError(f"non-standard JSON constant {name}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise MalformedJsonError("duplicate object key")
        result[key] = value
    return result


def parse_json_object(body: bytes) -> dict[str, Any]:
    """Strict JSON: UTF-8, no NaN/Infinity, no duplicate keys, top level must be an object."""
    try:
        text = body.decode("utf-8")
        value = json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise MalformedJsonError("body is not valid JSON") from exc
    if not isinstance(value, dict):
        raise MalformedJsonError("body must be a JSON object")
    return value


def _record_errors(request: Request, failure: ValidationFailure) -> None:
    state = request.scope.get("state", {}).get(STATE_KEY)
    if isinstance(state, dict):
        state["errors"] = [f"{pointer}:{code}" for pointer, code in error_codes(failure)]


@router.post("/v1/evaluations")
async def evaluate_offer(request: Request) -> Response:
    if not _is_json_content_type(request.headers.get("content-type")):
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
