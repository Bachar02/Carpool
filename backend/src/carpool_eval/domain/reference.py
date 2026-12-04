"""Reference data for ``GET /v1/reference`` (contract ``ReferenceData``; fixture R01).

Built only from ``limits.py``, ``units.py`` and the injected currency table, so the client can
build forms without duplicating domain tables or converting units. Consumption bounds are given
in each input unit, rounded inward to exactly 2 dp (calculation-spec §5.2, §5.6).
"""

from __future__ import annotations

from dataclasses import dataclass

from carpool_eval.domain.currency_table import CurrencyTable
from carpool_eval.domain.limits import (
    CONSUMPTION_BANDS,
    HARD_CONSUMPTION_RANGE,
    MAX_ADDITIONAL_EXPENSES,
    MAX_ADVERTISED_PRICE,
    MAX_DISTANCE_KM,
    MAX_ENERGY_PRICE,
    MAX_EXPENSE_AMOUNT,
    OCCUPANT_COUNT_MAX,
    OCCUPANT_COUNT_MIN,
    STALE_PRICE_THRESHOLD_DAYS,
    TYPICAL_CONSUMPTION_RANGE,
    ConfidenceLevel,
    ConsumptionBasis,
)
from carpool_eval.domain.numbers import format_fixed
from carpool_eval.domain.presentation import inward_bounds_in_unit
from carpool_eval.domain.sharing import DEFAULT_COST_SHARING_METHOD, CostSharingMethod
from carpool_eval.domain.units import (
    CONSUMPTION_UNITS_BY_CARRIER,
    PRICE_UNITS_BY_CARRIER,
    ConsumptionUnit,
    EnergyType,
    EnergyUnit,
)


@dataclass(frozen=True, slots=True)
class EnergyTypeUnits:
    energy_type: EnergyType
    consumption_units: tuple[ConsumptionUnit, ...]
    price_units: tuple[EnergyUnit, ...]


@dataclass(frozen=True, slots=True)
class ConsumptionUnitBounds:
    unit: ConsumptionUnit
    hard_min: str
    hard_max: str
    typical_min: str
    typical_max: str


@dataclass(frozen=True, slots=True)
class BasisBand:
    basis: ConsumptionBasis
    lower_pct: str
    upper_pct: str
    base_confidence: ConfidenceLevel


@dataclass(frozen=True, slots=True)
class Bounds:
    max_distance_km: str
    occupant_count_min: int
    occupant_count_max: int
    max_additional_expenses: int
    max_energy_price: str
    max_expense_amount: str
    max_advertised_price: str


@dataclass(frozen=True, slots=True)
class ReferenceData:
    methodology_version: str
    energy_types: tuple[EnergyTypeUnits, ...]
    currencies: tuple[tuple[str, int], ...]
    consumption_units: tuple[ConsumptionUnitBounds, ...]
    consumption_bases: tuple[BasisBand, ...]
    bounds: Bounds
    stale_price_threshold_days: int
    default_cost_sharing_method: CostSharingMethod


def _unit_bounds(unit: ConsumptionUnit) -> ConsumptionUnitBounds:
    hard_min, hard_max = inward_bounds_in_unit(HARD_CONSUMPTION_RANGE[unit.carrier], unit)
    typical_min, typical_max = inward_bounds_in_unit(TYPICAL_CONSUMPTION_RANGE[unit.carrier], unit)
    return ConsumptionUnitBounds(unit, hard_min, hard_max, typical_min, typical_max)


def build_reference_data(currencies: CurrencyTable, methodology_version: str) -> ReferenceData:
    return ReferenceData(
        methodology_version=methodology_version,
        energy_types=tuple(
            EnergyTypeUnits(
                energy_type,
                CONSUMPTION_UNITS_BY_CARRIER[energy_type.carrier],
                PRICE_UNITS_BY_CARRIER[energy_type.carrier],
            )
            for energy_type in EnergyType
        ),
        currencies=tuple((code, currencies.minor_units(code)) for code in currencies),
        consumption_units=tuple(_unit_bounds(unit) for unit in ConsumptionUnit),
        consumption_bases=tuple(
            BasisBand(basis, str(band.lower_pct), str(band.upper_pct), band.base_confidence)
            for basis, band in CONSUMPTION_BANDS.items()
        ),
        bounds=Bounds(
            max_distance_km=format_fixed(MAX_DISTANCE_KM, 0),
            occupant_count_min=OCCUPANT_COUNT_MIN,
            occupant_count_max=OCCUPANT_COUNT_MAX,
            max_additional_expenses=MAX_ADDITIONAL_EXPENSES,
            max_energy_price=format_fixed(MAX_ENERGY_PRICE, 0),
            max_expense_amount=format_fixed(MAX_EXPENSE_AMOUNT, 0),
            max_advertised_price=format_fixed(MAX_ADVERTISED_PRICE, 0),
        ),
        stale_price_threshold_days=STALE_PRICE_THRESHOLD_DAYS,
        default_cost_sharing_method=DEFAULT_COST_SHARING_METHOD,
    )
