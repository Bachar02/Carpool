"""From an official rating to the consumption expected on the trip (calculation-spec §5.8)."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from carpool_eval.domain.errors import InvalidInputError
from carpool_eval.domain.estimate import compute_estimate
from carpool_eval.domain.inputs import ExpenseKind, OfficialRatingInput
from carpool_eval.domain.limits import ConsumptionBasis
from carpool_eval.domain.presentation import PresentedRange, price_scale
from carpool_eval.domain.real_world import (
    WLTP_GAP_PERCENT,
    OfficialCycle,
    RatingPhase,
    SpeedBand,
    TripConsumption,
    phase_shares,
    profile_matches_distance,
    trip_consumption,
)
from carpool_eval.domain.units import EnergyType
from carpool_eval.domain.validation import (
    ValidationCode,
    check_phases_cycle,
    check_rating_basis,
    check_speed_profile,
)
from tests.unit.builders import make_input

PHASES = {
    RatingPhase.LOW: Fraction(9),
    RatingPhase.MEDIUM: Fraction(6),
    RatingPhase.HIGH: Fraction(5),
    RatingPhase.EXTRA_HIGH: Fraction(7),
}


def adjust(
    energy_type: EnergyType = EnergyType.GASOLINE,
    cycle: OfficialCycle | None = OfficialCycle.WLTP,
    phases: dict[RatingPhase, Fraction] | None = None,
    profile: dict[SpeedBand, Fraction] | None = None,
) -> TripConsumption:
    return trip_consumption(
        Fraction(6), energy_type=energy_type, cycle=cycle, phases=phases, profile=profile
    )


@pytest.mark.parametrize(
    ("energy_type", "used"),
    [
        (EnergyType.GASOLINE, Fraction("7.224")),
        (EnergyType.DIESEL, Fraction("7.002")),
        (EnergyType.ELECTRICITY, Fraction("7.32")),
    ],
)
def test_wltp_gap_by_hand(energy_type: EnergyType, used: Fraction) -> None:
    result = adjust(energy_type)
    assert result.rated == 6
    assert result.used == used
    assert result.route is None
    assert result.gap_percent == WLTP_GAP_PERCENT[energy_type]


def test_rating_is_unchanged_without_a_cycle_a_gap_or_with_an_adjusted_label() -> None:
    assert adjust(cycle=None) == TripConsumption(rated=Fraction(6), used=Fraction(6))
    assert adjust(EnergyType.LPG).used == 6
    assert adjust(EnergyType.LPG).gap_percent is None
    assert adjust(cycle=OfficialCycle.EPA_LABEL).used == 6
    assert adjust(cycle=OfficialCycle.EPA_LABEL).gap_percent == 0


def test_phases_need_a_profile_and_the_other_way_round() -> None:
    assert adjust(phases=PHASES).route is None
    assert adjust(profile={SpeedBand.OVER_90: Fraction(1)}).route is None


def test_route_match_by_hand() -> None:
    result = adjust(
        EnergyType.LPG,
        phases=PHASES,
        profile={SpeedBand.UNDER_30: Fraction(10), SpeedBand.OVER_90: Fraction(30)},
    )
    assert result.route is not None
    assert result.route.shares == {
        RatingPhase.LOW: Fraction(1, 4),
        RatingPhase.MEDIUM: 0,
        RatingPhase.HIGH: 0,
        RatingPhase.EXTRA_HIGH: Fraction(3, 4),
    }
    assert result.used == result.route.consumption == Fraction("7.5")


@given(st.dictionaries(st.sampled_from(SpeedBand), st.integers(0, 10**6).map(Fraction), min_size=1))
def test_route_match_stays_between_the_phases(profile: dict[SpeedBand, Fraction]) -> None:
    if sum(profile.values()) == 0:
        return
    assert sum(phase_shares(profile).values()) == 1
    used = adjust(EnergyType.LPG, phases=PHASES, profile=profile).used
    assert min(PHASES.values()) <= used <= max(PHASES.values())


@pytest.mark.parametrize(
    ("total", "accepted"),
    [("95", True), ("105", True), ("94.999", False), ("105.001", False), ("0", False)],
)
def test_profile_must_match_the_distance(total: str, *, accepted: bool) -> None:
    profile = {SpeedBand.OVER_90: Fraction(total)}
    assert profile_matches_distance(profile, Fraction(100)) is accepted
    expected = None if accepted else ValidationCode.VALUE_OUT_OF_RANGE
    assert check_speed_profile(profile, Fraction(100)) == expected


def test_rating_rules() -> None:
    assert check_rating_basis(ConsumptionBasis.OFFICIAL_RATING) is None
    assert check_rating_basis(ConsumptionBasis.MEASURED) is ValidationCode.UNSUPPORTED_VALUE
    assert check_rating_basis(ConsumptionBasis.ESTIMATE) is ValidationCode.UNSUPPORTED_VALUE
    assert check_phases_cycle(OfficialCycle.WLTP) is None
    assert check_phases_cycle(OfficialCycle.EPA_LABEL) is ValidationCode.UNSUPPORTED_VALUE


def test_estimate_uses_the_adjusted_figure_and_a_symmetric_band() -> None:
    plain = make_input(consumption="6")
    rated = replace(plain, official_rating=OfficialRatingInput(OfficialCycle.WLTP))
    exact = compute_estimate(rated)
    assert (exact.band.lower_pct, exact.band.upper_pct) == (15, 15)
    assert exact.consumption_canonical == Fraction("7.224")
    before = compute_estimate(plain)
    assert (before.band.lower_pct, before.band.upper_pct) == (10, 20)
    assert exact.energy_cost.point.amount == before.energy_cost.point.amount * Fraction(1204) / 1000


def test_a_measured_figure_has_no_test_cycle() -> None:
    measured = make_input(consumption="6", basis=ConsumptionBasis.MEASURED)
    with pytest.raises(InvalidInputError, match="rating cycle"):
        compute_estimate(replace(measured, official_rating=OfficialRatingInput(OfficialCycle.WLTP)))


@pytest.mark.parametrize(
    ("has_toll", "expenses", "missing"),
    [
        (True, (), True),
        (True, ((ExpenseKind.PARKING, "5", "EUR"),), True),
        (True, ((ExpenseKind.TOLL, "5", "EUR"),), False),
        (False, (), False),
        (None, (), False),
    ],
)
def test_toll_missing(
    has_toll: bool | None,
    expenses: tuple[tuple[ExpenseKind, str, str], ...],
    *,
    missing: bool,
) -> None:
    assert replace(make_input(expenses=expenses), has_toll=has_toll).toll_missing is missing


def test_price_scale() -> None:
    presented = PresentedRange(10, 12, 15, 0, "EUR")
    scale = price_scale(Fraction(20), presented)
    assert scale is not None
    assert (scale.low_percent, scale.point_percent) == ("40.0", "48.0")
    assert (scale.high_percent, scale.advertised_percent) == ("60.0", "80.0")
    assert price_scale(Fraction(0), PresentedRange(0, 0, 0, -2, "EUR")) is None
