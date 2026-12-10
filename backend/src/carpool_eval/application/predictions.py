"""Predict consumption for one route with the loaded model, if any (ADR-0011)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from carpool_eval.application.evaluate_offer import Clock
from carpool_eval.domain.prediction import (
    Powertrain,
    Prediction,
    PredictionInput,
    RouteModel,
    UnavailableReason,
    predict,
)


@dataclass(frozen=True, slots=True)
class PredictionOutcome:
    generated_at: datetime
    result: Prediction | UnavailableReason
    model: RouteModel | None
    powertrain: Powertrain


@dataclass(frozen=True, slots=True)
class PredictionService:
    model: RouteModel | None
    clock: Clock

    def predict(self, request: PredictionInput) -> PredictionOutcome:
        return PredictionOutcome(
            self.clock(), predict(request, self.model), self.model, request.powertrain
        )
