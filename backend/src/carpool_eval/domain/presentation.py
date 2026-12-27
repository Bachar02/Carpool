"""Rounding, presented ranges and comparison (calculation-spec §9, §10).

All rounding starts from exact values. Presented ranges use a power-of-ten step chosen from
the size of ``high`` (§9.2). The comparison uses the *presented* contribution range, inclusive
at both ends, so the label always agrees with the displayed numbers (decision D3).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from typing import Final

from carpool_eval.domain.errors import CurrencyMismatchError
from carpool_eval.domain.estimate import ExactRange
from carpool_eval.domain.limits import ClosedRange
from carpool_eval.domain.money import Money
from carpool_eval.domain.numbers import (
    ceil_fraction,
    decade_exponent,
    floor_fraction,
    format_ceil,
    format_fixed,
    format_floor,
    format_scaled_integer,
    scale,
)
from carpool_eval.domain.units import ConsumptionUnit, canonical_to_consumption_unit

QUANTITY_PLACES: Final = 2  # km, L, kWh, consumption (§9.1)
CANONICAL_PRICE_PLACES: Final = 6  # canonical energy price (§9.1)
INPUT_UNIT_BOUND_PLACES: Final = 2  # bounds shown in input units (§5.2, §5.6)
PERCENT_PLACES: Final = 1  # shares, gaps and scale positions (§5.8, §10.4)
SCALE_HEADROOM: Final = Fraction(5, 4)  # the axis ends 25 % beyond the larger value (§10.4)


# ---------------------------------------------------------------- detail values (§9.1)


def format_money_detail(amount: Fraction, minor_units: int) -> str:
    """Money at the currency's minor units, half away from zero, never ``-0``."""
    return format_fixed(amount, minor_units)


def format_quantity(value: Fraction) -> str:
    return format_fixed(value, QUANTITY_PLACES)


def format_canonical_price(value: Fraction) -> str:
    return format_fixed(value, CANONICAL_PRICE_PLACES)


def format_percent(value: Fraction) -> str:
    return format_fixed(value, PERCENT_PLACES)


def format_share(share: Fraction) -> str:
    """A 0-1 share as a percentage."""
    return format_percent(share * 100)


# ---------------------------------------------------------------- presented ranges (§9.2)


@dataclass(frozen=True, slots=True)
class PresentedRange:
    """A presented range as integer multiples of ``10^step_exponent`` in one currency."""

    low_units: int
    point_units: int
    high_units: int
    step_exponent: int
    currency: str

    def _value(self, units: int) -> Fraction:
        return scale(Fraction(units), self.step_exponent)

    @property
    def low(self) -> Fraction:
        return self._value(self.low_units)

    @property
    def high(self) -> Fraction:
        return self._value(self.high_units)

    @property
    def decimal_places(self) -> int:
        return max(0, -self.step_exponent)

    @property
    def point(self) -> Fraction:
        return self._value(self.point_units)

    def _format(self, units: int) -> str:
        if self.step_exponent >= 0:
            return format_scaled_integer(units * 10**self.step_exponent, 0)
        return format_scaled_integer(units, -self.step_exponent)

    def formatted(self) -> tuple[str, str, str, str]:
        """``(low, point, high, step)`` with exactly ``decimal_places`` decimals each."""
        return (
            self._format(self.low_units),
            self._format(self.point_units),
            self._format(self.high_units),
            self._format(1),
        )


def step_exponent(high: Fraction, minor_units: int) -> int:
    """``k`` with step = 10^k: one tenth of the leading power of ten of ``high``, but never
    finer than the currency's minor unit; the minor unit itself when ``high`` is zero."""
    if high == 0:
        return -minor_units
    return max(decade_exponent(high) - 1, -minor_units)


def present_range(exact: ExactRange, minor_units: int) -> PresentedRange:
    if exact.low.amount < 0:
        raise ValueError("presented ranges require non-negative values")
    exponent = step_exponent(exact.high.amount, minor_units)
    low = scale(exact.low.amount, -exponent)
    point = scale(exact.point.amount, -exponent)
    high = scale(exact.high.amount, -exponent)
    return PresentedRange(
        low_units=floor_fraction(low),
        point_units=floor_fraction(point + Fraction(1, 2)),
        high_units=ceil_fraction(high),
        step_exponent=exponent,
        currency=exact.point.currency,
    )


# ---------------------------------------------------------------- comparison (§10)


class ComparisonStatus(StrEnum):
    COMPARED = "compared"
    NOT_COMPARABLE = "not_comparable"
    NOT_REQUESTED = "not_requested"


class ComparisonPosition(StrEnum):
    BELOW_RANGE = "below_range"
    WITHIN_RANGE = "within_range"
    ABOVE_RANGE = "above_range"


def compare_with_presented(advertised: Money, presented: PresentedRange) -> ComparisonPosition:
    """Position of the advertised price against the presented range, inclusive bounds."""
    if advertised.currency != presented.currency:
        raise CurrencyMismatchError("comparison requires the estimate currency")
    if advertised.amount < presented.low:
        return ComparisonPosition.BELOW_RANGE
    if advertised.amount > presented.high:
        return ComparisonPosition.ABOVE_RANGE
    return ComparisonPosition.WITHIN_RANGE


@dataclass(frozen=True, slots=True)
class ComparisonScale:
    """Positions on one axis from 0 to 100, for drawing only (§10.4)."""

    low_percent: str
    point_percent: str
    high_percent: str
    advertised_percent: str


def price_scale(advertised: Fraction, presented: PresentedRange) -> ComparisonScale | None:
    """Where the presented range and the advertised price sit on an axis that starts at zero.
    ``None`` when everything is zero and there is nothing to draw."""
    end = max(advertised, presented.high) * SCALE_HEADROOM
    if end == 0:
        return None
    return ComparisonScale(
        low_percent=format_share(presented.low / end),
        point_percent=format_share(presented.point / end),
        high_percent=format_share(presented.high / end),
        advertised_percent=format_share(advertised / end),
    )


# ---------------------------------------------------------------- bounds in input units


def inward_bounds_in_unit(bounds: ClosedRange, unit: ConsumptionUnit) -> tuple[str, str]:
    """Canonical consumption bounds expressed in ``unit``: ordered min < max and rounded
    inward to 2 dp (min up, max down), so a displayed bound is always accepted (§5.2)."""
    first = canonical_to_consumption_unit(bounds.minimum, unit)
    second = canonical_to_consumption_unit(bounds.maximum, unit)
    low, high = (first, second) if first <= second else (second, first)
    return (
        format_ceil(low, INPUT_UNIT_BOUND_PLACES),
        format_floor(high, INPUT_UNIT_BOUND_PLACES),
    )
