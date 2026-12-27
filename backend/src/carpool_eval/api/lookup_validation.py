"""Strict validation of the lookup requests (``contracts/lookups.openapi.yaml``).

Same conventions as the evaluation: no coercion, no unknown fields, no ``null``, at most one
error per pointer, values never echoed. For query strings the pointer is ``/<parameter>``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Final

from carpool_eval.api.validation import FieldError, ValidationFailure, json_pointer
from carpool_eval.domain.units import EnergyType
from carpool_eval.domain.validation import ValidationCode as Code
from carpool_eval.ports.providers import Coordinate, SearchLanguage

_LATITUDE: Final = re.compile(r"-?(0|[1-9][0-9]?)(\.[0-9]{1,7})?")
_LONGITUDE: Final = re.compile(r"-?(0|[1-9][0-9]{0,2})(\.[0-9]{1,7})?")
_COUNTRY: Final = re.compile(r"[A-Z]{2}")
QUERY_MIN_LENGTH: Final = 3
QUERY_MAX_LENGTH: Final = 120
SEARCH_MIN_LENGTH: Final = 2
SEARCH_MAX_LENGTH: Final = 60
MARKET_MAX_LENGTH: Final = 8
VEHICLE_PARAMETERS: Final = (("market", 8), ("make", 60), ("model", 100))


class ErrorCollector:
    """The first error per pointer wins."""

    def __init__(self) -> None:
        self._by_pointer: dict[str, Code] = {}

    def add(self, code: Code, *path: str) -> None:
        self._by_pointer.setdefault(json_pointer(path), code)

    def __bool__(self) -> bool:
        return bool(self._by_pointer)

    def failure(self) -> ValidationFailure:
        return ValidationFailure(
            tuple(FieldError(p, c) for p, c in sorted(self._by_pointer.items()))
        )

    def unknown(self, value: Mapping[str, object], allowed: Sequence[str], *path: str) -> None:
        for name in value:
            if name not in allowed:
                self.add(Code.UNKNOWN_FIELD, *path, name)


def validate_place_search(
    raw: Mapping[str, object],
) -> tuple[str, SearchLanguage, Coordinate | None] | ValidationFailure:
    errors = ErrorCollector()
    errors.unknown(raw, ("query", "language", "near"))
    query = raw.get("query")
    if "query" not in raw:
        errors.add(Code.REQUIRED, "query")
    elif not isinstance(query, str):
        errors.add(Code.INVALID_TYPE, "query")
    elif not QUERY_MIN_LENGTH <= len(query) <= QUERY_MAX_LENGTH:
        errors.add(Code.VALUE_OUT_OF_RANGE, "query")
    elif any("\ud800" <= char <= "\udfff" for char in query):
        errors.add(Code.UNSUPPORTED_VALUE, "query")
    language = raw.get("language", SearchLanguage.DEFAULT.value)
    if not isinstance(language, str):
        errors.add(Code.INVALID_TYPE, "language")
    elif language not in {member.value for member in SearchLanguage}:
        errors.add(Code.UNSUPPORTED_VALUE, "language")
    near = _coordinate(raw, "near", errors) if "near" in raw else None
    if errors or not isinstance(query, str) or not isinstance(language, str):
        return errors.failure()
    return query, SearchLanguage(language), near


def _coordinate(raw: Mapping[str, object], name: str, errors: ErrorCollector) -> Coordinate | None:
    if name not in raw:
        errors.add(Code.REQUIRED, name)
        return None
    value = raw[name]
    if not isinstance(value, dict):
        errors.add(Code.INVALID_TYPE, name)
        return None
    errors.unknown(value, ("lat", "lon"), name)
    parts: list[str] = []
    for key, pattern, limit in (("lat", _LATITUDE, 90), ("lon", _LONGITUDE, 180)):
        text = value.get(key)
        if key not in value:
            errors.add(Code.REQUIRED, name, key)
        elif not isinstance(text, str):
            errors.add(Code.INVALID_TYPE, name, key)
        elif pattern.fullmatch(text) is None:
            errors.add(Code.INVALID_DECIMAL, name, key)
        elif abs(Fraction(text)) > limit:
            errors.add(Code.VALUE_OUT_OF_RANGE, name, key)
        else:
            parts.append(text)
    return Coordinate(*parts) if len(parts) == 2 else None


def validate_route_request(
    raw: Mapping[str, object],
) -> tuple[Coordinate, Coordinate] | ValidationFailure:
    errors = ErrorCollector()
    errors.unknown(raw, ("origin", "destination"))
    origin = _coordinate(raw, "origin", errors)
    destination = _coordinate(raw, "destination", errors)
    if errors or origin is None or destination is None:
        return errors.failure()
    return origin, destination


def _query_values(
    items: Sequence[tuple[str, str]], allowed: Sequence[str], errors: ErrorCollector
) -> dict[str, str]:
    values: dict[str, str] = {}
    for name, value in items:
        if name not in allowed:
            errors.add(Code.UNKNOWN_FIELD, name)
        elif name in values:
            errors.add(Code.INVALID_TYPE, name)  # a repeated parameter is not a single string
        values[name] = value
    return values


def validate_vehicle_query(
    items: Sequence[tuple[str, str]],
) -> tuple[str, ...] | ValidationFailure:
    """The given path ``(market[, make[, model]])``. A missing parent is ``required``."""
    errors = ErrorCollector()
    values = _query_values(items, [name for name, _ in VEHICLE_PARAMETERS], errors)
    path: list[str] = []
    missing: list[str] = []
    for name, max_length in VEHICLE_PARAMETERS:
        if name not in values:
            missing.append(name)
            continue
        for parent in missing:
            errors.add(Code.REQUIRED, parent)
        missing = []
        if len(values[name]) > max_length:
            errors.add(Code.VALUE_OUT_OF_RANGE, name)
        path.append(values[name])
    return errors.failure() if errors else tuple(path)


def validate_vehicle_search(
    items: Sequence[tuple[str, str]],
) -> tuple[str, str] | ValidationFailure:
    """``(market, q)``. An unknown market is not an error: it has no matches."""
    errors = ErrorCollector()
    values = _query_values(items, ("market", "q"), errors)
    market = values.get("market")
    query = values.get("q")
    if market is None:
        errors.add(Code.REQUIRED, "market")
    elif len(market) > MARKET_MAX_LENGTH:
        errors.add(Code.VALUE_OUT_OF_RANGE, "market")
    if query is None:
        errors.add(Code.REQUIRED, "q")
    elif not SEARCH_MIN_LENGTH <= len(query) <= SEARCH_MAX_LENGTH:
        errors.add(Code.VALUE_OUT_OF_RANGE, "q")
    if errors or market is None or query is None:
        return errors.failure()
    return market, query


def validate_price_query(
    items: Sequence[tuple[str, str]],
) -> tuple[str, EnergyType] | ValidationFailure:
    errors = ErrorCollector()
    values = _query_values(items, ("country", "energy_type"), errors)
    country = values.get("country")
    energy = values.get("energy_type")
    if country is None:
        errors.add(Code.REQUIRED, "country")
    elif _COUNTRY.fullmatch(country) is None:
        errors.add(Code.UNSUPPORTED_VALUE, "country")
    if energy is None:
        errors.add(Code.REQUIRED, "energy_type")
    elif energy not in {member.value for member in EnergyType}:
        errors.add(Code.UNSUPPORTED_VALUE, "energy_type")
    if errors or country is None or energy is None:
        return errors.failure()
    return country, EnergyType(energy)
