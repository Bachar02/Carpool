"""The conformance harness is not vacuous: it rejects what the contract and spec forbid."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import pytest

from tests.contract.conformance import (
    assert_conforms_evaluation_result,
    assert_conforms_problem,
    assert_conforms_reference_data,
    schema_errors,
)
from tests.verification.fixture_data import (
    FIXTURE_MINOR_UNITS,
    evaluation_fixtures,
    reference_fixture,
)

type Body = dict[str, Any]


def _fixture(fixture_id: str) -> Any:
    return next(fixture for fixture in evaluation_fixtures() if fixture.fixture_id == fixture_id)


def _distance_request(value: object) -> Body:
    request: Body = copy.deepcopy(_fixture("E1").request)
    request["trip"]["distance"]["value"] = value
    return request


@pytest.mark.parametrize(
    "value", ["350\n", " 350", "350 ", "\n350", "1e3", "-5", "٣٥٠", "01", "1."]
)
def test_decimal_pattern_uses_full_match_semantics(value: str) -> None:
    assert schema_errors("EvaluationRequest", _distance_request(value)) != []


@pytest.mark.parametrize("value", ["350", "0", "350.000000", "999999999999.999999"])
def test_decimal_pattern_accepts_valid_strings(value: str) -> None:
    assert schema_errors("EvaluationRequest", _distance_request(value)) == []


@pytest.mark.parametrize("token", ["3.0", "true", '"3"', "null"])
def test_occupant_count_must_be_a_json_integer_token(token: str) -> None:
    request: Body = copy.deepcopy(_fixture("E1").request)
    request["occupancy"]["occupant_count"] = json.loads(token)  # 3.0 decodes to a JSON float
    assert schema_errors("EvaluationRequest", request) != []


@pytest.mark.parametrize(
    "observed_on", ["2026-02-30", "2026-2-03", "20261203", "2026-12-03T00:00:00Z"]
)
def test_date_format_is_checked(observed_on: str) -> None:
    request: Body = copy.deepcopy(_fixture("E1").request)
    request["energy_price"]["observed_on"] = observed_on
    assert schema_errors("EvaluationRequest", request) != []


@pytest.mark.parametrize("retrieved_at", ["2026-12-03", "2026-12-03T25:00:00Z", "yesterday"])
def test_date_time_format_is_checked(retrieved_at: str) -> None:
    request: Body = copy.deepcopy(_fixture("E15").request)
    request["trip"]["distance"]["source"]["retrieved_at"] = retrieved_at
    assert schema_errors("EvaluationRequest", request) != []


def _e1() -> Body:
    body: Body = copy.deepcopy(_fixture("E1").expected)
    return body


def _set(path: str, value: object) -> Callable[[Body], None]:
    def apply(body: Body) -> None:
        *parents, last = path.split("/")
        node: Any = body
        for part in parents:
            node = node[int(part)] if isinstance(node, list) else node[part]
        if isinstance(node, list):
            node[int(last)] = value
        else:
            node[last] = value

    return apply


def _coarse_trip_range(body: Body) -> None:
    # Internally consistent (multiples of 10, 0 dp) but step 10 needs 100 <= high <= 1000.
    body["estimate"]["trip_expenses"].update(
        {"low": "30", "point": "40", "high": "50", "step": "10"}
    )


def _reverse_scenarios(body: Body) -> None:
    body["estimate"]["contribution_by_occupant_count"].reverse()


def _swap_first_assumptions(body: Body) -> None:
    notes = body["assumptions"]
    notes[0], notes[1] = notes[1], notes[0]


def _swap_steps(body: Body) -> None:
    steps = body["calculation"]["steps"]
    steps[0], steps[1] = steps[1], steps[0]


def _drop_scenario(body: Body) -> None:
    body["estimate"]["contribution_by_occupant_count"].pop()


def _add_warning_without_params(body: Body) -> None:
    body["warnings"].append({"code": "official_rating_below_typical_range"})


def _add_unknown_top_level(body: Body) -> None:
    body["advertised_total_all_passengers"] = {"amount": "30.00", "currency": "EUR"}


def _drop_limitation(body: Body) -> None:
    body["limitations"] = [{"code": "no_tolls_included"}]


def _add_stale_factor(body: Body) -> None:
    body["confidence"]["factors"].append("energy_price_stale")


RESULT_MUTATIONS: dict[str, Callable[[Body], None]] = {
    "evaluated_at +00:00": _set("evaluated_at", "2026-12-03T12:00:00+00:00"),
    "evaluated_at fractional seconds": _set("evaluated_at", "2026-12-03T12:00:00.5Z"),
    "evaluated_at impossible": _set("evaluated_at", "2026-13-03T12:00:00Z"),
    "presented low wrong places": _set("estimate/suggested_contribution/low", "12.0"),
    "presented step not a power of ten": _set("estimate/suggested_contribution/step", "2"),
    "presented point not a step multiple": _set("estimate/energy_cost/point", "41.5"),
    "presented low above point": _set("estimate/suggested_contribution/low", "15"),
    "presented step too coarse for high": _coarse_trip_range,
    "range currency differs": _set("estimate/trip_expenses/currency", "USD"),
    "money wrong places": _set("calculation/energy_cost/amount", "40.950"),
    "quantity wrong places": _set("calculation/distance/value", "350.0"),
    "canonical price wrong places": _set("calculation/energy_price_canonical/amount", "1.80"),
    "difference negative zero": _set("comparison/difference_from_point/amount", "-0.00"),
    "difference exponent": _set("comparison/difference_from_point/amount", "1.35e0"),
    "detail amount negative": _set("calculation/trip_expenses/amount", "-40.95"),
    "position inconsistent": _set("comparison/position", "above_range"),
    "scenarios reversed": _reverse_scenarios,
    "scenarios six rows": _drop_scenario,
    "scenario divisor wrong": _set(
        "estimate/contribution_by_occupant_count/0/cost_sharing_divisor", 1
    ),
    "occupancy divisor wrong": _set("inputs_used/occupancy/cost_sharing_divisor", 2),
    "occupant_count float": _set("inputs_used/occupancy/occupant_count", json.loads("3.0")),
    "assumptions out of order": _swap_first_assumptions,
    "steps out of order": _swap_steps,
    "warning without params": _add_warning_without_params,
    "removed field reintroduced": _add_unknown_top_level,
    "operating-cost limitation missing": _drop_limitation,
    "confidence level ignores cap": _add_stale_factor,
    "confidence level wrong": _set("confidence/level", "high"),
    "currency differs from energy price": _set("currency", "USD"),
}


def test_unmutated_body_conforms() -> None:
    assert_conforms_evaluation_result(_e1())


@pytest.mark.parametrize("mutation", list(RESULT_MUTATIONS), ids=list(RESULT_MUTATIONS))
def test_result_mutation_is_rejected(mutation: str) -> None:
    body = _e1()
    RESULT_MUTATIONS[mutation](body)
    with pytest.raises(AssertionError):
        assert_conforms_evaluation_result(body)


def test_problem_with_duplicate_pointer_is_rejected() -> None:
    body = {
        "type": "about:blank",
        "title": "Unprocessable Content",
        "status": 422,
        "code": "validation_failed",
        "errors": [
            {"pointer": "/trip/distance/value", "code": "invalid_decimal"},
            {"pointer": "/trip/distance/value", "code": "value_out_of_range"},
        ],
    }
    with pytest.raises(AssertionError):
        assert_conforms_problem(body, status=422)


def test_problem_status_must_match_http_status() -> None:
    body = {
        "type": "about:blank",
        "title": "Bad Request",
        "status": 400,
        "code": "malformed_request",
    }
    assert_conforms_problem(body, status=400)
    with pytest.raises(AssertionError):
        assert_conforms_problem(body, status=422)


def test_reference_data_bound_with_one_decimal_is_rejected() -> None:
    body: Body = copy.deepcopy(reference_fixture()["expected"])
    body["currencies"] = [
        {"code": code, "minor_units": m} for code, m in FIXTURE_MINOR_UNITS.items()
    ]
    assert_conforms_reference_data(body)
    body["consumption_units"][2]["typical_max"] = "117.6"
    with pytest.raises(AssertionError):
        assert_conforms_reference_data(body)
