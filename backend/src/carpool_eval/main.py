"""Composition root: load configuration and reference data, wire the application.

``create_app`` is the only place that performs I/O at startup (reading the ISO 4217 table) and
the only place that chooses the clock. Tests inject both.
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from typing import Final

from fastapi import FastAPI, Request
from fastapi.responses import Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from carpool_eval.api.middleware import REQUEST_LOGGER_NAME, SecurityMiddleware
from carpool_eval.api.routes import SERVICE_STATE_KEY, problem_response, router
from carpool_eval.application.evaluate_offer import Clock, EvaluationService, system_clock
from carpool_eval.config import Settings, load_settings
from carpool_eval.domain.currency_table import CurrencyTable, parse_currency_table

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


async def _http_exception_handler(request: Request, exc: Exception) -> Response:
    status = exc.status_code if isinstance(exc, StarletteHTTPException) else 500
    code, detail = _HTTP_CODES.get(status, ("internal_error", "Unexpected server error."))
    response = problem_response(status if status in _HTTP_CODES else 500, code, detail)
    if status == 405 and isinstance(exc, StarletteHTTPException) and exc.headers:
        allow = exc.headers.get("Allow")
        if allow:
            response.headers["Allow"] = allow
    return response


async def _unhandled_exception_handler(request: Request, exc: Exception) -> Response:
    # Never include stack traces or inputs in the response (contract InternalError).
    return problem_response(500, "internal_error", "Unexpected server error.")


def create_app(*, settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    """Build the ASGI application. ``clock`` returns an aware UTC ``datetime``."""
    resolved = settings if settings is not None else load_settings()
    configure_logging(resolved)
    service = EvaluationService(
        currencies=load_currency_table(resolved),
        clock=clock if clock is not None else system_clock,
    )
    app = FastAPI(
        title="Carpool Price Evaluator API",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,  # contracts/openapi.yaml is authoritative (ADR-0004)
    )
    setattr(app.state, SERVICE_STATE_KEY, service)
    app.include_router(router)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unhandled_exception_handler)
    app.add_middleware(SecurityMiddleware)
    return app


def fixed_clock(moment: datetime) -> Clock:
    """A clock that always returns ``moment`` (tests and reproducible local runs)."""

    def clock() -> datetime:
        return moment

    return clock
