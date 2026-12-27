"""Confidence, explanation codes and date rules (calculation-spec §5.2, §11).

Results carry stable codes with typed string params, never prose; clients localize them.
Each list is ordered exactly as in §11.2. Confidence = min(base level, applicable caps) with
factors listed base-first, then caps in §11.1 table order.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from fractions import Fraction

from carpool_eval.domain.inputs import EvaluationInput, ExpenseKind
from carpool_eval.domain.limits import (
    FUTURE_PRICE_TOLERANCE_DAYS,
    STALE_PRICE_THRESHOLD_DAYS,
    TYPICAL_CONSUMPTION_RANGE,
    ConfidenceLevel,
    ConsumptionBand,
    ConsumptionBasis,
)
from carpool_eval.domain.numbers import format_integer
from carpool_eval.domain.presentation import (
    ComparisonStatus,
    format_percent,
    inward_bounds_in_unit,
)
from carpool_eval.domain.real_world import TripConsumption
from carpool_eval.domain.units import EnergyCarrier, EnergyType


class ConfidenceFactor(StrEnum):
    CONSUMPTION_MEASURED = "consumption_measured"
    CONSUMPTION_OFFICIAL_RATING = "consumption_official_rating"
    CONSUMPTION_ESTIMATE = "consumption_estimate"
    CONSUMPTION_OUTSIDE_TYPICAL_RANGE = "consumption_outside_typical_range"
    ENERGY_PRICE_STALE = "energy_price_stale"
    TOLL_NOT_INCLUDED = "toll_not_included"


class AssumptionCode(StrEnum):
    COST_SHARING_METHOD = "cost_sharing_method"
    ADVERTISED_PRICE_PER_PASSENGER = "advertised_price_per_passenger"
    DISTANCE_AS_PROVIDED = "distance_as_provided"
    ENERGY_PRICE_AS_PROVIDED = "energy_price_as_provided"
    ENERGY_PRICE_DATE_UNKNOWN = "energy_price_date_unknown"
    CONSUMPTION_CONSTANT_CONDITIONS = "consumption_constant_conditions"
    CONSUMPTION_BAND = "consumption_band"
    ROUTE_SPEED_MATCHED = "route_speed_matched"
    OFFICIAL_RATING_MAY_UNDERSTATE = "official_rating_may_understate"
    REAL_WORLD_GAP_APPLIED = "real_world_gap_applied"
    RATING_ALREADY_ADJUSTED = "rating_already_adjusted"
    EV_CHARGING_LOSSES_MAY_BE_EXCLUDED = "ev_charging_losses_may_be_excluded"


class LimitationCode(StrEnum):
    EXCLUDES_VEHICLE_OPERATING_COSTS = "excludes_vehicle_operating_costs"
    NO_TOLLS_INCLUDED = "no_tolls_included"
    NO_CURRENCY_CONVERSION = "no_currency_conversion"


class WarningCode(StrEnum):
    CONSUMPTION_OUTSIDE_TYPICAL_RANGE = "consumption_outside_typical_range"
    OFFICIAL_RATING_BELOW_TYPICAL_RANGE = "official_rating_below_typical_range"
    ENERGY_PRICE_STALE = "energy_price_stale"
    ENERGY_PRICE_ZERO = "energy_price_zero"
    TOLL_ON_ROUTE_NOT_INCLUDED = "toll_on_route_not_included"


BASE_FACTOR: dict[ConsumptionBasis, ConfidenceFactor] = {
    ConsumptionBasis.MEASURED: ConfidenceFactor.CONSUMPTION_MEASURED,
    ConsumptionBasis.OFFICIAL_RATING: ConfidenceFactor.CONSUMPTION_OFFICIAL_RATING,
    ConsumptionBasis.ESTIMATE: ConfidenceFactor.CONSUMPTION_ESTIMATE,
}


@dataclass(frozen=True, slots=True)
class Note:
    code: str
    params: Mapping[str, str] | None = None


@dataclass(frozen=True, slots=True)
class Confidence:
    level: ConfidenceLevel
    factors: tuple[ConfidenceFactor, ...]


@dataclass(frozen=True, slots=True)
class Explanations:
    confidence: Confidence
    assumptions: tuple[Note, ...]
    limitations: tuple[Note, ...]
    warnings: tuple[Note, ...] = field(default=())


# ---------------------------------------------------------------- date rules (§11.1)


def price_age_days(observed_on: date, evaluation_date: date) -> int:
    """Whole days from ``observed_on`` to the UTC evaluation date (negative if later)."""
    return (evaluation_date - observed_on).days


def is_price_stale(observed_on: date, evaluation_date: date) -> bool:
    return price_age_days(observed_on, evaluation_date) > STALE_PRICE_THRESHOLD_DAYS


def is_price_date_in_future(observed_on: date, evaluation_date: date) -> bool:
    """True when ``observed_on`` is later than the evaluation date plus the 1-day tolerance."""
    # A day difference, so the last representable date cannot overflow (review Q-61).
    return (observed_on - evaluation_date).days > FUTURE_PRICE_TOLERANCE_DAYS


# ---------------------------------------------------------------- plausibility (§5.2)


class TypicalRangeStatus(StrEnum):
    WITHIN = "within"
    OUTSIDE = "outside"  # rule 2: warning + cap at low
    OFFICIAL_RATING_BELOW = "official_rating_below"  # rule 1 (D11): warning, no cap


def classify_consumption(
    energy_type: EnergyType, basis: ConsumptionBasis, canonical: Fraction
) -> TypicalRangeStatus:
    typical = TYPICAL_CONSUMPTION_RANGE[energy_type.carrier]
    if (
        energy_type.carrier is EnergyCarrier.LIQUID
        and basis is ConsumptionBasis.OFFICIAL_RATING
        and canonical < typical.minimum
    ):
        return TypicalRangeStatus.OFFICIAL_RATING_BELOW
    if typical.contains(canonical):
        return TypicalRangeStatus.WITHIN
    return TypicalRangeStatus.OUTSIDE


# ---------------------------------------------------------------- assembly


def _min_level(levels: list[ConfidenceLevel]) -> ConfidenceLevel:
    return min(levels, key=lambda level: level.rank)


def _confidence(
    evaluation: EvaluationInput,
    band: ConsumptionBand,
    typical_status: TypicalRangeStatus,
    *,
    stale: bool,
) -> Confidence:
    # Confidence (§11.1): base first, then caps in table order.
    factors = [BASE_FACTOR[evaluation.consumption.basis]]
    levels = [band.base_confidence]
    if typical_status is TypicalRangeStatus.OUTSIDE:
        factors.append(ConfidenceFactor.CONSUMPTION_OUTSIDE_TYPICAL_RANGE)
        levels.append(ConfidenceLevel.LOW)
    if stale:
        factors.append(ConfidenceFactor.ENERGY_PRICE_STALE)
        levels.append(ConfidenceLevel.MEDIUM)
    if evaluation.toll_missing:
        factors.append(ConfidenceFactor.TOLL_NOT_INCLUDED)
        levels.append(ConfidenceLevel.LOW)
    return Confidence(level=_min_level(levels), factors=tuple(factors))


def _warnings(
    evaluation: EvaluationInput,
    typical_status: TypicalRangeStatus,
    evaluation_date: date,
    *,
    stale: bool,
) -> tuple[Note, ...]:
    price = evaluation.energy_price
    observed_on = price.observed_on
    warnings: list[Note] = []
    if typical_status is not TypicalRangeStatus.WITHIN:
        typical_min, typical_max = inward_bounds_in_unit(
            TYPICAL_CONSUMPTION_RANGE[evaluation.energy_type.carrier],
            evaluation.consumption.unit,
        )
        code = (
            WarningCode.OFFICIAL_RATING_BELOW_TYPICAL_RANGE
            if typical_status is TypicalRangeStatus.OFFICIAL_RATING_BELOW
            else WarningCode.CONSUMPTION_OUTSIDE_TYPICAL_RANGE
        )
        warnings.append(
            Note(
                code,
                {
                    "typical_min": typical_min,
                    "typical_max": typical_max,
                    "unit": evaluation.consumption.unit.value,
                },
            )
        )
    if observed_on is not None and stale:
        warnings.append(
            Note(
                WarningCode.ENERGY_PRICE_STALE,
                {
                    "observed_on": observed_on.isoformat(),
                    "age_days": format_integer(price_age_days(observed_on, evaluation_date)),
                },
            )
        )
    if price.amount.value == 0:
        warnings.append(Note(WarningCode.ENERGY_PRICE_ZERO))
    if evaluation.toll_missing:
        warnings.append(Note(WarningCode.TOLL_ON_ROUTE_NOT_INCLUDED))
    return tuple(warnings)


def _rating_note(consumption: TripConsumption) -> Note:
    """What was done about the gap between official ratings and real use (§5.8)."""
    gap = consumption.gap_percent
    if gap is None:
        return Note(AssumptionCode.OFFICIAL_RATING_MAY_UNDERSTATE)
    if gap == 0:
        return Note(AssumptionCode.RATING_ALREADY_ADJUSTED)
    return Note(AssumptionCode.REAL_WORLD_GAP_APPLIED, {"gap_percent": format_percent(gap)})


def explain(
    evaluation: EvaluationInput,
    *,
    consumption: TripConsumption,
    band: ConsumptionBand,
    divisor: int,
    comparison_status: ComparisonStatus,
    estimate_currency: str,
    evaluation_date: date,
) -> Explanations:
    basis = evaluation.consumption.basis
    observed_on = evaluation.energy_price.observed_on
    stale = observed_on is not None and is_price_stale(observed_on, evaluation_date)
    typical_status = classify_consumption(evaluation.energy_type, basis, consumption.rated)

    confidence = _confidence(evaluation, band, typical_status, stale=stale)

    band_params = {
        "basis": basis.value,
        "lower_pct": format_integer(band.lower_pct),
        "upper_pct": format_integer(band.upper_pct),
    }
    assumptions: list[Note] = [
        Note(
            AssumptionCode.COST_SHARING_METHOD,
            {"method": evaluation.occupancy.method.value, "divisor": format_integer(divisor)},
        )
    ]
    if evaluation.advertised_price is not None:
        assumptions.append(Note(AssumptionCode.ADVERTISED_PRICE_PER_PASSENGER))
    assumptions.append(Note(AssumptionCode.DISTANCE_AS_PROVIDED))
    assumptions.append(Note(AssumptionCode.ENERGY_PRICE_AS_PROVIDED))
    if observed_on is None:
        assumptions.append(Note(AssumptionCode.ENERGY_PRICE_DATE_UNKNOWN))
    assumptions.append(Note(AssumptionCode.CONSUMPTION_CONSTANT_CONDITIONS))
    assumptions.append(Note(AssumptionCode.CONSUMPTION_BAND, band_params))
    if consumption.route is not None:
        assumptions.append(Note(AssumptionCode.ROUTE_SPEED_MATCHED))
    if basis is ConsumptionBasis.OFFICIAL_RATING:
        assumptions.append(_rating_note(consumption))
    if evaluation.energy_type is EnergyType.ELECTRICITY:
        assumptions.append(Note(AssumptionCode.EV_CHARGING_LOSSES_MAY_BE_EXCLUDED))

    limitations: list[Note] = [Note(LimitationCode.EXCLUDES_VEHICLE_OPERATING_COSTS)]
    if not any(item.kind is ExpenseKind.TOLL for item in evaluation.additional_expenses):
        limitations.append(Note(LimitationCode.NO_TOLLS_INCLUDED))
    if comparison_status is ComparisonStatus.NOT_COMPARABLE and evaluation.advertised_price:
        limitations.append(
            Note(
                LimitationCode.NO_CURRENCY_CONVERSION,
                {
                    "estimate_currency": estimate_currency,
                    "advertised_currency": evaluation.advertised_price.currency,
                },
            )
        )

    return Explanations(
        confidence=confidence,
        assumptions=tuple(assumptions),
        limitations=tuple(limitations),
        warnings=_warnings(evaluation, typical_status, evaluation_date, stale=stale),
    )
