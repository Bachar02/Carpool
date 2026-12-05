"""Reads the versioned model artifact of ADR-0011 (``route-model-v1.json``).

Strict about everything it uses: anything missing or out of order rejects the whole file, and
nothing is repaired. Keys it does not use are ignored.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from datetime import date
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import Any, Final

from carpool_eval.domain.prediction import (
    SUPPORTED_POWERTRAINS,
    Dataset,
    Evaluation,
    Interval,
    Maturity,
    ModelKind,
    Powertrain,
    PowertrainModel,
    RouteModel,
    TemperaturePoint,
)
from carpool_eval.ports.prediction import RouteModelError

MAX_ARTIFACT_BYTES: Final = 1024 * 1024
MAX_NUMBER_LENGTH: Final = 64
_NUMBER: Final = re.compile(r"-?[0-9]+(\.[0-9]+)?")
_MODEL_ID: Final = re.compile(r"[a-z0-9_.-]+")


def _object(value: object, name: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(name)  # noqa: TRY004 - one rejection type
    return value


def _text(item: Mapping[str, Any], name: str) -> str:
    value = item.get(name)
    if not isinstance(value, str) or not value:
        raise ValueError(name)
    return value


def _number_text(item: Mapping[str, Any], name: str) -> str:
    value = _text(item, name)
    if len(value) > MAX_NUMBER_LENGTH or _NUMBER.fullmatch(value) is None:
        raise ValueError(name)
    return value


def _number(item: Mapping[str, Any], name: str) -> Fraction:
    return Fraction(_number_text(item, name))


def _count(item: Mapping[str, Any], name: str) -> int:
    value = item.get(name)
    if type(value) is not int or value < 0:
        raise ValueError(name)
    return value


def _rows(item: Mapping[str, Any], name: str) -> list[Mapping[str, Any]]:
    value = item.get(name)
    if not isinstance(value, list):
        raise ValueError(name)  # noqa: TRY004 - one rejection type
    return [_object(row, name) for row in value]


def _ascending(values: list[Fraction], name: str) -> None:
    if any(after <= before for before, after in pairwise(values)):
        raise ValueError(name)


def _powertrain(item: Mapping[str, Any]) -> PowertrainModel:
    a, b, c = (_number(item, name) for name in ("a", "b", "c"))
    if min(a, b, c) < 0 or a + b + c == 0:
        raise ValueError("a, b, c")
    low, high = _number(item, "speed_min_kmh"), _number(item, "speed_max_kmh")
    if not 0 < low <= high:
        raise ValueError("speed range")
    distance_max = _number(item, "distance_max_km")
    if distance_max <= 0:
        raise ValueError("distance_max_km")

    temperature = tuple(
        TemperaturePoint(_number(row, "celsius"), _number(row, "factor"))
        for row in _rows(item, "temperature")
    )
    if not temperature or any(point.factor <= 0 for point in temperature):
        raise ValueError("temperature")
    _ascending([point.celsius for point in temperature], "temperature order")

    intervals = tuple(
        Interval(
            _number(row, "min_distance_km"), _number(row, "low_ratio"), _number(row, "high_ratio")
        )
        for row in _rows(item, "intervals")
    )
    if intervals and intervals[0].min_distance_km != 0:
        raise ValueError("intervals must start at 0")
    if any(not 0 <= row.low_ratio <= row.high_ratio for row in intervals):
        raise ValueError("interval ratios")
    _ascending([row.min_distance_km for row in intervals], "interval order")

    coverage = _count(item, "interval_coverage_percent")
    if not 0 < coverage <= 100:
        raise ValueError("interval_coverage_percent")
    evaluation = _object(item.get("evaluation"), "evaluation")
    return PowertrainModel(
        a=a,
        b=b,
        c=c,
        speed_min_kmh=low,
        speed_max_kmh=high,
        distance_max_km=distance_max,
        temperature=temperature,
        interval_coverage_percent=coverage,
        intervals=intervals,
        evaluation=Evaluation(
            _number_text(evaluation, "route_blind_mape_percent"),
            _number_text(evaluation, "model_mape_percent"),
            _count(evaluation, "held_out_trips"),
            _count(evaluation, "held_out_vehicles"),
        ),
    )


def _model(document: Mapping[str, Any]) -> RouteModel:
    if type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        raise ValueError("schema_version")
    model_id = _text(document, "model_id")
    if _MODEL_ID.fullmatch(model_id) is None:
        raise ValueError("model_id")
    _number(document, "reference_temperature_c")
    dataset = _object(document.get("dataset"), "dataset")
    date.fromisoformat(_text(dataset, "retrieved_on"))
    powertrains: dict[Powertrain, PowertrainModel] = {}
    for name, item in _object(document.get("powertrains"), "powertrains").items():
        if name not in SUPPORTED_POWERTRAINS:
            raise ValueError("unsupported powertrain")
        powertrains[Powertrain(name)] = _powertrain(_object(item, name))
    return RouteModel(
        model_id=model_id,
        version=_text(document, "version"),
        kind=ModelKind(_text(document, "kind")),
        maturity=Maturity(_text(document, "maturity")),
        dataset=Dataset(_text(dataset, "name"), _text(dataset, "url"), _text(dataset, "licence")),
        powertrains=powertrains,
    )


class JsonRouteModel:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> RouteModel:
        name = self._path.name
        try:
            with self._path.open("rb") as handle:
                data = handle.read(MAX_ARTIFACT_BYTES + 1)
        except OSError as exc:
            raise RouteModelError(f"{name} cannot be read ({type(exc).__name__}).") from None
        if len(data) > MAX_ARTIFACT_BYTES:
            raise RouteModelError(f"{name} is larger than {MAX_ARTIFACT_BYTES} bytes.")
        try:
            return _model(_object(json.loads(data.decode("utf-8")), "document"))
        except (ValueError, RecursionError) as exc:
            detail = type(exc).__name__ if isinstance(exc, UnicodeError) else str(exc)
            raise RouteModelError(f"{name} is invalid ({detail[:200]}).") from None
