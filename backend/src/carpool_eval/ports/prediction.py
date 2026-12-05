"""Where the prediction model comes from (ADR-0011)."""

from __future__ import annotations

from typing import Protocol

from carpool_eval.domain.prediction import RouteModel


class RouteModelError(Exception):
    """The model artifact is missing, unreadable or invalid. The message holds no secrets."""


class RouteModelSource(Protocol):
    def load(self) -> RouteModel:
        """Raises ``RouteModelError``."""
        ...
