"""Strict validation of ``POST /v1/predictions`` (``contracts/predictions.openapi.yaml``).

Same conventions as the other endpoints: no coercion, no unknown fields, no ``null``, at most
one error per pointer, values never echoed.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import StrEnum
from fractions import Fraction
from typing import Final

from carpool_eval.api.lookup_validation import ErrorCollector
from carpool_eval.api.validation import ValidationFailure
from carpool_eval.domain.limits import MAX_DISTANCE_KM
from carpool_eval.domain.numbers import is_decimal_string, parse_decimal
from carpool_eval.domain.prediction import (
    SUPPORTED_POWERTRAINS,
    Powertrain,
    PredictionInput,
    RatingCycle,
)
from carpool_eval.domain.units import ConsumptionUnit, EnergyType
from carpool_eval.domain.validation import ValidationCode as Code
from carpool_eval.domain.validation import check_consumption_unit, check_consumption_value

MAX_DURATION_SECONDS: Final = 10_000_000
MAX_ELEVATION_M: Final = Fraction(100_000)
MIN_TEMPERATURE_C: Final = Fraction(-50)
MAX_TEMPERATURE_C: Final = Fraction(60)
MAX_PREDICTION_OCCUPANTS: Final = 8
_TEMPERATURE: Final = re.compile(r"-?(0|[1-9][0-9]?)(\.[0-9])?")

type _Vehicle = tuple[Powertrain, Fraction, ConsumptionUnit, RatingCycle]
type _Route = tuple[Fraction, int, Fraction | None, Fraction | None]


def _object(
    raw: Mapping[str, object],
    allowed: tuple[str, ...],
    errors: ErrorCollector,
    *path: str,
) -> Mapping[str, object] | None:
    """The object member at ``path``, which must be present."""
    name = path[-1]
    if name not in raw:
        errors.add(Code.REQUIRED, *path)
        return None
    value = raw[name]
    if not isinstance(value, dict):
        errors.add(Code.INVALID_TYPE, *path)
        return None
    errors.unknown(value, allowed, *path)
    return value


def _string(raw: Mapping[str, object], errors: ErrorCollector, *path: str) -> str | None:
    name = path[-1]
    if name not in raw:
        errors.add(Code.REQUIRED, *path)
        return None
    value = raw[name]
    if not isinstance(value, str):
        errors.add(Code.INVALID_TYPE, *path)
        return None
    return value


def _enum[E: StrEnum](
    raw: Mapping[str, object], enum_type: type[E], errors: ErrorCollector, *path: str
) -> E | None:
    value = _string(raw, errors, *path)
    if value is None:
        return None
    if value not in {member.value for member in enum_type}:
        errors.add(Code.UNSUPPORTED_VALUE, *path)
        return None
    return enum_type(value)


def _decimal(raw: Mapping[str, object], errors: ErrorCollector, *path: str) -> Fraction | None:
    value = _string(raw, errors, *path)
    if value is None:
        return None
    if not is_decimal_string(value):
        errors.add(Code.INVALID_DECIMAL, *path)
        return None
    return parse_decimal(value)


def _integer(
    raw: Mapping[str, object], maximum: int, errors: ErrorCollector, *path: str
) -> int | None:
    """An integer from 1 to ``maximum``."""
    name = path[-1]
    if name not in raw:
        errors.add(Code.REQUIRED, *path)
        return None
    value = raw[name]
    if type(value) is not int:
        errors.add(Code.INVALID_TYPE, *path)
        return None
    if not 1 <= value <= maximum:
        errors.add(Code.VALUE_OUT_OF_RANGE, *path)
        return None
    return value


def _vehicle(raw: Mapping[str, object], errors: ErrorCollector) -> _Vehicle | None:
    vehicle = _object(raw, ("powertrain", "consumption", "rating_cycle"), errors, "vehicle")
    if vehicle is None:
        return None
    powertrain = _enum(vehicle, Powertrain, errors, "vehicle", "powertrain")
    cycle = _enum(vehicle, RatingCycle, errors, "vehicle", "rating_cycle")
    where = ("vehicle", "consumption")
    consumption = _object(vehicle, ("value", "unit"), errors, *where)
    if consumption is None:
        return None
    value = _decimal(consumption, errors, *where, "value")
    unit = _enum(consumption, ConsumptionUnit, errors, *where, "unit")
    if value is not None and value <= 0:
        errors.add(Code.VALUE_OUT_OF_RANGE, *where, "value")
    elif powertrain in SUPPORTED_POWERTRAINS and unit is not None:
        # Both supported powertrains burn petrol: the liquid units and hard limits apply.
        incompatible = check_consumption_unit(EnergyType.GASOLINE, unit)
        if incompatible is not None:
            errors.add(incompatible, *where, "unit")
        elif value is not None:
            out_of_range = check_consumption_value(value, unit, EnergyType.GASOLINE)
            if out_of_range is not None:
                errors.add(out_of_range, *where, "value")
    if powertrain is None or value is None or unit is None or cycle is None:
        return None
    return powertrain, value, unit, cycle


def _route(raw: Mapping[str, object], errors: ErrorCollector) -> _Route | None:
    allowed = ("distance_km", "duration_seconds", "ascent_m", "descent_m")
    route = _object(raw, allowed, errors, "route")
    if route is None:
        return None
    distance = _decimal(route, errors, "route", "distance_km")
    if distance is not None and not 0 < distance <= MAX_DISTANCE_KM:
        errors.add(Code.VALUE_OUT_OF_RANGE, "route", "distance_km")
    duration = _integer(route, MAX_DURATION_SECONDS, errors, "route", "duration_seconds")
    ascent = descent = None
    if "ascent_m" in route or "descent_m" in route:  # only together
        ascent = _elevation(route, errors, "ascent_m")
        descent = _elevation(route, errors, "descent_m")
    if distance is None or duration is None:
        return None
    return distance, duration, ascent, descent


def _elevation(route: Mapping[str, object], errors: ErrorCollector, name: str) -> Fraction | None:
    height = _decimal(route, errors, "route", name)
    if height is not None and height > MAX_ELEVATION_M:
        errors.add(Code.VALUE_OUT_OF_RANGE, "route", name)
    return height


def _temperature(raw: Mapping[str, object], errors: ErrorCollector) -> Fraction | None:
    if "conditions" not in raw:
        return None
    conditions = _object(raw, ("outside_temperature_c",), errors, "conditions")
    if conditions is None or "outside_temperature_c" not in conditions:
        return None
    path = ("conditions", "outside_temperature_c")
    text = _string(conditions, errors, *path)
    if text is None:
        return None
    if _TEMPERATURE.fullmatch(text) is None:
        errors.add(Code.INVALID_DECIMAL, *path)
        return None
    value = Fraction(text)
    if not MIN_TEMPERATURE_C <= value <= MAX_TEMPERATURE_C:
        errors.add(Code.VALUE_OUT_OF_RANGE, *path)
    return value


def validate_prediction_request(
    raw: Mapping[str, object],
) -> PredictionInput | ValidationFailure:
    errors = ErrorCollector()
    errors.unknown(raw, ("vehicle", "route", "conditions", "occupant_count"))
    vehicle = _vehicle(raw, errors)
    route = _route(raw, errors)
    temperature = _temperature(raw, errors)
    occupants = None
    if "occupant_count" in raw:
        occupants = _integer(raw, MAX_PREDICTION_OCCUPANTS, errors, "occupant_count")
    if errors or vehicle is None or route is None:
        return errors.failure()
    powertrain, value, unit, cycle = vehicle
    distance, duration, ascent, descent = route
    return PredictionInput(
        powertrain=powertrain,
        consumption_value=value,
        consumption_unit=unit,
        rating_cycle=cycle,
        distance_km=distance,
        duration_seconds=duration,
        ascent_m=ascent,
        descent_m=descent,
        temperature_c=temperature,
        occupant_count=occupants,
    )
