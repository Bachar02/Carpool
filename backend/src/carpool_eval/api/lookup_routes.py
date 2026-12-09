"""The lookup endpoints. Places and coordinates arrive only in POST bodies (ADR-0005)."""

from __future__ import annotations

from typing import Any, Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from carpool_eval.api import lookup_responses as bodies
from carpool_eval.api.lookup_validation import (
    validate_place_search,
    validate_price_query,
    validate_route_request,
    validate_vehicle_query,
    validate_vehicle_search,
)
from carpool_eval.api.middleware import STATE_KEY
from carpool_eval.api.routes import (
    MalformedJsonError,
    is_json_content_type,
    parse_json_object,
    problem_response,
)
from carpool_eval.api.validation import ValidationFailure
from carpool_eval.application.lookups import LookupService
from carpool_eval.ports.providers import LookupFailure, LookupFailureReason

LOOKUP_STATE_KEY: Final = "lookup_service"

router = APIRouter()

_UNAVAILABLE: Final = (
    502,
    "provider_unavailable",
    "The lookup is unavailable; enter the value manually.",
)
_FAILURES: Final = {
    LookupFailureReason.NOT_FOUND: (404, "no_route", "No route was found between these points."),
    LookupFailureReason.TIMEOUT: (504, "provider_timeout", "The provider did not answer in time."),
    LookupFailureReason.RATE_LIMITED: (429, "rate_limited", "Too many lookups; try again shortly."),
    LookupFailureReason.UNAVAILABLE: _UNAVAILABLE,
    LookupFailureReason.BAD_RESPONSE: _UNAVAILABLE,
}
_LOGGABLE_FIELDS: Final = frozenset(
    {"query", "language", "near", "origin", "destination", "lat", "lon"}
    | {"market", "make", "model", "country", "energy_type", "q"}
)


def _service(request: Request) -> LookupService:
    service: LookupService = getattr(request.app.state, LOOKUP_STATE_KEY)
    return service


def _failure(reason: LookupFailureReason) -> Response:
    return problem_response(*_FAILURES[reason])


def invalid_response(
    request: Request, failure: ValidationFailure, loggable: frozenset[str] = _LOGGABLE_FIELDS
) -> Response:
    """422, logging only pointers made of known field names, and the codes."""
    state = request.scope.get("state", {}).get(STATE_KEY)
    if isinstance(state, dict):
        # Unknown field names are client text (possibly a place): log them as "?".
        state["errors"] = [
            "".join(
                "/" + (part if part in loggable else "?") for part in error.pointer.split("/")[1:]
            )
            + f":{error.code.value}"
            for error in failure.errors
        ]
    return problem_response(
        422,
        "validation_failed",
        "One or more fields are invalid; see errors.",
        errors=failure.errors,
    )


async def json_body(request: Request) -> dict[str, Any] | Response:
    if not is_json_content_type(request.headers.get("content-type")):
        return problem_response(
            415, "unsupported_media_type", "Content-Type must be application/json."
        )
    try:
        return parse_json_object(await request.body())
    except MalformedJsonError:
        return problem_response(400, "malformed_request", "Body must be a JSON object.")


@router.post("/v1/places/search")
async def search_places(request: Request) -> Response:
    raw = await json_body(request)
    if isinstance(raw, Response):
        return raw
    parsed = validate_place_search(raw)
    if isinstance(parsed, ValidationFailure):
        return invalid_response(request, parsed)
    provider = _service(request).places
    if provider is None:
        return _failure(LookupFailureReason.UNAVAILABLE)
    result = await provider.search(*parsed)
    if isinstance(result, LookupFailure):
        return _failure(result.reason)
    return JSONResponse(bodies.places_body(result))


@router.post("/v1/routes")
async def find_routes(request: Request) -> Response:
    raw = await json_body(request)
    if isinstance(raw, Response):
        return raw
    parsed = validate_route_request(raw)
    if isinstance(parsed, ValidationFailure):
        return invalid_response(request, parsed)
    provider = _service(request).routes
    if provider is None:
        return _failure(LookupFailureReason.UNAVAILABLE)
    result = await provider.find_routes(*parsed)
    if isinstance(result, LookupFailure):
        return _failure(result.reason)
    return JSONResponse(bodies.routes_body(result))


@router.get("/v1/vehicles")
async def browse_vehicles(request: Request) -> Response:
    path = validate_vehicle_query(request.query_params.multi_items())
    if isinstance(path, ValidationFailure):
        return invalid_response(request, path)
    catalog = _service(request).vehicles
    if not path:
        return JSONResponse(bodies.markets_body(catalog.markets()))
    if len(path) == 1:
        return JSONResponse({"makes": list(catalog.makes(path[0]))})
    if len(path) == 2:
        return JSONResponse({"models": list(catalog.models(path[0], path[1]))})
    return JSONResponse(bodies.variants_body(catalog.variants(path[0], path[1], path[2])))


@router.get("/v1/vehicles/search")
async def search_vehicles(request: Request) -> Response:
    parsed = validate_vehicle_search(request.query_params.multi_items())
    if isinstance(parsed, ValidationFailure):
        return invalid_response(request, parsed)
    return JSONResponse(bodies.matches_body(_service(request).vehicles.search(*parsed)))


@router.get("/v1/energy-prices")
async def get_energy_prices(request: Request) -> Response:
    parsed = validate_price_query(request.query_params.multi_items())
    if isinstance(parsed, ValidationFailure):
        return invalid_response(request, parsed)
    return JSONResponse(bodies.prices_body(_service(request).prices.prices(*parsed)))
