"""``POST /v1/predictions``. No places or coordinates are accepted."""

from __future__ import annotations

from typing import Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from carpool_eval.api.lookup_routes import invalid_response, json_body
from carpool_eval.api.prediction_responses import prediction_body
from carpool_eval.api.prediction_validation import validate_prediction_request
from carpool_eval.api.validation import ValidationFailure
from carpool_eval.application.predictions import PredictionService

PREDICTION_STATE_KEY: Final = "prediction_service"
_LOGGABLE_FIELDS: Final = frozenset(
    {"vehicle", "powertrain", "consumption", "value", "unit", "rating_cycle", "route"}
    | {"distance_km", "duration_seconds", "ascent_m", "descent_m", "conditions"}
    | {"outside_temperature_c", "occupant_count"}
)

router = APIRouter()


@router.post("/v1/predictions")
async def predict_consumption(request: Request) -> Response:
    raw = await json_body(request)
    if isinstance(raw, Response):
        return raw
    parsed = validate_prediction_request(raw)
    if isinstance(parsed, ValidationFailure):
        return invalid_response(request, parsed, _LOGGABLE_FIELDS)
    service: PredictionService = getattr(request.app.state, PREDICTION_STATE_KEY)
    return JSONResponse(prediction_body(service.predict(parsed)))
