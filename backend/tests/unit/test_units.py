from __future__ import annotations

from fractions import Fraction

import pytest
from hypothesis import given

from carpool_eval.domain.errors import InvalidInputError
from carpool_eval.domain.units import (
    KM_PER_MILE,
    LITRES_PER_IMPERIAL_GALLON,
    LITRES_PER_US_GALLON,
    CanonicalConsumptionUnit,
    CanonicalEnergyUnit,
    ConsumptionUnit,
    DistanceUnit,
    EnergyCarrier,
    EnergyType,
    EnergyUnit,
    canonical_consumption_unit,
    canonical_energy_unit,
    canonical_to_consumption_unit,
    consumption_to_canonical,
    consumption_unit_compatible,
    distance_to_km,
    energy_in_price_unit,
    km_to_distance_unit,
    litres_or_kwh_per_price_unit,
    price_to_canonical,
    price_unit_compatible,
)
from tests.unit.strategies import positive_fractions


def test_exact_constants() -> None:
    assert Fraction("1.609344") == KM_PER_MILE
    assert Fraction("3.785411784") == LITRES_PER_US_GALLON
    assert Fraction("4.54609") == LITRES_PER_IMPERIAL_GALLON


def test_distance_conversion() -> None:
    assert distance_to_km(Fraction(220), DistanceUnit.MI) == Fraction("354.05568")
    assert distance_to_km(Fraction(350), DistanceUnit.KM) == 350
    # L1 in miles (spec §5.6): 20 000 km = 12 427.42 mi (rounded down)
    assert int(km_to_distance_unit(Fraction(20000), DistanceUnit.MI) * 100) == 1242742


@given(positive_fractions)
def test_distance_round_trips_exactly(value: Fraction) -> None:
    for unit in DistanceUnit:
        assert km_to_distance_unit(distance_to_km(value, unit), unit) == value


@pytest.mark.parametrize(
    ("value", "unit", "canonical"),
    [
        (Fraction(13, 2), ConsumptionUnit.L_PER_100KM, Fraction(13, 2)),
        (Fraction(20), ConsumptionUnit.KM_PER_L, Fraction(5)),
        (Fraction(30), ConsumptionUnit.MPG_US, 100 * LITRES_PER_US_GALLON / (KM_PER_MILE * 30)),
        (Fraction(150), ConsumptionUnit.WH_PER_KM, Fraction(15)),
        (Fraction(6), ConsumptionUnit.KM_PER_KWH, Fraction(50, 3)),
        (Fraction(18), ConsumptionUnit.KWH_PER_100KM, Fraction(18)),
    ],
)
def test_consumption_to_canonical(
    value: Fraction, unit: ConsumptionUnit, canonical: Fraction
) -> None:
    assert consumption_to_canonical(value, unit) == canonical


def test_mpg_formulas_match_spec() -> None:
    c = Fraction(40)
    assert consumption_to_canonical(c, ConsumptionUnit.MPG_IMP) == Fraction(100) * Fraction(
        "4.54609"
    ) / (Fraction("1.609344") * c)
    assert consumption_to_canonical(Fraction("3.5"), ConsumptionUnit.MI_PER_KWH) == Fraction(
        100
    ) / (Fraction("1.609344") * Fraction("3.5"))


@given(positive_fractions)
def test_consumption_round_trips_exactly_in_every_unit(value: Fraction) -> None:
    for unit in ConsumptionUnit:
        canonical = consumption_to_canonical(value, unit)
        assert canonical > 0
        assert canonical_to_consumption_unit(canonical, unit) == value


@given(positive_fractions, positive_fractions)
def test_inverse_units_are_decreasing_and_direct_units_increasing(a: Fraction, b: Fraction) -> None:
    lo, hi = sorted((a, b))
    for unit in ConsumptionUnit:
        first, second = consumption_to_canonical(lo, unit), consumption_to_canonical(hi, unit)
        if unit.is_inverse:
            assert first >= second
        else:
            assert first <= second


@pytest.mark.parametrize("unit", [u for u in ConsumptionUnit if u.is_inverse])
def test_inverse_units_reject_zero(unit: ConsumptionUnit) -> None:
    with pytest.raises(InvalidInputError):
        consumption_to_canonical(Fraction(0), unit)
    with pytest.raises(InvalidInputError):
        canonical_to_consumption_unit(Fraction(0), unit)


def test_price_conversion() -> None:
    assert price_to_canonical(Fraction("3.60"), EnergyUnit.GAL_US) == Fraction("3.60") / Fraction(
        "3.785411784"
    )
    assert price_to_canonical(Fraction(7), EnergyUnit.GAL_IMP) == Fraction(7) / Fraction("4.54609")
    assert price_to_canonical(Fraction("1.8"), EnergyUnit.L) == Fraction("1.8")
    assert price_to_canonical(Fraction("0.2"), EnergyUnit.KWH) == Fraction("0.2")
    assert litres_or_kwh_per_price_unit(EnergyUnit.KWH) == 1


@given(positive_fractions, positive_fractions)
def test_price_unit_choice_does_not_change_energy_cost(
    quantity_l: Fraction, price: Fraction
) -> None:
    for unit in EnergyUnit:
        in_unit = energy_in_price_unit(quantity_l, unit)
        assert in_unit * price == quantity_l * price_to_canonical(price, unit)


def test_carriers_and_compatibility() -> None:
    for energy_type in EnergyType:
        for unit in ConsumptionUnit:
            assert consumption_unit_compatible(energy_type, unit) == (
                unit.carrier is energy_type.carrier
            )
        for price_unit in EnergyUnit:
            assert price_unit_compatible(energy_type, price_unit) == (
                price_unit.carrier is energy_type.carrier
            )
    assert EnergyType.ELECTRICITY.carrier is EnergyCarrier.ELECTRIC
    assert EnergyType.LPG.carrier is EnergyCarrier.LIQUID
    assert canonical_consumption_unit(EnergyCarrier.LIQUID) is CanonicalConsumptionUnit.L_PER_100KM
    assert (
        canonical_consumption_unit(EnergyCarrier.ELECTRIC) is CanonicalConsumptionUnit.KWH_PER_100KM
    )
    assert canonical_energy_unit(EnergyCarrier.LIQUID) is CanonicalEnergyUnit.L
    assert canonical_energy_unit(EnergyCarrier.ELECTRIC) is CanonicalEnergyUnit.KWH
