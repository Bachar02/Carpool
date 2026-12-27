"""Pure validation rules for phases 2 and 3 (calculation-spec §5.1, §5.4).

Each check returns ``None`` when the value is acceptable or the ``ValidationCode`` to report.
The API validator decides *whether* a check runs (phase order, skipped dependencies) and at
which JSON pointer the code is reported. Limits come only from ``limits.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from enum import StrEnum
from fractions import Fraction

from carpool_eval.domain.explanations import is_price_date_in_future
from carpool_eval.domain.limits import (
    HARD_CONSUMPTION_RANGE,
    MAX_ADVERTISED_PRICE,
    MAX_DISTANCE_KM,
    MAX_ENERGY_PRICE,
    MAX_EXPENSE_AMOUNT,
    OCCUPANT_COUNT_MAX,
    OCCUPANT_COUNT_MIN,
    ConsumptionBasis,
)
from carpool_eval.domain.numbers import significant_decimal_places
from carpool_eval.domain.real_world import OfficialCycle, SpeedBand, profile_matches_distance
from carpool_eval.domain.units import (
    ConsumptionUnit,
    DistanceUnit,
    EnergyType,
    EnergyUnit,
    consumption_to_canonical,
    consumption_unit_compatible,
    distance_to_km,
    price_unit_compatible,
)


class ValidationCode(StrEnum):
    """Error codes of ``Problem.errors[].code``, in phase-precedence order (§5.4)."""

    # phase 1 — structural
    UNKNOWN_FIELD = "unknown_field"
    REQUIRED = "required"
    INVALID_TYPE = "invalid_type"
    UNSUPPORTED_VALUE = "unsupported_value"
    TOO_MANY_ITEMS = "too_many_items"
    INVALID_DECIMAL = "invalid_decimal"
    UNKNOWN_CURRENCY = "unknown_currency"
    # phase 2 — field semantics
    VALUE_OUT_OF_RANGE = "value_out_of_range"
    TOO_MANY_DECIMAL_PLACES = "too_many_decimal_places"
    DATE_IN_FUTURE = "date_in_future"
    # phase 3 — cross-field
    UNIT_INCOMPATIBLE_WITH_ENERGY_TYPE = "unit_incompatible_with_energy_type"
    CURRENCY_MISMATCH = "currency_mismatch"

    @property
    def precedence(self) -> int:
        """Lower runs first. At most one error per pointer: the lowest precedence wins."""
        return _PRECEDENCE[self]


_PRECEDENCE = {code: index for index, code in enumerate(ValidationCode)}

_OUT_OF_RANGE = ValidationCode.VALUE_OUT_OF_RANGE

type RangeCheck = Callable[[Fraction], ValidationCode | None]
"""A phase-2 range rule on an exact amount."""


def _within(value: Fraction, maximum: Fraction) -> ValidationCode | None:
    """``0 ≤ value ≤ maximum``; contract decimals are never negative."""
    return None if 0 <= value <= maximum else _OUT_OF_RANGE


# ---------------------------------------------------------------- phase 2


def check_distance(value: Fraction, unit: DistanceUnit) -> ValidationCode | None:
    """L1: 0 < distance ≤ 20 000 km after conversion (zero rejected, D10)."""
    km = distance_to_km(value, unit)
    return None if 0 < km <= MAX_DISTANCE_KM else _OUT_OF_RANGE


def check_energy_price_amount(value: Fraction) -> ValidationCode | None:
    """L6."""
    return _within(value, MAX_ENERGY_PRICE)


def check_expense_amount(value: Fraction) -> ValidationCode | None:
    """L7."""
    return _within(value, MAX_EXPENSE_AMOUNT)


def check_advertised_amount(value: Fraction) -> ValidationCode | None:
    """L9."""
    return _within(value, MAX_ADVERTISED_PRICE)


def check_money_decimal_places(text: str, minor_units: int) -> ValidationCode | None:
    """L14: significant decimals (trailing zeros ignored) ≤ the currency's minor units."""
    if significant_decimal_places(text) > minor_units:
        return ValidationCode.TOO_MANY_DECIMAL_PLACES
    return None


def check_occupant_count(occupant_count: int) -> ValidationCode | None:
    """L10: 2–8 including the driver."""
    return None if OCCUPANT_COUNT_MIN <= occupant_count <= OCCUPANT_COUNT_MAX else _OUT_OF_RANGE


def check_observed_on(observed_on: date, evaluation_date: date) -> ValidationCode | None:
    """L12: observed_on ≤ evaluation date (UTC) + 1 day."""
    if is_price_date_in_future(observed_on, evaluation_date):
        return ValidationCode.DATE_IN_FUTURE
    return None


# ---------------------------------------------------------------- phase 3


def check_consumption_unit(energy_type: EnergyType, unit: ConsumptionUnit) -> ValidationCode | None:
    if consumption_unit_compatible(energy_type, unit):
        return None
    return ValidationCode.UNIT_INCOMPATIBLE_WITH_ENERGY_TYPE


def check_price_unit(energy_type: EnergyType, unit: EnergyUnit) -> ValidationCode | None:
    if price_unit_compatible(energy_type, unit):
        return None
    return ValidationCode.UNIT_INCOMPATIBLE_WITH_ENERGY_TYPE


def check_consumption_value(
    value: Fraction, unit: ConsumptionUnit, energy_type: EnergyType
) -> ValidationCode | None:
    """L2/L4 after conversion. Requires a compatible unit. Zero is out of range in every unit
    (in inverse units it would otherwise be a division by zero)."""
    if value <= 0:
        return _OUT_OF_RANGE
    canonical = consumption_to_canonical(value, unit)
    return (
        None if HARD_CONSUMPTION_RANGE[energy_type.carrier].contains(canonical) else _OUT_OF_RANGE
    )


def check_rating_basis(basis: ConsumptionBasis) -> ValidationCode | None:
    """A test cycle describes an official rating only (§5.8)."""
    if basis is ConsumptionBasis.OFFICIAL_RATING:
        return None
    return ValidationCode.UNSUPPORTED_VALUE


def check_phases_cycle(cycle: OfficialCycle) -> ValidationCode | None:
    """Only WLTP publishes these four phases."""
    return None if cycle is OfficialCycle.WLTP else ValidationCode.UNSUPPORTED_VALUE


def check_speed_profile(
    profile: Mapping[SpeedBand, Fraction], distance_km: Fraction
) -> ValidationCode | None:
    """The profile must describe this trip: its total is within 5 % of the distance."""
    return None if profile_matches_distance(profile, distance_km) else _OUT_OF_RANGE


def check_expense_currency(expense_currency: str, price_currency: str) -> ValidationCode | None:
    """Additional expenses must be in the energy-price currency (no conversion in v1)."""
    return None if expense_currency == price_currency else ValidationCode.CURRENCY_MISMATCH
