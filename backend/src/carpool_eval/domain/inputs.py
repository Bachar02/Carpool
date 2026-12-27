"""Validated evaluation inputs as domain values.

The API boundary builds these only after all three validation phases pass. Each decimal keeps
its original string so the result can echo it exactly (calculation-spec §6) while the domain
computes with the exact ``Fraction``. Provenance (``source``) does not affect methodology v1
and is echoed by the API layer, so it is not part of the domain input.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from fractions import Fraction

from carpool_eval.domain.limits import ConsumptionBasis
from carpool_eval.domain.numbers import parse_decimal
from carpool_eval.domain.real_world import OfficialCycle, RatingPhase, SpeedBand
from carpool_eval.domain.sharing import CostSharingMethod
from carpool_eval.domain.units import ConsumptionUnit, DistanceUnit, EnergyType, EnergyUnit


class ExpenseKind(StrEnum):
    TOLL = "toll"
    PARKING = "parking"
    FERRY = "ferry"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class DecimalValue:
    """An exact non-negative decimal together with the string it was parsed from."""

    text: str
    value: Fraction

    @classmethod
    def parse(cls, text: str) -> DecimalValue:
        return cls(text=text, value=parse_decimal(text))


@dataclass(frozen=True, slots=True)
class DistanceInput:
    value: DecimalValue
    unit: DistanceUnit


@dataclass(frozen=True, slots=True)
class ConsumptionInput:
    value: DecimalValue
    unit: ConsumptionUnit
    basis: ConsumptionBasis


@dataclass(frozen=True, slots=True)
class OfficialRatingInput:
    """The test cycle behind an ``official_rating`` figure, with WLTP phase values (in the
    consumption unit) when they are known."""

    cycle: OfficialCycle
    phases: Mapping[RatingPhase, DecimalValue] | None = None


@dataclass(frozen=True, slots=True)
class EnergyPriceInput:
    amount: DecimalValue
    currency: str
    per_unit: EnergyUnit
    observed_on: date | None


@dataclass(frozen=True, slots=True)
class ExpenseInput:
    kind: ExpenseKind
    amount: DecimalValue
    currency: str


@dataclass(frozen=True, slots=True)
class OccupancyInput:
    occupant_count: int
    method: CostSharingMethod


@dataclass(frozen=True, slots=True)
class AdvertisedPriceInput:
    amount: DecimalValue
    currency: str


@dataclass(frozen=True, slots=True)
class EvaluationInput:
    distance: DistanceInput
    energy_type: EnergyType
    consumption: ConsumptionInput
    energy_price: EnergyPriceInput
    additional_expenses: tuple[ExpenseInput, ...]
    occupancy: OccupancyInput
    advertised_price: AdvertisedPriceInput | None
    official_rating: OfficialRatingInput | None = None
    speed_profile: Mapping[SpeedBand, DecimalValue] | None = None
    """Route distance in km per speed band."""
    has_toll: bool | None = None
    """True when the route provider reports a toll road; None when unknown."""

    @property
    def toll_missing(self) -> bool:
        """The route has a toll road but no toll was entered: the total is known to be short."""
        return self.has_toll is True and not any(
            item.kind is ExpenseKind.TOLL for item in self.additional_expenses
        )
