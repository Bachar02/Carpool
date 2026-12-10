"""Route-adjusted consumption prediction (ADR-0011; docs/domain/prediction-spec.md).

Pure and exact: every quantity is a ``Fraction``; rounding happens only when the API formats
the result. Experimental, and separate from methodology v1: nothing here changes an evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from itertools import pairwise
from typing import Final

from carpool_eval.domain.limits import HARD_CONSUMPTION_RANGE
from carpool_eval.domain.units import ConsumptionUnit, EnergyCarrier, consumption_to_canonical


class Powertrain(StrEnum):
    PETROL = "petrol"
    DIESEL = "diesel"
    LPG = "lpg"
    ELECTRIC = "electric"
    HYBRID = "hybrid"
    PLUG_IN_HYBRID = "plug_in_hybrid"


class RatingCycle(StrEnum):
    EPA_LABEL = "epa_label"
    WLTP = "wltp"
    NONE = "none"


class ModelKind(StrEnum):
    """Only the kinds this component can evaluate."""

    PHYSICS_INFORMED_REGRESSION = "physics_informed_regression"


class Maturity(StrEnum):
    EXPERIMENTAL = "experimental"
    VALIDATED = "validated"


class UnavailableReason(StrEnum):
    """In precedence order."""

    UNSUPPORTED_POWERTRAIN = "unsupported_powertrain"
    NEEDS_OFFICIAL_RATING = "needs_official_rating"
    MODEL_NOT_AVAILABLE = "model_not_available"
    OUTSIDE_MODEL_RANGE = "outside_model_range"


class FactorCode(StrEnum):
    ROUTE_SPEED = "route_speed"
    TEMPERATURE = "temperature"


class InputName(StrEnum):
    RATED_CONSUMPTION = "rated_consumption"
    DISTANCE = "distance"
    DURATION = "duration"
    ELEVATION = "elevation"
    TEMPERATURE = "temperature"
    TRAFFIC = "traffic"
    VEHICLE_MASS = "vehicle_mass"
    OCCUPANTS = "occupants"


class InputOrigin(StrEnum):
    SUPPLIED = "supplied"
    ASSUMED = "assumed"
    UNAVAILABLE = "unavailable"
    NOT_USED = "not_used"


class Limitation(StrEnum):
    """In reporting order."""

    EXPERIMENTAL_MODEL = "experimental_model"
    SINGLE_REGION_TRAINING_DATA = "single_region_training_data"
    NO_LIVE_TRAFFIC = "no_live_traffic"
    TEMPERATURE_OUTSIDE_TRAINING_RANGE = "temperature_outside_training_range"
    TEMPERATURE_NOT_PROVIDED = "temperature_not_provided"
    VEHICLE_SPECIFIC_BIAS_NOT_COVERED = "vehicle_specific_bias_not_covered"


SUPPORTED_POWERTRAINS: Final = (Powertrain.PETROL, Powertrain.HYBRID)

# ---------------------------------------------------------------- constants (ADR-0011)

# (share, cycle speed in km/h) pairs whose weighted curve value is the rating's reference.
_REFERENCE_SPEEDS: Final = {
    RatingCycle.EPA_LABEL: (
        (Fraction("0.55"), Fraction("34.1")),
        (Fraction("0.45"), Fraction("77.7")),
    ),
    RatingCycle.WLTP: ((Fraction(1), Fraction("46.5")),),
}


# ---------------------------------------------------------------- model (the artifact)


@dataclass(frozen=True, slots=True)
class TemperaturePoint:
    celsius: Fraction
    factor: Fraction


@dataclass(frozen=True, slots=True)
class Interval:
    min_distance_km: Fraction
    low_ratio: Fraction
    high_ratio: Fraction


@dataclass(frozen=True, slots=True)
class Evaluation:
    """Held-out figures, kept as the artifact's strings: they are only reported."""

    route_blind_mape_percent: str
    model_mape_percent: str
    held_out_trips: int
    held_out_vehicles: int


@dataclass(frozen=True, slots=True)
class PowertrainModel:
    """``f(v) = a/v + b + c·v²``. The loader guarantees a, b, c ≥ 0 (not all zero), a positive
    speed range, a non-empty temperature table and sorted tables."""

    a: Fraction
    b: Fraction
    c: Fraction
    speed_min_kmh: Fraction
    speed_max_kmh: Fraction
    distance_max_km: Fraction
    temperature: tuple[TemperaturePoint, ...]
    interval_coverage_percent: int
    intervals: tuple[Interval, ...]
    evaluation: Evaluation


@dataclass(frozen=True, slots=True)
class Dataset:
    name: str
    url: str
    licence: str


@dataclass(frozen=True, slots=True)
class RouteModel:
    model_id: str
    version: str
    kind: ModelKind
    maturity: Maturity
    dataset: Dataset
    powertrains: dict[Powertrain, PowertrainModel]


# ---------------------------------------------------------------- request and result


@dataclass(frozen=True, slots=True)
class PredictionInput:
    """Validated values. For petrol and hybrid the unit is a liquid unit within hard limits."""

    powertrain: Powertrain
    consumption_value: Fraction
    consumption_unit: ConsumptionUnit
    rating_cycle: RatingCycle
    distance_km: Fraction
    duration_seconds: int
    ascent_m: Fraction | None = None
    descent_m: Fraction | None = None
    temperature_c: Fraction | None = None
    occupant_count: int | None = None


@dataclass(frozen=True, slots=True)
class Factor:
    code: FactorCode
    effect_percent: Fraction


@dataclass(frozen=True, slots=True)
class PredictionRange:
    """Consumption in L/100 km."""

    low: Fraction
    high: Fraction
    coverage_percent: int


@dataclass(frozen=True, slots=True)
class Prediction:
    consumption_l_per_100km: Fraction
    energy_l: Fraction
    rated_l_per_100km: Fraction
    average_speed_kmh: Fraction
    range: PredictionRange | None
    factors: tuple[Factor, ...]
    inputs: tuple[tuple[InputName, InputOrigin], ...]
    limitations: tuple[Limitation, ...]
    evaluation: Evaluation


# ---------------------------------------------------------------- calculation


def curve(model: PowertrainModel, speed_kmh: Fraction) -> Fraction:
    return model.a / speed_kmh + model.b + model.c * speed_kmh**2


def speed_factor(model: PowertrainModel, cycle: RatingCycle, speed_kmh: Fraction) -> Fraction:
    """``f(v) / f_ref``. The caller has checked that ``v`` is inside the training range, and
    that ``cycle`` is not NONE."""
    reference = sum(
        (share * curve(model, speed) for share, speed in _REFERENCE_SPEEDS[cycle]), Fraction(0)
    )
    return curve(model, speed_kmh) / reference


def temperature_factor(
    points: tuple[TemperaturePoint, ...], celsius: Fraction
) -> tuple[Fraction, bool]:
    """Piecewise linear; the end value beyond the ends. The flag is true outside the table."""
    first, last = points[0], points[-1]
    if celsius < first.celsius:
        return first.factor, True
    if celsius > last.celsius:
        return last.factor, True
    for lower, upper in pairwise(points):
        if celsius <= upper.celsius:
            share = (celsius - lower.celsius) / (upper.celsius - lower.celsius)
            return lower.factor + share * (upper.factor - lower.factor), False
    return first.factor, False  # a single point, matched exactly


def uses_temperature(points: tuple[TemperaturePoint, ...]) -> bool:
    """A table that is 1 everywhere means the fit found no temperature effect to ship."""
    return any(point.factor != 1 for point in points)


def interval_for(intervals: tuple[Interval, ...], distance_km: Fraction) -> Interval | None:
    """The last row not above the trip distance."""
    chosen = None
    for row in intervals:
        if row.min_distance_km <= distance_km:
            chosen = row
    return chosen


def _percent(ratio: Fraction) -> Fraction:
    return (ratio - 1) * 100


def _inputs(
    request: PredictionInput, *, temperature_used: bool
) -> tuple[tuple[InputName, InputOrigin], ...]:
    supplied, unavailable = InputOrigin.SUPPLIED, InputOrigin.UNAVAILABLE
    has_elevation = request.ascent_m is not None
    temperature = unavailable if request.temperature_c is None else supplied
    if not temperature_used:
        temperature = InputOrigin.NOT_USED
    return (
        (InputName.RATED_CONSUMPTION, supplied),
        (InputName.DISTANCE, supplied),
        (InputName.DURATION, supplied),
        # Not applied: no validated elevation effect (ADR-0011 amendment).
        (InputName.ELEVATION, InputOrigin.NOT_USED if has_elevation else unavailable),
        (InputName.TEMPERATURE, temperature),
        (InputName.TRAFFIC, unavailable),
        (InputName.VEHICLE_MASS, InputOrigin.NOT_USED),
        (InputName.OCCUPANTS, InputOrigin.NOT_USED),
    )


def predict(request: PredictionInput, model: RouteModel | None) -> Prediction | UnavailableReason:
    fitted = None if model is None else model.powertrains.get(request.powertrain)
    # A powertrain left out of the artifact has no defensible fit: it counts as unsupported.
    if request.powertrain not in SUPPORTED_POWERTRAINS or (model is not None and fitted is None):
        return UnavailableReason.UNSUPPORTED_POWERTRAIN
    if request.rating_cycle is RatingCycle.NONE:
        return UnavailableReason.NEEDS_OFFICIAL_RATING
    if model is None or fitted is None:
        return UnavailableReason.MODEL_NOT_AVAILABLE

    distance = request.distance_km
    speed = distance * 3600 / request.duration_seconds
    # Never extrapolate (ADR-0011 amendment): outside the tested trips there is no figure at all.
    if (
        distance > fitted.distance_max_km
        or not fitted.speed_min_kmh <= speed <= fitted.speed_max_kmh
    ):
        return UnavailableReason.OUTSIDE_MODEL_RANGE

    rated = consumption_to_canonical(request.consumption_value, request.consumption_unit)
    ratio = speed_factor(fitted, request.rating_cycle, speed)
    consumption = rated * ratio
    factors = [Factor(FactorCode.ROUTE_SPEED, _percent(ratio))]

    found = {
        Limitation.SINGLE_REGION_TRAINING_DATA,
        Limitation.NO_LIVE_TRAFFIC,
        Limitation.VEHICLE_SPECIFIC_BIAS_NOT_COVERED,
    }
    if model.maturity is Maturity.EXPERIMENTAL:
        found.add(Limitation.EXPERIMENTAL_MODEL)

    temperature_used = uses_temperature(fitted.temperature)
    if temperature_used and request.temperature_c is None:
        found.add(Limitation.TEMPERATURE_NOT_PROVIDED)
    elif temperature_used and request.temperature_c is not None:
        ratio, outside = temperature_factor(fitted.temperature, request.temperature_c)
        consumption *= ratio
        factors.append(Factor(FactorCode.TEMPERATURE, _percent(ratio)))
        if outside:
            found.add(Limitation.TEMPERATURE_OUTSIDE_TRAINING_RANGE)

    # A figure the evaluator would reject is not a usable prediction.
    if not HARD_CONSUMPTION_RANGE[EnergyCarrier.LIQUID].contains(consumption):
        return UnavailableReason.OUTSIDE_MODEL_RANGE

    interval = interval_for(fitted.intervals, distance)
    spread = None
    if interval is not None:
        spread = PredictionRange(
            consumption * interval.low_ratio,
            consumption * interval.high_ratio,
            fitted.interval_coverage_percent,
        )
    return Prediction(
        consumption_l_per_100km=consumption,
        energy_l=consumption * distance / 100,
        rated_l_per_100km=rated,
        average_speed_kmh=speed,
        range=spread,
        factors=tuple(factors),
        inputs=_inputs(request, temperature_used=temperature_used),
        limitations=tuple(code for code in Limitation if code in found),
        evaluation=fitted.evaluation,
    )
