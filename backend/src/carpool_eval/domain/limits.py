"""Methodology v1.1 constants: the limits register and approved bands (calculation-spec §5.6).

This module is the single definition of every numerical limit (L1–L14). Validation and
``GET /v1/reference`` import these constants and never redefine them. L13 (decimal syntax) is
``numbers.DECIMAL_PATTERN``; L15 (16 KiB body) is enforced only by API middleware.

All values are engineering defaults approved by the product owner on 2026-12-03, not
empirical facts (risk R-03). Changing any of them bumps ``METHODOLOGY_VERSION``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from typing import Final

from carpool_eval.domain.units import EnergyCarrier

METHODOLOGY_VERSION: Final = "1.1.0"


@dataclass(frozen=True, slots=True)
class ClosedRange:
    """Inclusive range ``minimum ≤ x ≤ maximum`` in canonical units."""

    minimum: Fraction
    maximum: Fraction

    def contains(self, value: Fraction) -> bool:
        return self.minimum <= value <= self.maximum


# L1 — distance: 0 < d ≤ 20 000 km (zero rejected, decision D10).
MAX_DISTANCE_KM: Final = Fraction(20_000)

# L2/L4 — hard consumption bounds (canonical units, inclusive).
HARD_CONSUMPTION_RANGE: Final = {
    EnergyCarrier.LIQUID: ClosedRange(Fraction(1, 2), Fraction(100)),  # L/100 km
    EnergyCarrier.ELECTRIC: ClosedRange(Fraction(1), Fraction(200)),  # kWh/100 km
}

# L3/L5 — typical consumption (soft; warning and confidence cap, §5.2).
TYPICAL_CONSUMPTION_RANGE: Final = {
    EnergyCarrier.LIQUID: ClosedRange(Fraction(2), Fraction(25)),
    EnergyCarrier.ELECTRIC: ClosedRange(Fraction(8), Fraction(40)),
}

# L6 — energy price per unit, any currency: 0 ≤ p ≤ 10 000 000.
MAX_ENERGY_PRICE: Final = Fraction(10_000_000)

# L7 — each additional expense: 0 ≤ a ≤ 1 000 000 000.
MAX_EXPENSE_AMOUNT: Final = Fraction(1_000_000_000)

# L8 — number of additional expenses.
MAX_ADDITIONAL_EXPENSES: Final = 10

# L9 — advertised price per passenger: 0 ≤ a ≤ 1 000 000 000.
MAX_ADVERTISED_PRICE: Final = Fraction(1_000_000_000)

# L10 — occupants including the driver (decision D12).
OCCUPANT_COUNT_MIN: Final = 2
OCCUPANT_COUNT_MAX: Final = 8

# L11 — stale iff age_days > 31 (decision D2).
STALE_PRICE_THRESHOLD_DAYS: Final = 31

# L12 — observed_on ≤ evaluation_date + 1 day.
FUTURE_PRICE_TOLERANCE_DAYS: Final = 1

# L14 — significant decimals ≤ currency minor units: enforced in validation via the table.


class ConsumptionBasis(StrEnum):
    MEASURED = "measured"
    OFFICIAL_RATING = "official_rating"
    ESTIMATE = "estimate"


class ConfidenceLevel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        return {"high": 3, "medium": 2, "low": 1}[self.value]


@dataclass(frozen=True, slots=True)
class ConsumptionBand:
    """Uncertainty band in whole percent (calculation-spec §5.3, decision D1)."""

    lower_pct: int
    upper_pct: int
    base_confidence: ConfidenceLevel


CONSUMPTION_BANDS: Final = {
    ConsumptionBasis.MEASURED: ConsumptionBand(10, 10, ConfidenceLevel.HIGH),
    ConsumptionBasis.OFFICIAL_RATING: ConsumptionBand(10, 20, ConfidenceLevel.MEDIUM),
    ConsumptionBasis.ESTIMATE: ConsumptionBand(20, 20, ConfidenceLevel.LOW),
}

# An official rating whose test cycle is known and whose real-world gap is already applied
# (or not needed): the estimate is centred, so the band is symmetric (§5.8). It covers every
# manufacturer average in COM(2024) 122 (petrol +10 to +32 %, diesel +15 to +27 %).
RATED_CYCLE_BAND: Final = ConsumptionBand(15, 15, ConfidenceLevel.MEDIUM)
