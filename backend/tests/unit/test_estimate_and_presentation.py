from __future__ import annotations

from fractions import Fraction

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from carpool_eval.domain.errors import CurrencyMismatchError, InvalidInputError
from carpool_eval.domain.estimate import ExactRange, compute_estimate
from carpool_eval.domain.inputs import ExpenseKind
from carpool_eval.domain.limits import (
    HARD_CONSUMPTION_RANGE,
    TYPICAL_CONSUMPTION_RANGE,
    ClosedRange,
    ConsumptionBasis,
)
from carpool_eval.domain.money import Money
from carpool_eval.domain.numbers import format_fixed, parse_decimal
from carpool_eval.domain.presentation import (
    ComparisonPosition,
    PresentedRange,
    compare_with_presented,
    inward_bounds_in_unit,
    present_range,
    step_exponent,
)
from carpool_eval.domain.sharing import CostSharingMethod, cost_sharing_divisor
from carpool_eval.domain.units import (
    ConsumptionUnit,
    EnergyCarrier,
    EnergyType,
    EnergyUnit,
    consumption_to_canonical,
)
from tests.unit.builders import make_input


def eur(amount: Fraction | int | str) -> Money:
    return Money(Fraction(amount), "EUR")


# ---------------------------------------------------------------- core (§6–§8)


def test_e1_hand_check() -> None:
    exact = compute_estimate(make_input())
    assert exact.energy_quantity == Fraction("22.75")
    assert exact.energy_cost.point == eur("40.95")
    assert exact.contribution.point == eur("13.65")
    assert exact.contribution.low == eur("12.285")
    assert exact.contribution.high == eur("16.38")
    assert [s.divisor for s in exact.scenarios] == [2, 3, 4, 5, 6, 7, 8]


def test_passengers_only_divisor_and_scenarios() -> None:
    exact = compute_estimate(
        make_input(occupant_count=4, method=CostSharingMethod.EQUAL_PASSENGERS_ONLY)
    )
    assert exact.divisor == 3
    assert [s.divisor for s in exact.scenarios] == [1, 2, 3, 4, 5, 6, 7]
    assert [s.occupant_count for s in exact.scenarios] == [2, 3, 4, 5, 6, 7, 8]


@pytest.mark.parametrize("count", [0, 1, 9])
def test_divisor_rejects_invalid_occupancy(count: int) -> None:
    with pytest.raises(InvalidInputError):
        cost_sharing_divisor(count, CostSharingMethod.EQUAL_INCLUDING_DRIVER)


def test_compute_rejects_incompatible_units() -> None:
    with pytest.raises(InvalidInputError):
        compute_estimate(make_input(energy_type=EnergyType.ELECTRICITY))
    with pytest.raises(InvalidInputError):
        compute_estimate(make_input(per_unit=EnergyUnit.KWH))


def test_compute_rejects_mixed_currency_expenses() -> None:
    with pytest.raises(CurrencyMismatchError):
        compute_estimate(make_input(expenses=((ExpenseKind.TOLL, "4.00", "USD"),)))


decimal_text = st.builds(
    lambda units, places: str(Fraction(units, 10**places)) if places == 0 else
    f"{units // 10**places}.{str(units % 10**places).rjust(places, '0')}",
    st.integers(min_value=1, max_value=10**8),
    st.integers(min_value=0, max_value=3),
)  # fmt: skip


@given(
    distance=decimal_text,
    consumption=st.sampled_from(["0.5", "4.2", "6.5", "9.99", "25", "100"]),
    price=decimal_text,
    count=st.integers(min_value=2, max_value=8),
    method=st.sampled_from(list(CostSharingMethod)),
    basis=st.sampled_from(list(ConsumptionBasis)),
    toll=st.sampled_from([None, "0", "3.50", "120"]),
)
def test_core_invariants(
    distance: str,
    consumption: str,
    price: str,
    count: int,
    method: CostSharingMethod,
    basis: ConsumptionBasis,
    toll: str | None,
) -> None:
    expenses = () if toll is None else ((ExpenseKind.TOLL, toll, "EUR"),)
    exact = compute_estimate(
        make_input(
            distance=distance,
            consumption=consumption,
            price=price,
            occupant_count=count,
            method=method,
            basis=basis,
            expenses=expenses,
        )
    )
    # contribution × divisor = trip expenses, exactly
    assert exact.contribution.point.times(exact.divisor) == exact.trip_expenses.point
    # all values non-negative and ordered
    for rng in (exact.energy_cost, exact.trip_expenses, exact.contribution):
        assert Fraction(0) <= rng.low.amount <= rng.point.amount <= rng.high.amount
    # contribution non-increasing in occupant_count
    points = [s.contribution.point.amount for s in exact.scenarios]
    assert points == sorted(points, reverse=True)
    # the scenario for the requested count matches the headline contribution
    row = next(s for s in exact.scenarios if s.occupant_count == count)
    assert row.contribution == exact.contribution


@given(
    st.integers(min_value=1, max_value=10**6),
    st.integers(min_value=1, max_value=5),
)
def test_energy_cost_is_linear_in_distance_consumption_and_price(base: int, factor: int) -> None:
    one = compute_estimate(make_input(distance=str(base)))
    scaled_distance = compute_estimate(make_input(distance=str(base * factor)))
    assert scaled_distance.energy_cost.point == one.energy_cost.point.times(factor)
    p1 = compute_estimate(make_input(price="1.25"))
    p2 = compute_estimate(make_input(price=format_fixed(Fraction("1.25") * factor, 2)))
    assert p2.energy_cost.point == p1.energy_cost.point.times(factor)
    c1 = compute_estimate(make_input(consumption="2"))
    c2 = compute_estimate(make_input(consumption=str(2 * factor)))
    assert c2.energy_cost.point == c1.energy_cost.point.times(factor)


# ---------------------------------------------------------------- presentation (§9.2)


def rng(low: str, point: str, high: str) -> ExactRange:
    return ExactRange(eur(low), eur(point), eur(high))


@pytest.mark.parametrize(
    ("exact", "minor", "formatted"),
    [
        (rng("12.285", "13.65", "16.38"), 2, ("12", "14", "17", "1")),
        (rng("0", "0", "0"), 2, ("0.00", "0.00", "0.00", "0.01")),
        (rng("0", "0", "0"), 0, ("0", "0", "0", "1")),
        (rng("8", "10", "12"), 2, ("8", "10", "12", "1")),  # E17: energy low exactly 8
        (rng("6.6666", "8.3333", "10"), 2, ("6", "8", "10", "1")),  # E18: high exactly 10
        (rng("5.625", "6.25", "7.5"), 2, ("5.6", "6.3", "7.5", "0.1")),  # E19: 7.5 exactly
        (rng("283.5", "315", "378"), 0, ("280", "320", "380", "10")),
        (rng("0.001", "0.002", "0.004"), 3, ("0.001", "0.002", "0.004", "0.001")),
        (rng("0.0011", "0.0012", "0.0013"), 2, ("0.00", "0.00", "0.01", "0.01")),
        (rng("47e9", "58571428571.43", "70e9"), 2, ("47000000000", "59000000000", "70000000000", "1000000000")),
    ],
)  # fmt: skip
def test_present_range_examples(exact: ExactRange, minor: int, formatted: tuple[str, ...]) -> None:
    assert present_range(exact, minor).formatted() == formatted


def test_step_exponent() -> None:
    assert step_exponent(Fraction(0), 3) == -3
    assert step_exponent(Fraction(999, 100), 2) == -1
    assert step_exponent(Fraction(10), 2) == 0
    assert step_exponent(Fraction(5, 100), 2) == -2  # never finer than the minor unit
    assert step_exponent(Fraction(5, 100), 0) == 0


def test_present_range_rejects_negative() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        present_range(rng("-1", "0", "1"), 2)


@given(
    st.fractions(min_value=0, max_value=Fraction(10**11)),
    st.sampled_from([Fraction(0), Fraction(1, 10), Fraction(1, 5)]),
    st.sampled_from([Fraction(1, 10), Fraction(1, 5)]),
    st.sampled_from([0, 2, 3]),
)
@example(Fraction(10), Fraction(1, 5), Fraction(1, 5), 2)
@example(Fraction("6.25"), Fraction(1, 10), Fraction(1, 5), 2)
def test_presented_range_contains_exact_range(
    point: Fraction, lower: Fraction, upper: Fraction, minor: int
) -> None:
    exact = ExactRange(eur(point * (1 - lower)), eur(point), eur(point * (1 + upper)))
    presented = present_range(exact, minor)
    assert presented.low_units <= presented.point_units <= presented.high_units
    assert presented.low <= exact.low.amount
    assert presented.high >= exact.high.amount
    low, mid, high, step = presented.formatted()
    for text in (low, mid, high, step):
        decimals = text.split(".")[1] if "." in text else ""
        assert len(decimals) == presented.decimal_places


@pytest.mark.parametrize(
    ("advertised", "position"),
    [
        ("11.99", ComparisonPosition.BELOW_RANGE),
        ("12", ComparisonPosition.WITHIN_RANGE),
        ("17", ComparisonPosition.WITHIN_RANGE),
        ("17.01", ComparisonPosition.ABOVE_RANGE),
    ],
)
def test_comparison_inclusive_bounds(advertised: str, position: ComparisonPosition) -> None:
    presented = present_range(rng("12.285", "13.65", "16.38"), 2)
    assert compare_with_presented(eur(advertised), presented) is position


def test_comparison_requires_same_currency() -> None:
    presented = PresentedRange(1, 2, 3, 0, "EUR")
    with pytest.raises(CurrencyMismatchError):
        compare_with_presented(Money(Fraction(2), "USD"), presented)


@pytest.mark.parametrize(
    ("carrier_range", "unit", "expected"),
    [
        (TYPICAL_CONSUMPTION_RANGE[EnergyCarrier.LIQUID], ConsumptionUnit.MPG_US, ("9.41", "117.60")),
        (TYPICAL_CONSUMPTION_RANGE[EnergyCarrier.LIQUID], ConsumptionUnit.MPG_IMP, ("11.30", "141.24")),
        (HARD_CONSUMPTION_RANGE[EnergyCarrier.LIQUID], ConsumptionUnit.MPG_US, ("2.36", "470.42")),
        (HARD_CONSUMPTION_RANGE[EnergyCarrier.ELECTRIC], ConsumptionUnit.MI_PER_KWH, ("0.32", "62.13")),
        (TYPICAL_CONSUMPTION_RANGE[EnergyCarrier.ELECTRIC], ConsumptionUnit.WH_PER_KM, ("80.00", "400.00")),
        (TYPICAL_CONSUMPTION_RANGE[EnergyCarrier.LIQUID], ConsumptionUnit.L_PER_100KM, ("2.00", "25.00")),
    ],
)  # fmt: skip
def test_inward_bounds(
    carrier_range: object, unit: ConsumptionUnit, expected: tuple[str, str]
) -> None:
    assert isinstance(carrier_range, ClosedRange)
    assert inward_bounds_in_unit(carrier_range, unit) == expected


@given(st.sampled_from(list(ConsumptionUnit)))
def test_displayed_bounds_are_always_accepted(unit: ConsumptionUnit) -> None:
    for bounds in (HARD_CONSUMPTION_RANGE[unit.carrier], TYPICAL_CONSUMPTION_RANGE[unit.carrier]):
        low, high = inward_bounds_in_unit(bounds, unit)
        for text in (low, high):
            assume(parse_decimal(text) > 0)
            assert bounds.contains(consumption_to_canonical(parse_decimal(text), unit))
