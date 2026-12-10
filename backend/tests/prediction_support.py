"""A synthetic (MOCK) model artifact with round numbers, so results can be computed by hand.

``f(v) = 465/v + 10``: f(46.5) = 20 and f(93) = 15, so a WLTP rating at 93 km/h has factor 0.75.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

_POWERTRAIN: dict[str, Any] = {
    "a": "465",
    "b": "10",
    "c": "0",
    "speed_min_kmh": "20",
    "speed_max_kmh": "93",
    "distance_max_km": "100",
    "temperature": [
        {"celsius": "-10", "factor": "1.20"},
        {"celsius": "0", "factor": "1.10"},
        {"celsius": "20", "factor": "1.00"},
        {"celsius": "30", "factor": "1.05"},
    ],
    "interval_coverage_percent": 80,
    "intervals": [
        {"min_distance_km": "0", "low_ratio": "0.8", "high_ratio": "1.25"},
        {"min_distance_km": "50", "low_ratio": "0.9", "high_ratio": "1.1"},
    ],
    "evaluation": {
        "route_blind_mape_percent": "20.5",
        "model_mape_percent": "15.0",
        "held_out_trips": 1000,
        "held_out_vehicles": 40,
    },
}


def artifact() -> dict[str, Any]:
    """A fresh, mutable copy."""
    return copy.deepcopy(
        {
            "schema_version": 1,
            "model_id": "mock_speed_curve",
            "version": "0.0.1",
            "kind": "physics_informed_regression",
            "maturity": "experimental",
            "dataset": {
                "name": "MOCK",
                "url": "https://example.test/",
                "licence": "MOCK",
                "retrieved_on": "2026-12-04",
            },
            "reference_temperature_c": "20",
            "powertrains": {"petrol": _POWERTRAIN, "hybrid": _POWERTRAIN},
        }
    )


def write_artifact(directory: Path, document: object) -> Path:
    path = directory / "route-model-v1.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path
