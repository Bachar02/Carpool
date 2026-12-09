"""Composition root: load configuration and reference data, wire the application.

``create_app`` is the only place that performs I/O at startup (reading the ISO 4217 table, the
lookup snapshots and the prediction model) and the only place that chooses the clock and the
concrete adapters. Tests inject settings, clock, provider transport and timing.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from typing import Final

import httpx2
from fastapi import FastAPI, Request
from fastapi.responses import Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from carpool_eval.adapters import photon, valhalla
from carpool_eval.adapters.http import ProviderClient, Timing
from carpool_eval.adapters.route_model import JsonRouteModel
from carpool_eval.adapters.snapshots import (
    SnapshotEnergyPrices,
    SnapshotError,
    SnapshotVehicleCatalog,
)
from carpool_eval.api.lookup_routes import LOOKUP_STATE_KEY
from carpool_eval.api.lookup_routes import router as lookup_router
from carpool_eval.api.middleware import REQUEST_LOGGER_NAME, SecurityMiddleware
from carpool_eval.api.prediction_routes import PREDICTION_STATE_KEY
from carpool_eval.api.prediction_routes import router as prediction_router
from carpool_eval.api.routes import SERVICE_STATE_KEY, problem_response, router
from carpool_eval.application.evaluate_offer import Clock, EvaluationService, system_clock
from carpool_eval.application.lookups import LookupService
from carpool_eval.application.predictions import PredictionService
from carpool_eval.config import ConfigurationError, ProviderSettings, Settings, load_settings
from carpool_eval.domain.currency_table import CurrencyTable, parse_currency_table
from carpool_eval.domain.prediction import RouteModel
from carpool_eval.ports.prediction import RouteModelError, RouteModelSource

# The composition seam. Timing is listed because it is part of create_app's signature.
__all__ = [
    "Timing",
    "build_lookups",
    "configure_logging",
    "create_app",
    "fixed_clock",
    "load_currency_table",
    "load_route_model",
]

_HTTP_CODES: Final = {
    404: ("not_found", "No such resource."),
    405: ("method_not_allowed", "Method not allowed for this resource."),
}


def load_currency_table(settings: Settings) -> CurrencyTable:
    return parse_currency_table(settings.currency_table_path.read_text(encoding="utf-8"))


def configure_logging(settings: Settings) -> None:
    """One JSON object per line on stderr for the request log (ADR-0005)."""
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    logger.setLevel(settings.log_level.value)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.propagate = False


def load_route_model(source: RouteModelSource) -> RouteModel | None:
    """A missing or invalid model only disables predictions (ADR-0011), with a warning."""
    try:
        return source.load()
    except RouteModelError as exc:
        record = {"event": "route_model_unavailable", "detail": str(exc)}
        logging.getLogger(REQUEST_LOGGER_NAME).warning(json.dumps(record, separators=(",", ":")))
        return None


async def _http_exception_handler(request: Request, exc: Exception) -> Response:
    status = exc.status_code if isinstance(exc, StarletteHTTPException) else 500
    code, detail = _HTTP_CODES.get(status, ("internal_error", "Unexpected server error."))
    response = problem_response(status if status in _HTTP_CODES else 500, code, detail)
    if status == 405 and isinstance(exc, StarletteHTTPException) and exc.headers:
        allow = exc.headers.get("Allow")
        if allow:
            response.headers["Allow"] = allow
    return response


def build_lookups(
    settings: Settings,
    *,
    clock: Clock,
    transport: httpx2.AsyncBaseTransport | None,
    timing: Timing,
) -> LookupService:
    def client(provider: ProviderSettings, max_bytes: int) -> ProviderClient:
        return ProviderClient(
            base_url=provider.base_url,
            timeout=provider.timeout_seconds,
            max_bytes=max_bytes,
            timing=timing,
            transport=transport,
        )

    try:
        vehicles = SnapshotVehicleCatalog(settings.lookup_data_dir)
        prices = SnapshotEnergyPrices(settings.lookup_data_dir)
    except SnapshotError as exc:
        raise ConfigurationError(f"Invalid lookup snapshot: {exc}") from None
    places = routes = None
    if settings.photon.enabled:
        places = photon.PhotonPlaceSearch(client(settings.photon, photon.MAX_RESPONSE_BYTES))
    if settings.valhalla.enabled:
        routes = valhalla.ValhallaRouting(
            client(settings.valhalla, valhalla.MAX_RESPONSE_BYTES), clock=clock, timing=timing
        )
    return LookupService(places=places, routes=routes, vehicles=vehicles, prices=prices)


def create_app(
    *,
    settings: Settings | None = None,
    clock: Clock | None = None,
    provider_transport: httpx2.AsyncBaseTransport | None = None,
    timing: Timing | None = None,
) -> FastAPI:
    """Build the ASGI application. ``clock`` returns an aware UTC ``datetime``.

    ``provider_transport`` and ``timing`` replace the network and rate-limit waiting in tests.
    """
    resolved = settings if settings is not None else load_settings()
    configure_logging(resolved)
    service = EvaluationService(
        currencies=load_currency_table(resolved),
        clock=clock if clock is not None else system_clock,
    )
    lookups = build_lookups(
        resolved,
        clock=clock if clock is not None else system_clock,
        transport=provider_transport,
        timing=timing if timing is not None else Timing(),
    )
    predictions = PredictionService(
        model=load_route_model(JsonRouteModel(resolved.route_model_path)),
        clock=clock if clock is not None else system_clock,
    )
    app = FastAPI(
        title="Carpool Price Evaluator API",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,  # contracts/openapi.yaml is authoritative (ADR-0004)
    )
    setattr(app.state, SERVICE_STATE_KEY, service)
    setattr(app.state, LOOKUP_STATE_KEY, lookups)
    setattr(app.state, PREDICTION_STATE_KEY, predictions)
    app.include_router(router)
    app.include_router(lookup_router)
    app.include_router(prediction_router)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    # Unhandled exceptions are turned into a 500 problem by SecurityMiddleware, so the
    # response keeps the security headers (review Q-55).
    app.add_middleware(SecurityMiddleware)
    return app


def fixed_clock(moment: datetime) -> Clock:
    """A clock that always returns ``moment`` (tests and reproducible local runs)."""

    def clock() -> datetime:
        return moment

    return clock
