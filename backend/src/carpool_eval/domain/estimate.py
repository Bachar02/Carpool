"""Exact core calculation, sharing and uncertainty ranges (calculation-spec §6–§8).

Everything here is an exact rational; nothing is rounded. Presentation (§9) happens in
``presentation.py`` from these exact values.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from carpool_eval.domain.errors import InvalidInputError
from carpool_eval.domain.inputs import EvaluationInput
from carpool_eval.domain.limits import (
    CONSUMPTION_BANDS,
    RATED_CYCLE_BAND,
    ConsumptionBand,
    ConsumptionBasis,
)
from carpool_eval.domain.money import Money, sum_money
from carpool_eval.domain.real_world import TripConsumption, trip_consumption
from carpool_eval.domain.sharing import (
    OCCUPANT_COUNT_SCENARIOS,
    CostSharingMethod,
    cost_sharing_divisor,
)
from carpool_eval.domain.units import (
    consumption_to_canonical,
    consumption_unit_compatible,
    distance_to_km,
    energy_in_price_unit,
    price_to_canonical,
    price_unit_compatible,
)


@dataclass(frozen=True, slots=True)
class ExactRange:
    """An exact estimate with its consumption-uncertainty bounds: ``low ≤ point ≤ high``."""

    low: Money
    point: Money
    high: Money

    def divided_by(self, divisor: int) -> ExactRange:
        return ExactRange(
            self.low.divided_by(divisor),
            self.point.divided_by(divisor),
            self.high.divided_by(divisor),
        )

    def plus(self, amount: Money) -> ExactRange:
        return ExactRange(self.low + amount, self.point + amount, self.high + amount)


@dataclass(frozen=True, slots=True)
class OccupancyScenario:
    occupant_count: int
    divisor: int
    contribution: ExactRange


@dataclass(frozen=True, slots=True)
class ExactEstimate:
    distance_km: Fraction
    consumption: TripConsumption
    energy_quantity: Fraction
    energy_quantity_in_price_unit: Fraction
    unit_price: Money  # per canonical energy unit (L or kWh)
    energy_cost: ExactRange
    additional_expenses_total: Money
    trip_expenses: ExactRange
    divisor: int
    contribution: ExactRange
    band: ConsumptionBand
    scenarios: tuple[OccupancyScenario, ...]

    @property
    def consumption_canonical(self) -> Fraction:
        """The consumption the calculation uses, after any rating correction."""
        return self.consumption.used

    @property
    def currency(self) -> str:
        return self.unit_price.currency


def _band_range(point: Money, band: ConsumptionBand) -> ExactRange:
    low = point.times(1 - Fraction(band.lower_pct, 100))
    high = point.times(1 + Fraction(band.upper_pct, 100))
    return ExactRange(low=low, point=point, high=high)


def _contribution_scenarios(
    trip_expenses: ExactRange, method: CostSharingMethod
) -> tuple[OccupancyScenario, ...]:
    scenarios: list[OccupancyScenario] = []
    for occupant_count in OCCUPANT_COUNT_SCENARIOS:
        divisor = cost_sharing_divisor(occupant_count, method)
        scenarios.append(
            OccupancyScenario(occupant_count, divisor, trip_expenses.divided_by(divisor))
        )
    return tuple(scenarios)


def _trip_consumption(evaluation: EvaluationInput) -> TripConsumption:
    unit = evaluation.consumption.unit
    rating = evaluation.official_rating
    if rating is not None and evaluation.consumption.basis is not ConsumptionBasis.OFFICIAL_RATING:
        raise InvalidInputError("a rating cycle requires an official rating")
    phases = None
    if rating is not None and rating.phases is not None:
        phases = {
            phase: consumption_to_canonical(figure.value, unit)
            for phase, figure in rating.phases.items()
        }
    profile = None
    if evaluation.speed_profile is not None:
        profile = {band: km.value for band, km in evaluation.speed_profile.items()}
    return trip_consumption(
        consumption_to_canonical(evaluation.consumption.value.value, unit),
        energy_type=evaluation.energy_type,
        cycle=None if rating is None else rating.cycle,
        phases=phases,
        profile=profile,
    )


def compute_estimate(evaluation: EvaluationInput) -> ExactEstimate:
    """Run calculation-spec §6–§8 on validated inputs.

    Expense currencies must equal the energy-price currency; validation guarantees this and
    ``Money`` re-asserts it (``CurrencyMismatchError``).
    """
    energy_type = evaluation.energy_type
    consumption = evaluation.consumption
    price = evaluation.energy_price
    if not consumption_unit_compatible(energy_type, consumption.unit):
        raise InvalidInputError("consumption unit incompatible with energy type")
    if not price_unit_compatible(energy_type, price.per_unit):
        raise InvalidInputError("price unit incompatible with energy type")

    distance_km = distance_to_km(evaluation.distance.value.value, evaluation.distance.unit)
    trip = _trip_consumption(evaluation)
    energy_quantity = distance_km * trip.used / 100
    unit_price = Money(price_to_canonical(price.amount.value, price.per_unit), price.currency)
    energy_cost_point = unit_price.times(energy_quantity)

    additional_total = sum_money(
        [Money(item.amount.value, item.currency) for item in evaluation.additional_expenses],
        price.currency,
    )
    band = CONSUMPTION_BANDS[consumption.basis] if trip.gap_percent is None else RATED_CYCLE_BAND
    energy_cost = _band_range(energy_cost_point, band)
    trip_expenses = energy_cost.plus(additional_total)

    method = evaluation.occupancy.method
    divisor = cost_sharing_divisor(evaluation.occupancy.occupant_count, method)
    contribution = trip_expenses.divided_by(divisor)

    return ExactEstimate(
        distance_km=distance_km,
        consumption=trip,
        energy_quantity=energy_quantity,
        energy_quantity_in_price_unit=energy_in_price_unit(energy_quantity, price.per_unit),
        unit_price=unit_price,
        energy_cost=energy_cost,
        additional_expenses_total=additional_total,
        trip_expenses=trip_expenses,
        divisor=divisor,
        contribution=contribution,
        band=band,
        scenarios=_contribution_scenarios(trip_expenses, method),
    )
