"""From an official rating to the consumption expected on this trip (calculation-spec §5.8).

Two corrections, both exact and both optional:

1. **Route match.** WLTP publishes consumption for four speed phases. When the client sends them
   together with the route's distance per speed band, the combined rating is replaced by the
   phases weighted by this route.
2. **Real-world gap.** WLTP figures are lower than what cars use on the road. The published
   average gap is applied. EPA label values are already adjusted by EPA, so they are not.

The gaps are averages over many cars, never a statement about one car or driver: the band in
``limits.RATED_CYCLE_BAND`` covers the spread between manufacturers.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from typing import Final

from carpool_eval.domain.units import EnergyType


class OfficialCycle(StrEnum):
    """Test procedure behind an official rating."""

    WLTP = "wltp"
    EPA_LABEL = "epa_label"


class SpeedBand(StrEnum):
    """Modelled road speed in km/h, as the route lookup reports it."""

    UNDER_30 = "under_30"
    FROM_30_TO_60 = "30_to_60"
    FROM_60_TO_90 = "60_to_90"
    OVER_90 = "over_90"


class RatingPhase(StrEnum):
    """WLTP (class 3) phases, slowest first."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    EXTRA_HIGH = "extra_high"


PHASE_FOR_BAND: Final[Mapping[SpeedBand, RatingPhase]] = {
    SpeedBand.UNDER_30: RatingPhase.LOW,
    SpeedBand.FROM_30_TO_60: RatingPhase.MEDIUM,
    SpeedBand.FROM_60_TO_90: RatingPhase.HIGH,
    SpeedBand.OVER_90: RatingPhase.EXTRA_HIGH,
}

# Average gap between real-world and WLTP consumption, in percent of the WLTP value.
# Gasoline and diesel: European Commission, COM(2024) 122 final, table 3, km-weighted averages
# (cars first registered in 2021, read from on-board meters; petrol includes non-plug-in hybrids).
# Electricity: TNO, 18 December 2025, 2024 average for electric cars on Dutch roads.
# LPG: no published figure, so none is applied.
WLTP_GAP_PERCENT: Final[Mapping[EnergyType, Fraction]] = {
    EnergyType.GASOLINE: Fraction("20.4"),
    EnergyType.DIESEL: Fraction("16.7"),
    EnergyType.ELECTRICITY: Fraction(22),
}

# Largest accepted difference between the speed profile's total and the trip distance.
PROFILE_TOLERANCE: Final = Fraction(5, 100)


def real_world_gap_percent(cycle: OfficialCycle, energy_type: EnergyType) -> Fraction | None:
    """Percent to add to the rating; 0 when it is already adjusted; None when unknown."""
    if cycle is OfficialCycle.EPA_LABEL:
        return Fraction(0)
    return WLTP_GAP_PERCENT.get(energy_type)


def phase_shares(profile: Mapping[SpeedBand, Fraction]) -> dict[RatingPhase, Fraction]:
    """Share of the route's distance in each phase. The profile's total must be positive."""
    total = sum(profile.values(), Fraction(0))
    shares = dict.fromkeys(RatingPhase, Fraction(0))
    for band, km in profile.items():
        shares[PHASE_FOR_BAND[band]] += km / total
    return shares


def profile_matches_distance(profile: Mapping[SpeedBand, Fraction], distance_km: Fraction) -> bool:
    total = sum(profile.values(), Fraction(0))
    return total > 0 and abs(total - distance_km) <= distance_km * PROFILE_TOLERANCE


@dataclass(frozen=True, slots=True)
class RouteMatch:
    shares: Mapping[RatingPhase, Fraction]
    consumption: Fraction


@dataclass(frozen=True, slots=True)
class TripConsumption:
    """How the rating became the consumption used (canonical units)."""

    rated: Fraction
    used: Fraction
    route: RouteMatch | None = None
    gap_percent: Fraction | None = None
    """None when no published gap applies (no cycle given, or none for this energy type)."""


def trip_consumption(
    rated: Fraction,
    *,
    energy_type: EnergyType,
    cycle: OfficialCycle | None,
    phases: Mapping[RatingPhase, Fraction] | None,
    profile: Mapping[SpeedBand, Fraction] | None,
) -> TripConsumption:
    if cycle is None:
        return TripConsumption(rated=rated, used=rated)
    route = None
    base = rated
    if phases is not None and profile is not None:
        shares = phase_shares(profile)
        base = sum((share * phases[phase] for phase, share in shares.items()), Fraction(0))
        route = RouteMatch(shares, base)
    gap = real_world_gap_percent(cycle, energy_type)
    used = base if gap is None else base * (1 + gap / 100)
    return TripConsumption(rated=rated, used=used, route=route, gap_percent=gap)
