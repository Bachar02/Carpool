"""Units and exact conversions (calculation-spec §4). The only module that converts units.

Canonical internal units: distance km; liquid consumption L/100 km; electric consumption
kWh/100 km; volume L; electric energy kWh. All constants are exact rationals.
"""

from __future__ import annotations

from enum import StrEnum
from fractions import Fraction
from typing import Final

from carpool_eval.domain.errors import InvalidInputError

# ---------------------------------------------------------------- exact constants (§4)

KM_PER_MILE: Final = Fraction(1_609_344, 1_000_000)
LITRES_PER_US_GALLON: Final = Fraction(3_785_411_784, 1_000_000_000)
LITRES_PER_IMPERIAL_GALLON: Final = Fraction(454_609, 100_000)
_HUNDRED: Final = Fraction(100)


class DistanceUnit(StrEnum):
    KM = "km"
    MI = "mi"


class EnergyCarrier(StrEnum):
    """Physical form in which energy is sold: liquids by volume, electricity by kWh."""

    LIQUID = "liquid"
    ELECTRIC = "electric"


class EnergyType(StrEnum):
    GASOLINE = "gasoline"
    DIESEL = "diesel"
    LPG = "lpg"
    ELECTRICITY = "electricity"

    @property
    def carrier(self) -> EnergyCarrier:
        if self is EnergyType.ELECTRICITY:
            return EnergyCarrier.ELECTRIC
        return EnergyCarrier.LIQUID


class ConsumptionUnit(StrEnum):
    L_PER_100KM = "l_per_100km"
    KM_PER_L = "km_per_l"
    MPG_US = "mpg_us"
    MPG_IMP = "mpg_imp"
    KWH_PER_100KM = "kwh_per_100km"
    WH_PER_KM = "wh_per_km"
    KM_PER_KWH = "km_per_kwh"
    MI_PER_KWH = "mi_per_kwh"

    @property
    def carrier(self) -> EnergyCarrier:
        return _CONSUMPTION_CARRIER[self]

    @property
    def is_inverse(self) -> bool:
        """True for distance-per-energy units, where a larger number means less consumption."""
        return self in _INVERSE_CONSUMPTION_UNITS


class EnergyUnit(StrEnum):
    """Unit in which energy is priced and measured."""

    L = "l"
    GAL_US = "gal_us"
    GAL_IMP = "gal_imp"
    KWH = "kwh"

    @property
    def carrier(self) -> EnergyCarrier:
        return EnergyCarrier.ELECTRIC if self is EnergyUnit.KWH else EnergyCarrier.LIQUID


class CanonicalConsumptionUnit(StrEnum):
    L_PER_100KM = "l_per_100km"
    KWH_PER_100KM = "kwh_per_100km"


class CanonicalEnergyUnit(StrEnum):
    L = "l"
    KWH = "kwh"


_CONSUMPTION_CARRIER: Final = {
    ConsumptionUnit.L_PER_100KM: EnergyCarrier.LIQUID,
    ConsumptionUnit.KM_PER_L: EnergyCarrier.LIQUID,
    ConsumptionUnit.MPG_US: EnergyCarrier.LIQUID,
    ConsumptionUnit.MPG_IMP: EnergyCarrier.LIQUID,
    ConsumptionUnit.KWH_PER_100KM: EnergyCarrier.ELECTRIC,
    ConsumptionUnit.WH_PER_KM: EnergyCarrier.ELECTRIC,
    ConsumptionUnit.KM_PER_KWH: EnergyCarrier.ELECTRIC,
    ConsumptionUnit.MI_PER_KWH: EnergyCarrier.ELECTRIC,
}

_INVERSE_CONSUMPTION_UNITS: Final = frozenset(
    {
        ConsumptionUnit.KM_PER_L,
        ConsumptionUnit.MPG_US,
        ConsumptionUnit.MPG_IMP,
        ConsumptionUnit.KM_PER_KWH,
        ConsumptionUnit.MI_PER_KWH,
    }
)

# Units offered per energy type, in contract/reference order (R01).
CONSUMPTION_UNITS_BY_CARRIER: Final = {
    EnergyCarrier.LIQUID: (
        ConsumptionUnit.L_PER_100KM,
        ConsumptionUnit.KM_PER_L,
        ConsumptionUnit.MPG_US,
        ConsumptionUnit.MPG_IMP,
    ),
    EnergyCarrier.ELECTRIC: (
        ConsumptionUnit.KWH_PER_100KM,
        ConsumptionUnit.WH_PER_KM,
        ConsumptionUnit.KM_PER_KWH,
        ConsumptionUnit.MI_PER_KWH,
    ),
}
PRICE_UNITS_BY_CARRIER: Final = {
    EnergyCarrier.LIQUID: (EnergyUnit.L, EnergyUnit.GAL_US, EnergyUnit.GAL_IMP),
    EnergyCarrier.ELECTRIC: (EnergyUnit.KWH,),
}


def canonical_consumption_unit(carrier: EnergyCarrier) -> CanonicalConsumptionUnit:
    if carrier is EnergyCarrier.ELECTRIC:
        return CanonicalConsumptionUnit.KWH_PER_100KM
    return CanonicalConsumptionUnit.L_PER_100KM


def canonical_energy_unit(carrier: EnergyCarrier) -> CanonicalEnergyUnit:
    if carrier is EnergyCarrier.ELECTRIC:
        return CanonicalEnergyUnit.KWH
    return CanonicalEnergyUnit.L


# ---------------------------------------------------------------- compatibility (§4.4)


def consumption_unit_compatible(energy_type: EnergyType, unit: ConsumptionUnit) -> bool:
    return unit.carrier is energy_type.carrier


def price_unit_compatible(energy_type: EnergyType, unit: EnergyUnit) -> bool:
    return unit.carrier is energy_type.carrier


# ---------------------------------------------------------------- distance (§4.1)


def distance_to_km(value: Fraction, unit: DistanceUnit) -> Fraction:
    if unit is DistanceUnit.MI:
        return value * KM_PER_MILE
    return value


def km_to_distance_unit(value_km: Fraction, unit: DistanceUnit) -> Fraction:
    if unit is DistanceUnit.MI:
        return value_km / KM_PER_MILE
    return value_km


# ---------------------------------------------------------------- consumption (§4.2)


def _inverse_constant(unit: ConsumptionUnit) -> Fraction:
    """``k`` such that canonical = k ÷ value (and value = k ÷ canonical) for inverse units."""
    match unit:
        case ConsumptionUnit.KM_PER_L | ConsumptionUnit.KM_PER_KWH:
            return _HUNDRED
        case ConsumptionUnit.MPG_US:
            return _HUNDRED * LITRES_PER_US_GALLON / KM_PER_MILE
        case ConsumptionUnit.MPG_IMP:
            return _HUNDRED * LITRES_PER_IMPERIAL_GALLON / KM_PER_MILE
        case ConsumptionUnit.MI_PER_KWH:
            return _HUNDRED / KM_PER_MILE
        case _:
            raise AssertionError("unreachable: not an inverse unit")


def consumption_to_canonical(value: Fraction, unit: ConsumptionUnit) -> Fraction:
    """Convert a consumption figure to L/100 km or kWh/100 km.

    Inverse units require ``value > 0``; a zero must be rejected by validation first
    (calculation-spec §4.2), so reaching here with zero is an invariant violation.
    """
    if unit.is_inverse:
        if value <= 0:
            raise InvalidInputError("inverse consumption units require a positive value")
        return _inverse_constant(unit) / value
    if unit is ConsumptionUnit.WH_PER_KM:
        return value / 10
    return value


def canonical_to_consumption_unit(canonical: Fraction, unit: ConsumptionUnit) -> Fraction:
    """Inverse of ``consumption_to_canonical`` (used for bounds shown in input units)."""
    if unit.is_inverse:
        if canonical <= 0:
            raise InvalidInputError("inverse consumption units require a positive value")
        return _inverse_constant(unit) / canonical
    if unit is ConsumptionUnit.WH_PER_KM:
        return canonical * 10
    return canonical


# ---------------------------------------------------------------- energy price (§4.3)


_CANONICAL_PER_PRICE_UNIT: Final = {
    EnergyUnit.L: Fraction(1),
    EnergyUnit.GAL_US: LITRES_PER_US_GALLON,
    EnergyUnit.GAL_IMP: LITRES_PER_IMPERIAL_GALLON,
    EnergyUnit.KWH: Fraction(1),
}


def litres_or_kwh_per_price_unit(unit: EnergyUnit) -> Fraction:
    """How many canonical energy units (L or kWh) one price unit contains."""
    return _CANONICAL_PER_PRICE_UNIT[unit]


def price_to_canonical(price_per_unit: Fraction, unit: EnergyUnit) -> Fraction:
    """Price per L or per kWh."""
    return price_per_unit / litres_or_kwh_per_price_unit(unit)


def energy_in_price_unit(canonical_quantity: Fraction, unit: EnergyUnit) -> Fraction:
    """Express a quantity in L or kWh in the user's price unit (e.g. US gallons)."""
    return canonical_quantity / litres_or_kwh_per_price_unit(unit)
