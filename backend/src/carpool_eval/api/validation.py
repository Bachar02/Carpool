"""Three-phase request validation (calculation-spec §5.4).

1. Structural (phase 1): the strict Pydantic models, plus the rules they cannot locate at the
   right pointer (``too_many_items`` before item validation; provider fields on sources).
2. Field semantics (phase 2): ranges, decimal places and dates, run only on fields that
   passed phase 1 and whose dependencies passed phase 1.
3. Cross-field (phase 3): only when phases 1–2 produced no error.

At most one error per JSON pointer (the first rule in phase order); all fields are reported.
Error values are never echoed.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import Final

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from carpool_eval.api.models import CURRENCIES_CONTEXT_KEY, EvaluationRequest
from carpool_eval.domain import validation as rules
from carpool_eval.domain.currency_table import CurrencyTable
from carpool_eval.domain.inputs import (
    AdvertisedPriceInput,
    ConsumptionInput,
    DecimalValue,
    DistanceInput,
    EnergyPriceInput,
    EvaluationInput,
    ExpenseInput,
    ExpenseKind,
    OccupancyInput,
    OfficialRatingInput,
)
from carpool_eval.domain.limits import MAX_ADDITIONAL_EXPENSES, ConsumptionBasis
from carpool_eval.domain.numbers import is_decimal_string, parse_decimal
from carpool_eval.domain.real_world import OfficialCycle, RatingPhase, SpeedBand
from carpool_eval.domain.sharing import CostSharingMethod
from carpool_eval.domain.units import (
    ConsumptionUnit,
    DistanceUnit,
    EnergyType,
    EnergyUnit,
    distance_to_km,
)
from carpool_eval.domain.validation import ValidationCode

Code = ValidationCode
JsonPath = tuple[str | int, ...]

_PYDANTIC_TYPE_TO_CODE: Final = {
    "extra_forbidden": Code.UNKNOWN_FIELD,
    "missing": Code.REQUIRED,
    "literal_error": Code.UNSUPPORTED_VALUE,
    # Raised only for enum (Literal) fields given a string with a lone surrogate: the string
    # is simply not one of the values (review Q-98).
    "string_unicode": Code.UNSUPPORTED_VALUE,
    "invalid_decimal": Code.INVALID_DECIMAL,
    "unknown_currency": Code.UNKNOWN_CURRENCY,
    "invalid_type": Code.INVALID_TYPE,
}
"""Pydantic error types with a specific code; every other type (``string_type``, ``int_type``,
``model_type``, ``list_type``…) is a type mismatch and maps to ``invalid_type``."""

EXPENSES_KEY: Final = "additional_expenses"
PROFILE_PATH: Final = ("trip", "speed_profile")
RATING_PATH: Final = ("vehicle", "official_rating")


@dataclass(frozen=True, slots=True)
class FieldError:
    pointer: str
    code: ValidationCode


@dataclass(frozen=True, slots=True)
class ValidationFailure:
    errors: tuple[FieldError, ...]


def json_pointer(path: Iterable[str | int]) -> str:
    """RFC 6901 pointer for a path of keys and indexes."""
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in path)


class _ErrorSet:
    """Keeps the highest-precedence error per pointer."""

    def __init__(self) -> None:
        self._by_pointer: dict[str, ValidationCode] = {}

    def add(self, path: JsonPath, code: ValidationCode) -> None:
        pointer = json_pointer(path)
        current = self._by_pointer.get(pointer)
        if current is None or code.precedence < current.precedence:
            self._by_pointer[pointer] = code

    def has(self, path: JsonPath) -> bool:
        return json_pointer(path) in self._by_pointer

    def has_at_or_above(self, path: JsonPath) -> bool:
        """An error at ``path`` or at any ancestor of it."""
        return any(self.has(path[:length]) for length in range(1, len(path) + 1))

    def __bool__(self) -> bool:
        return bool(self._by_pointer)

    def to_tuple(self) -> tuple[FieldError, ...]:
        return tuple(FieldError(p, c) for p, c in sorted(self._by_pointer.items()))


# ---------------------------------------------------------------- raw access helpers


def _get(raw: object, path: JsonPath) -> object | None:
    """Value at ``path`` through objects and arrays, or ``None`` when not navigable."""
    current = raw
    for part in path:
        if isinstance(part, int) and isinstance(current, list) and 0 <= part < len(current):  # noqa: SIM114
            current = current[part]
        elif isinstance(part, str) and isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


class _Phase2:
    """Phase 2 accessors: a value counts as valid only if phase 1 reported nothing for it."""

    def __init__(self, raw: Mapping[str, object], errors: _ErrorSet) -> None:
        self._raw = raw
        self._errors = errors

    def string(self, path: JsonPath) -> str | None:
        value = _get(self._raw, path)
        if not isinstance(value, str) or self._errors.has_at_or_above(path):
            return None
        return value

    def decimal(self, path: JsonPath) -> tuple[str, Fraction] | None:
        text = self.string(path)
        if text is None or not is_decimal_string(text):
            return None
        return text, parse_decimal(text)

    def enum[E: (DistanceUnit, ConsumptionUnit, EnergyUnit, EnergyType)](
        self, path: JsonPath, enum_type: type[E]
    ) -> E | None:
        text = self.string(path)
        if text is None or text not in {member.value for member in enum_type}:
            return None
        return enum_type(text)

    def integer(self, path: JsonPath) -> int | None:
        value = _get(self._raw, path)
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        return None if self._errors.has_at_or_above(path) else value


# ---------------------------------------------------------------- phase 1 supplements

_SOURCE_PATHS: Final[tuple[JsonPath, ...]] = (
    ("trip", "distance", "source"),
    ("vehicle", "consumption", "source"),
    ("energy_price", "source"),
)
_PROVIDER_FIELDS: Final = ("provider_id", "retrieved_at")


def _check_source(raw: object, path: JsonPath, errors: _ErrorSet) -> None:
    source = _get(raw, path)
    if not isinstance(source, dict):
        return
    kind = source.get("kind")
    for field in _PROVIDER_FIELDS:
        field_path = (*path, field)
        if kind == "user_entered" and field in source:
            errors.add(field_path, Code.UNKNOWN_FIELD)
        elif kind == "provider" and field not in source:
            errors.add(field_path, Code.REQUIRED)


def _expense_count(raw: Mapping[str, object]) -> int:
    expenses = raw.get(EXPENSES_KEY)
    return len(expenses) if isinstance(expenses, list) else 0


def _check_speed_profile_items(raw: Mapping[str, object], errors: _ErrorSet) -> bool:
    """Structural rules Pydantic cannot place: too many rows, and a band given twice. Returns
    True when there are too many rows (they are then not validated)."""
    profile = _get(raw, PROFILE_PATH)
    if not isinstance(profile, list):
        return False
    if len(profile) > len(SpeedBand):
        errors.add(PROFILE_PATH, Code.TOO_MANY_ITEMS)
        return True
    seen: set[object] = set()
    for index in range(len(profile)):
        band = _get(raw, (*PROFILE_PATH, index, "speed_band"))
        if isinstance(band, str) and band in seen:
            errors.add((*PROFILE_PATH, index, "speed_band"), Code.UNSUPPORTED_VALUE)
        elif isinstance(band, str):
            seen.add(band)
    return False


def _map_pydantic_error(error: ErrorDetails) -> tuple[JsonPath, ValidationCode]:
    path: JsonPath = tuple(error["loc"])
    code = _PYDANTIC_TYPE_TO_CODE.get(error["type"], Code.INVALID_TYPE)
    if code is Code.UNSUPPORTED_VALUE and not isinstance(error.get("input"), str):
        code = Code.INVALID_TYPE  # a non-string where an enum string is expected
    return path, code


def _phase_one(
    raw: Mapping[str, object], currencies: CurrencyTable, errors: _ErrorSet
) -> EvaluationRequest | None:
    payload = dict(raw)
    too_many = _expense_count(raw) > MAX_ADDITIONAL_EXPENSES
    if too_many:
        errors.add((EXPENSES_KEY,), Code.TOO_MANY_ITEMS)
        payload[EXPENSES_KEY] = []  # §5.4: items are not validated after too_many_items

    if _check_speed_profile_items(raw, errors):
        trip = raw["trip"]
        assert isinstance(trip, dict)  # noqa: S101 - narrowed by _check_speed_profile_items
        payload["trip"] = {**trip, "speed_profile": []}

    model: EvaluationRequest | None = None
    try:
        model = EvaluationRequest.model_validate(
            payload, context={CURRENCIES_CONTEXT_KEY: currencies}
        )
    except ValidationError as exc:
        for detail in exc.errors(include_url=False, include_context=False):
            errors.add(*_map_pydantic_error(detail))

    source_paths: list[JsonPath] = list(_SOURCE_PATHS)
    if not too_many:
        source_paths += [(EXPENSES_KEY, index, "source") for index in range(_expense_count(raw))]
    for path in source_paths:
        _check_source(raw, path, errors)
    return None if errors else model


# ---------------------------------------------------------------- phase 2


def _check_money(
    access: _Phase2,
    errors: _ErrorSet,
    base: JsonPath,
    currencies: CurrencyTable,
    check_range: rules.RangeCheck,
) -> None:
    amount = access.decimal((*base, "amount"))
    if amount is None:
        return
    text, value = amount
    range_code = check_range(value)
    if range_code is not None:
        errors.add((*base, "amount"), range_code)
        return
    currency = access.string((*base, "currency"))
    if currency is None or currency not in currencies:
        return  # dependency failed phase 1: the decimal-places check is skipped (X19)
    places_code = rules.check_money_decimal_places(text, currencies.minor_units(currency))
    if places_code is not None:
        errors.add((*base, "amount"), places_code)


def _phase_two(
    raw: Mapping[str, object],
    currencies: CurrencyTable,
    evaluation_date: date,
    errors: _ErrorSet,
) -> None:
    access = _Phase2(raw, errors)

    distance = access.decimal(("trip", "distance", "value"))
    distance_unit = access.enum(("trip", "distance", "unit"), DistanceUnit)
    if distance is not None and distance_unit is not None:
        code = rules.check_distance(distance[1], distance_unit)
        if code is not None:
            errors.add(("trip", "distance", "value"), code)

    price = access.decimal(("energy_price", "amount"))
    if price is not None:
        code = rules.check_energy_price_amount(price[1])
        if code is not None:
            errors.add(("energy_price", "amount"), code)

    observed_on = access.string(("energy_price", "observed_on"))
    if observed_on is not None:
        code = rules.check_observed_on(date.fromisoformat(observed_on), evaluation_date)
        if code is not None:
            errors.add(("energy_price", "observed_on"), code)

    occupant_count = access.integer(("occupancy", "occupant_count"))
    if occupant_count is not None:
        code = rules.check_occupant_count(occupant_count)
        if code is not None:
            errors.add(("occupancy", "occupant_count"), code)

    if not errors.has((EXPENSES_KEY,)):
        for index in range(_expense_count(raw)):
            _check_money(
                access, errors, (EXPENSES_KEY, index), currencies, rules.check_expense_amount
            )
    _check_money(access, errors, ("advertised_price",), currencies, rules.check_advertised_amount)


# ---------------------------------------------------------------- phase 3 and mapping


def _to_domain(model: EvaluationRequest) -> EvaluationInput:
    price = model.energy_price
    advertised = model.advertised_price
    rating = model.vehicle.official_rating
    profile = model.trip.speed_profile
    return EvaluationInput(
        distance=DistanceInput(
            DecimalValue.parse(model.trip.distance.value), DistanceUnit(model.trip.distance.unit)
        ),
        energy_type=EnergyType(model.vehicle.energy_type),
        consumption=ConsumptionInput(
            DecimalValue.parse(model.vehicle.consumption.value),
            ConsumptionUnit(model.vehicle.consumption.unit),
            ConsumptionBasis(model.vehicle.consumption_basis),
        ),
        energy_price=EnergyPriceInput(
            amount=DecimalValue.parse(price.amount),
            currency=price.currency,
            per_unit=EnergyUnit(price.per_unit),
            observed_on=None
            if price.observed_on is None
            else date.fromisoformat(price.observed_on),
        ),
        additional_expenses=tuple(
            ExpenseInput(ExpenseKind(item.kind), DecimalValue.parse(item.amount), item.currency)
            for item in model.additional_expenses
        ),
        occupancy=OccupancyInput(
            model.occupancy.occupant_count, CostSharingMethod(model.occupancy.cost_sharing_method)
        ),
        advertised_price=None
        if advertised is None
        else AdvertisedPriceInput(DecimalValue.parse(advertised.amount), advertised.currency),
        official_rating=None
        if rating is None
        else OfficialRatingInput(
            OfficialCycle(rating.cycle),
            None
            if rating.phases is None
            else {
                phase: DecimalValue.parse(getattr(rating.phases, phase.value))
                for phase in RatingPhase
            },
        ),
        speed_profile=None
        if profile is None
        else {SpeedBand(row.speed_band): DecimalValue.parse(row.distance_km) for row in profile},
        has_toll=model.trip.has_toll,
    )


def _check_rating(evaluation: EvaluationInput, errors: _ErrorSet, *, unit_ok: bool) -> None:
    rating = evaluation.official_rating
    if rating is None:
        return
    basis_code = rules.check_rating_basis(evaluation.consumption.basis)
    if basis_code is not None:
        errors.add(RATING_PATH, basis_code)
        return
    if rating.phases is None:
        return
    cycle_code = rules.check_phases_cycle(rating.cycle)
    if cycle_code is not None:
        errors.add((*RATING_PATH, "phases"), cycle_code)
        return
    for phase, figure in rating.phases.items():
        if not unit_ok:
            break
        code = rules.check_consumption_value(
            figure.value, evaluation.consumption.unit, evaluation.energy_type
        )
        if code is not None:
            errors.add((*RATING_PATH, "phases", phase.value), code)


def _phase_three(evaluation: EvaluationInput, errors: _ErrorSet) -> None:
    energy_type = evaluation.energy_type
    consumption = evaluation.consumption
    unit_code = rules.check_consumption_unit(energy_type, consumption.unit)
    if unit_code is not None:
        errors.add(("vehicle", "consumption", "unit"), unit_code)
    price_code = rules.check_price_unit(energy_type, evaluation.energy_price.per_unit)
    if price_code is not None:
        errors.add(("energy_price", "per_unit"), price_code)
    if unit_code is None:
        value_code = rules.check_consumption_value(
            consumption.value.value, consumption.unit, energy_type
        )
        if value_code is not None:
            errors.add(("vehicle", "consumption", "value"), value_code)
    _check_rating(evaluation, errors, unit_ok=unit_code is None)
    if evaluation.speed_profile is not None:
        profile_code = rules.check_speed_profile(
            {band: km.value for band, km in evaluation.speed_profile.items()},
            distance_to_km(evaluation.distance.value.value, evaluation.distance.unit),
        )
        if profile_code is not None:
            errors.add(PROFILE_PATH, profile_code)
    for index, expense in enumerate(evaluation.additional_expenses):
        currency_code = rules.check_expense_currency(
            expense.currency, evaluation.energy_price.currency
        )
        if currency_code is not None:
            errors.add((EXPENSES_KEY, index, "currency"), currency_code)


def validate_evaluation_request(
    raw: Mapping[str, object], *, currencies: CurrencyTable, evaluation_date: date
) -> tuple[EvaluationRequest, EvaluationInput] | ValidationFailure:
    """Validate a parsed JSON object. Returns the accepted request and its domain input, or
    every field error (calculation-spec §5.4)."""
    errors = _ErrorSet()
    model = _phase_one(raw, currencies, errors)
    _phase_two(raw, currencies, evaluation_date, errors)
    if errors or model is None:
        return ValidationFailure(errors.to_tuple())
    evaluation = _to_domain(model)
    _phase_three(evaluation, errors)
    if errors:
        return ValidationFailure(errors.to_tuple())
    return model, evaluation


def error_codes(failure: ValidationFailure) -> Sequence[tuple[str, str]]:
    """``(pointer, code)`` pairs, e.g. for logging (never values)."""
    return [(error.pointer, error.code.value) for error in failure.errors]
