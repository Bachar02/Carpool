"""Spec invariants checked on the oracle over generated inputs (testing doc §2 properties).

These pin the oracle to calculation-spec §6-§9 independently of the fixtures. In wave 2 the
same strategies drive differential tests against the HTTP API.
"""

from __future__ import annotations

import copy
import itertools
from fractions import Fraction
from typing import Any

from hypothesis import assume, given
from hypothesis import strategies as st

from tests.contract.conformance import assert_conforms_evaluation_result, schema_errors
from tests.verification import oracle as spec
from tests.verification.fixture_data import FIXTURE_MINOR_UNITS
from tests.verification.strategies import (
    EvaluationCase,
    evaluation_cases,
    is_representable,
    minimal_places,
)


def _evaluate(case: EvaluationCase) -> spec.OracleResult:
    return spec.evaluate(
        case.request, evaluated_at=case.evaluated_at, minor_units=FIXTURE_MINOR_UNITS
    )


def _presented_pairs(
    result: spec.OracleResult,
) -> list[tuple[spec.ExactRange, spec.PresentedValues]]:
    figures = result.figures
    pairs = [
        (figures.energy_cost_range, figures.presented_energy_cost),
        (figures.trip_expenses_range, figures.presented_trip_expenses),
        (figures.contribution_range, figures.presented_contribution),
    ]
    pairs += [(scenario.exact, scenario.presented) for scenario in figures.scenarios]
    return pairs


@given(evaluation_cases())
def test_generated_case_is_schema_valid_and_result_conforms(case: EvaluationCase) -> None:
    assert schema_errors("EvaluationRequest", case.request) == []
    result = _evaluate(case)
    assert_conforms_evaluation_result(result.body)


@given(evaluation_cases())
def test_presented_ranges_are_ordered_and_contain_the_exact_range(case: EvaluationCase) -> None:
    for exact, presented in _presented_pairs(_evaluate(case)):
        assert exact.low <= exact.point <= exact.high
        assert presented.low <= presented.point <= presented.high
        assert presented.low <= exact.low
        assert exact.high <= presented.high
        # Outward rounding never moves a bound by a full step or more.
        assert exact.low - presented.low < presented.step
        assert presented.high - exact.high < presented.step
        assert abs(presented.point - exact.point) <= presented.step / 2


@given(evaluation_cases())
def test_contribution_times_divisor_equals_trip_expenses(case: EvaluationCase) -> None:
    figures = _evaluate(case).figures
    assert figures.contribution * figures.divisor == figures.trip_expenses
    assert figures.trip_expenses == figures.energy_cost + figures.additional_total
    for scenario in figures.scenarios:
        assert scenario.exact.point * scenario.divisor == figures.trip_expenses
        assert scenario.divisor == spec.divisor_for(
            scenario.occupant_count, case.request["occupancy"]["cost_sharing_method"]
        )
        assert scenario.divisor >= 1


@given(evaluation_cases())
def test_exact_outputs_are_never_negative(case: EvaluationCase) -> None:
    figures = _evaluate(case).figures
    for value in (
        figures.distance_km,
        figures.consumption_canonical,
        figures.energy_quantity,
        figures.unit_price,
        figures.energy_cost,
        figures.additional_total,
        figures.trip_expenses,
        figures.contribution,
    ):
        assert value >= 0
    for exact, presented in _presented_pairs(_evaluate(case)):
        assert exact.low >= 0
        assert presented.low >= 0


def _strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [text for value in node.values() for text in _strings(value)]
    if isinstance(node, list):
        return [text for value in node for text in _strings(value)]
    return []


@given(evaluation_cases())
def test_output_strings_have_no_exponent_sign_or_negative_zero(case: EvaluationCase) -> None:
    body = _evaluate(case).body
    for section in ("calculation", "estimate"):
        for text in _strings(body[section]):
            if text[:1].isdigit():
                assert spec.DECIMAL_INPUT.fullmatch(text), text
    comparison = body["comparison"]
    if "difference_from_point" in comparison:
        amount = comparison["difference_from_point"]["amount"]
        assert spec.DECIMAL_INPUT.fullmatch(amount.removeprefix("-")), amount
        assert not amount.startswith("+")
        assert not (amount.startswith("-") and set(amount[1:]) <= {"0", "."}), amount


@given(evaluation_cases())
def test_contribution_is_non_increasing_in_occupant_count(case: EvaluationCase) -> None:
    scenarios = _evaluate(case).figures.scenarios
    for fewer, more in itertools.pairwise(scenarios):
        assert more.exact.low <= fewer.exact.low
        assert more.exact.point <= fewer.exact.point
        assert more.exact.high <= fewer.exact.high
        # Spec §8: presented points never increase (presented bounds may, review Q-32).
        assert more.presented.point <= fewer.presented.point


@given(evaluation_cases())
def test_scenario_for_own_occupancy_equals_headline(case: EvaluationCase) -> None:
    result = _evaluate(case)
    count = case.request["occupancy"]["occupant_count"]
    row = result.figures.scenarios[count - spec.OCCUPANT_COUNT_MIN]
    assert row.occupant_count == count
    assert row.presented == result.figures.presented_contribution


def _scaled(text: str, factor: int) -> str | None:
    value = spec.parse_decimal(text) * factor
    return spec.format_exact(value, minimal_places(value)) if is_representable(value) else None


def _with(request: dict[str, Any], path: tuple[str, ...], value: str) -> dict[str, Any]:
    changed = copy.deepcopy(request)
    node = changed
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = value
    changed.pop("advertised_price", None)
    return changed


def _accepted(case: EvaluationCase, request: dict[str, Any]) -> spec.OracleResult | None:
    try:
        return spec.evaluate(
            request, evaluated_at=case.evaluated_at, minor_units=FIXTURE_MINOR_UNITS
        )
    except spec.OracleValidationError:
        return None


DIRECT_CONSUMPTION_UNITS = frozenset({"l_per_100km", "kwh_per_100km", "wh_per_km"})


@given(
    evaluation_cases(),
    st.sampled_from(["distance", "price", "consumption"]),
    st.sampled_from([2, 3, 10]),
)
def test_energy_cost_is_linear(case: EvaluationCase, which: str, factor: int) -> None:
    path = {
        "distance": ("trip", "distance", "value"),
        "price": ("energy_price", "amount"),
        "consumption": ("vehicle", "consumption", "value"),
    }[which]
    node: Any = case.request
    for part in path:
        node = node[part]
    scaled_text = _scaled(node, factor)
    assume(scaled_text is not None)
    assert scaled_text is not None
    base = _evaluate(case).figures
    scaled = _accepted(case, _with(case.request, path, scaled_text))
    assume(scaled is not None)
    assert scaled is not None
    inverse = (
        which == "consumption"
        and case.request["vehicle"]["consumption"]["unit"] not in DIRECT_CONSUMPTION_UNITS
    )
    expected = base.energy_cost / factor if inverse else base.energy_cost * factor
    assert scaled.figures.energy_cost == expected


@given(
    st.fractions(min_value=Fraction(1, 10**6), max_value=Fraction(10**6)),
    st.sampled_from(spec.CONSUMPTION_UNITS),
)
def test_consumption_unit_round_trips_are_exact(value: Fraction, unit: str) -> None:
    canonical = spec.consumption_to_canonical(value, unit)
    assert spec.consumption_from_canonical(canonical, unit) == value
    assert (
        spec.consumption_to_canonical(spec.consumption_from_canonical(value, unit), unit) == value
    )


@given(st.fractions(min_value=Fraction(0), max_value=Fraction(10**6)))
def test_distance_round_trip_is_exact(value: Fraction) -> None:
    km = spec.distance_to_km(value, "mi")
    assert km / spec.MILE_KM == value
    assert spec.distance_to_km(km / spec.MILE_KM, "mi") == km


@given(st.fractions(min_value=Fraction(1, 10**6), max_value=Fraction(10**6)))
def test_mpg_units_differ_by_the_gallon_ratio(value: Fraction) -> None:
    us = spec.consumption_to_canonical(value, "mpg_us")
    imperial = spec.consumption_to_canonical(value, "mpg_imp")
    assert imperial / us == spec.IMPERIAL_GALLON_L / spec.US_GALLON_L


@given(evaluation_cases())
def test_comparison_uses_presented_range_and_exact_difference(case: EvaluationCase) -> None:
    result = _evaluate(case)
    comparison = result.body["comparison"]
    if comparison["status"] != "compared":
        return
    advertised = spec.parse_decimal(case.request["advertised_price"]["amount"])
    presented = result.figures.presented_contribution
    expected = (
        "below_range"
        if advertised < presented.low
        else "above_range"
        if advertised > presented.high
        else "within_range"
    )
    assert comparison["position"] == expected
    minor = FIXTURE_MINOR_UNITS[result.body["currency"]]
    assert comparison["difference_from_point"]["amount"] == spec.format_fixed(
        advertised - result.figures.contribution, minor
    )
