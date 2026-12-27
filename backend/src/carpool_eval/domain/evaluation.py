"""Evaluation orchestrator: exact estimate → formatted, explainable result.

``evaluate`` is a pure function of the validated input, the injected evaluation timestamp and
the injected currency table. It returns every output value already formatted as a contract
string (calculation-spec §9); the API layer only maps it to JSON and never rounds.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from carpool_eval.domain.currency_table import CurrencyTable
from carpool_eval.domain.errors import InvalidInputError
from carpool_eval.domain.estimate import ExactEstimate, compute_estimate
from carpool_eval.domain.explanations import Explanations, explain
from carpool_eval.domain.inputs import AdvertisedPriceInput, EvaluationInput
from carpool_eval.domain.limits import METHODOLOGY_VERSION, ConsumptionBasis
from carpool_eval.domain.money import Money
from carpool_eval.domain.numbers import format_integer
from carpool_eval.domain.presentation import (
    ComparisonPosition,
    ComparisonScale,
    ComparisonStatus,
    PresentedRange,
    compare_with_presented,
    format_canonical_price,
    format_money_detail,
    format_percent,
    format_quantity,
    format_share,
    present_range,
    price_scale,
)
from carpool_eval.domain.real_world import RatingPhase, TripConsumption
from carpool_eval.domain.units import (
    CanonicalConsumptionUnit,
    CanonicalEnergyUnit,
    EnergyUnit,
    canonical_consumption_unit,
    canonical_energy_unit,
)


@dataclass(frozen=True, slots=True)
class Step:
    formula_id: str
    params: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class CalculationDetail:
    distance_km: str
    consumption_canonical: str
    consumption_unit: CanonicalConsumptionUnit
    energy_quantity: str
    energy_unit: CanonicalEnergyUnit
    energy_quantity_in_price_unit: str
    price_unit: EnergyUnit
    energy_price_canonical: str
    energy_cost: str
    additional_expenses_total: str
    trip_expenses: str
    contribution: str
    steps: tuple[Step, ...]


@dataclass(frozen=True, slots=True)
class ScenarioRow:
    occupant_count: int
    divisor: int
    contribution: PresentedRange


@dataclass(frozen=True, slots=True)
class PresentedEstimate:
    energy_cost: PresentedRange
    trip_expenses: PresentedRange
    contribution: PresentedRange
    basis: ConsumptionBasis
    lower_pct: int
    upper_pct: int
    scenarios: tuple[ScenarioRow, ...]


@dataclass(frozen=True, slots=True)
class Comparison:
    status: ComparisonStatus
    advertised_price: AdvertisedPriceInput | None = None
    position: ComparisonPosition | None = None
    difference_from_point: str | None = None
    scale: ComparisonScale | None = None


@dataclass(frozen=True, slots=True)
class Evaluation:
    methodology_version: str
    evaluated_at: str
    currency: str
    divisor: int
    calculation: CalculationDetail
    estimate: PresentedEstimate
    comparison: Comparison
    explanations: Explanations


def format_evaluated_at(moment: datetime) -> str:
    """RFC 3339 UTC, whole seconds, ``Z`` suffix (calculation-spec §11.1)."""
    if moment.tzinfo is None or moment.utcoffset() != UTC.utcoffset(None):
        raise InvalidInputError("evaluated_at must be timezone-aware UTC")
    if moment.microsecond != 0:
        raise InvalidInputError("evaluated_at must be truncated to whole seconds")
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _rating_steps(
    trip: TripConsumption, unit: CanonicalConsumptionUnit, evaluation: EvaluationInput
) -> tuple[Step, ...]:
    """The corrections that were applied, in order; empty when the figure is used as given."""
    steps: list[Step] = []
    base = trip.rated
    if trip.route is not None:
        base = trip.route.consumption
        shares = {
            f"{phase.value}_share_percent": format_share(trip.route.shares[phase])
            for phase in RatingPhase
        }
        steps.append(
            Step(
                "route_rating",
                {
                    "rated_value": format_quantity(trip.rated),
                    "route_value": format_quantity(base),
                    "unit": unit.value,
                    **shares,
                },
            )
        )
    if trip.gap_percent and evaluation.official_rating is not None:
        steps.append(
            Step(
                "real_world_adjustment",
                {
                    "cycle": evaluation.official_rating.cycle.value,
                    "input_value": format_quantity(base),
                    "gap_percent": format_percent(trip.gap_percent),
                    "adjusted_value": format_quantity(trip.used),
                    "unit": unit.value,
                },
            )
        )
    return tuple(steps)


def _detail(
    evaluation: EvaluationInput, exact: ExactEstimate, minor_units: int
) -> CalculationDetail:
    currency = exact.currency
    carrier = evaluation.energy_type.carrier
    consumption_unit = canonical_consumption_unit(carrier)
    energy_unit = canonical_energy_unit(carrier)

    distance_km = format_quantity(exact.distance_km)
    consumption = format_quantity(exact.consumption_canonical)
    energy_quantity = format_quantity(exact.energy_quantity)
    unit_price = format_canonical_price(exact.unit_price.amount)
    energy_cost = format_money_detail(exact.energy_cost.point.amount, minor_units)
    additional = format_money_detail(exact.additional_expenses_total.amount, minor_units)
    trip_expenses = format_money_detail(exact.trip_expenses.point.amount, minor_units)
    contribution = format_money_detail(exact.contribution.point.amount, minor_units)
    band = exact.band

    steps = (
        Step(
            "distance_to_km",
            {
                "input_value": evaluation.distance.value.text,
                "input_unit": evaluation.distance.unit.value,
                "distance_km": distance_km,
            },
        ),
        Step(
            "consumption_to_canonical",
            {
                "input_value": evaluation.consumption.value.text,
                "input_unit": evaluation.consumption.unit.value,
                "canonical_value": format_quantity(exact.consumption.rated),
                "canonical_unit": consumption_unit.value,
            },
        ),
        *_rating_steps(exact.consumption, consumption_unit, evaluation),
        Step(
            "energy_quantity",
            {
                "distance_km": distance_km,
                "consumption": consumption,
                "consumption_unit": consumption_unit.value,
                "energy_quantity": energy_quantity,
                "energy_unit": energy_unit.value,
            },
        ),
        Step(
            "energy_price_to_canonical",
            {
                "input_amount": evaluation.energy_price.amount.text,
                "input_per_unit": evaluation.energy_price.per_unit.value,
                "canonical_amount": unit_price,
                "canonical_per_unit": energy_unit.value,
                "currency": currency,
            },
        ),
        Step(
            "energy_cost",
            {
                "energy_quantity": energy_quantity,
                "energy_unit": energy_unit.value,
                "unit_price": unit_price,
                "energy_cost": energy_cost,
                "currency": currency,
            },
        ),
        Step(
            "additional_expenses_total",
            {
                "item_count": format_integer(len(evaluation.additional_expenses)),
                "total": additional,
                "currency": currency,
            },
        ),
        Step(
            "trip_expenses",
            {
                "energy_cost": energy_cost,
                "additional_expenses_total": additional,
                "trip_expenses": trip_expenses,
                "currency": currency,
            },
        ),
        Step(
            "contribution_per_passenger",
            {
                "trip_expenses": trip_expenses,
                "divisor": format_integer(exact.divisor),
                "contribution": contribution,
                "currency": currency,
            },
        ),
        Step(
            "consumption_band",
            {
                "basis": evaluation.consumption.basis.value,
                "lower_pct": format_integer(band.lower_pct),
                "upper_pct": format_integer(band.upper_pct),
            },
        ),
    )
    return CalculationDetail(
        distance_km=distance_km,
        consumption_canonical=consumption,
        consumption_unit=consumption_unit,
        energy_quantity=energy_quantity,
        energy_unit=energy_unit,
        energy_quantity_in_price_unit=format_quantity(exact.energy_quantity_in_price_unit),
        price_unit=evaluation.energy_price.per_unit,
        energy_price_canonical=unit_price,
        energy_cost=energy_cost,
        additional_expenses_total=additional,
        trip_expenses=trip_expenses,
        contribution=contribution,
        steps=steps,
    )


def _presented(
    evaluation: EvaluationInput, exact: ExactEstimate, minor_units: int
) -> PresentedEstimate:
    return PresentedEstimate(
        energy_cost=present_range(exact.energy_cost, minor_units),
        trip_expenses=present_range(exact.trip_expenses, minor_units),
        contribution=present_range(exact.contribution, minor_units),
        basis=evaluation.consumption.basis,
        lower_pct=exact.band.lower_pct,
        upper_pct=exact.band.upper_pct,
        scenarios=tuple(
            ScenarioRow(
                occupant_count=row.occupant_count,
                divisor=row.divisor,
                contribution=present_range(row.contribution, minor_units),
            )
            for row in exact.scenarios
        ),
    )


def _compare(
    advertised: AdvertisedPriceInput | None,
    exact: ExactEstimate,
    presented_contribution: PresentedRange,
    minor_units: int,
) -> Comparison:
    if advertised is None:
        return Comparison(status=ComparisonStatus.NOT_REQUESTED)
    if advertised.currency != exact.currency:
        return Comparison(status=ComparisonStatus.NOT_COMPARABLE, advertised_price=advertised)
    advertised_money = Money(advertised.amount.value, advertised.currency)
    difference = advertised_money - exact.contribution.point
    return Comparison(
        status=ComparisonStatus.COMPARED,
        advertised_price=advertised,
        position=compare_with_presented(advertised_money, presented_contribution),
        difference_from_point=format_money_detail(difference.amount, minor_units),
        scale=price_scale(advertised_money.amount, presented_contribution),
    )


def evaluate(
    evaluation: EvaluationInput, *, evaluated_at: datetime, currencies: CurrencyTable
) -> Evaluation:
    """Evaluate validated inputs. ``evaluated_at`` is injected (the domain reads no clock)."""
    timestamp = format_evaluated_at(evaluated_at)
    exact = compute_estimate(evaluation)
    minor_units = currencies.minor_units(exact.currency)
    presented = _presented(evaluation, exact, minor_units)
    comparison = _compare(evaluation.advertised_price, exact, presented.contribution, minor_units)
    explanations = explain(
        evaluation,
        consumption=exact.consumption,
        band=exact.band,
        divisor=exact.divisor,
        comparison_status=comparison.status,
        estimate_currency=exact.currency,
        evaluation_date=evaluated_at.date(),
    )
    return Evaluation(
        methodology_version=METHODOLOGY_VERSION,
        evaluated_at=timestamp,
        currency=exact.currency,
        divisor=exact.divisor,
        calculation=_detail(evaluation, exact, minor_units),
        estimate=presented,
        comparison=comparison,
        explanations=explanations,
    )
