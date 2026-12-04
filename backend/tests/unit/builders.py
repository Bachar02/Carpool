"""Builders for domain inputs (synthetic test data)."""

from __future__ import annotations

from datetime import date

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
)
from carpool_eval.domain.limits import ConsumptionBasis
from carpool_eval.domain.sharing import CostSharingMethod
from carpool_eval.domain.units import ConsumptionUnit, DistanceUnit, EnergyType, EnergyUnit

SYNTHETIC_CURRENCIES = CurrencyTable.from_mapping({"EUR": 2, "USD": 2, "JPY": 0, "KWD": 3})


def make_input(
    *,
    distance: str = "350",
    distance_unit: DistanceUnit = DistanceUnit.KM,
    energy_type: EnergyType = EnergyType.GASOLINE,
    consumption: str = "6.5",
    consumption_unit: ConsumptionUnit = ConsumptionUnit.L_PER_100KM,
    basis: ConsumptionBasis = ConsumptionBasis.OFFICIAL_RATING,
    price: str = "1.80",
    currency: str = "EUR",
    per_unit: EnergyUnit = EnergyUnit.L,
    observed_on: date | None = None,
    expenses: tuple[tuple[ExpenseKind, str, str], ...] = (),
    occupant_count: int = 3,
    method: CostSharingMethod = CostSharingMethod.EQUAL_INCLUDING_DRIVER,
    advertised: tuple[str, str] | None = None,
) -> EvaluationInput:
    return EvaluationInput(
        distance=DistanceInput(DecimalValue.parse(distance), distance_unit),
        energy_type=energy_type,
        consumption=ConsumptionInput(DecimalValue.parse(consumption), consumption_unit, basis),
        energy_price=EnergyPriceInput(DecimalValue.parse(price), currency, per_unit, observed_on),
        additional_expenses=tuple(
            ExpenseInput(kind, DecimalValue.parse(amount), code) for kind, amount, code in expenses
        ),
        occupancy=OccupancyInput(occupant_count, method),
        advertised_price=None
        if advertised is None
        else AdvertisedPriceInput(DecimalValue.parse(advertised[0]), advertised[1]),
    )
