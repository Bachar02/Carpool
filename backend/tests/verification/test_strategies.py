"""The generators are sound (valid cases are valid, invalid cases carry the right errors) and
actually reach the boundaries they are meant to bias toward."""

from __future__ import annotations

import datetime as dt
from fractions import Fraction

import pytest
from hypothesis import HealthCheck, find, given, settings
from hypothesis import strategies as st

from tests.contract.conformance import schema_errors
from tests.verification import oracle as spec
from tests.verification.fixture_data import FIXTURE_MINOR_UNITS
from tests.verification.strategies import (
    ERROR_CODES,
    EvaluationCase,
    InvalidCase,
    evaluation_cases,
    invalid_cases,
    multi_error_cases,
    phase3_suppressed_cases,
)


def _oracle_errors(case: InvalidCase) -> frozenset[tuple[str, str]]:
    with pytest.raises(spec.OracleValidationError) as raised:
        spec.evaluate(case.request, evaluated_at=case.evaluated_at, minor_units=FIXTURE_MINOR_UNITS)
    return raised.value.errors


@pytest.mark.parametrize("code", ERROR_CODES)
@settings(suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow])
@given(data=st.data())
def test_invalid_case_errors_match_oracle(code: str, data: st.DataObject) -> None:
    case = data.draw(invalid_cases(code))
    assert _oracle_errors(case) == case.expected_errors, case.description


@settings(suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow])
@given(invalid_cases())
def test_any_invalid_case_errors_match_oracle(case: InvalidCase) -> None:
    assert _oracle_errors(case) == case.expected_errors, case.description


@settings(suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow])
@given(multi_error_cases())
def test_all_field_errors_are_reported(case: InvalidCase) -> None:
    assert len(case.expected_errors) >= 2
    assert _oracle_errors(case) == case.expected_errors, case.description


@settings(suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow])
@given(phase3_suppressed_cases())
def test_cross_field_checks_are_skipped_after_field_errors(case: InvalidCase) -> None:
    assert _oracle_errors(case) == case.expected_errors, case.description


@given(evaluation_cases())
def test_valid_cases_are_accepted(case: EvaluationCase) -> None:
    assert case.evaluated_at.tzinfo is not None
    assert schema_errors("EvaluationRequest", case.request) == []
    spec.evaluate(case.request, evaluated_at=case.evaluated_at, minor_units=FIXTURE_MINOR_UNITS)


# ----------------------------------------------------------------- the bias reaches boundaries
REACH = settings(
    max_examples=5000,
    database=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
    deadline=None,
)


def _reaches(predicate_name: str, predicate: object) -> None:
    assert callable(predicate)
    find(evaluation_cases(), predicate, settings=REACH)  # raises NoSuchExample if unreachable
    del predicate_name


def _figures(case: EvaluationCase) -> spec.ExactFigures:
    return spec.evaluate(
        case.request, evaluated_at=case.evaluated_at, minor_units=FIXTURE_MINOR_UNITS
    ).figures


def _is_power_of_ten(value: Fraction) -> bool:
    return value > 0 and Fraction(10) ** spec.decade_exponent(value) == value


def test_reaches_contribution_high_exactly_on_a_decade_edge() -> None:
    _reaches("decade", lambda case: _is_power_of_ten(_figures(case).contribution_range.high))


def test_reaches_contribution_point_exactly_half_a_step() -> None:
    def half_step(case: EvaluationCase) -> bool:
        figures = _figures(case)
        step = figures.presented_contribution.step
        return (figures.contribution / step - Fraction(1, 2)).denominator == 1

    _reaches("half step", half_step)


def test_reaches_advertised_exactly_on_presented_high() -> None:
    def on_high(case: EvaluationCase) -> bool:
        advertised = case.request.get("advertised_price")
        if advertised is None or advertised["currency"] != case.request["energy_price"]["currency"]:
            return False
        return (
            spec.parse_decimal(advertised["amount"]) == _figures(case).presented_contribution.high
        )

    _reaches("advertised on high", on_high)


def _age(case: EvaluationCase) -> int | None:
    observed = case.request["energy_price"].get("observed_on")
    if observed is None:
        return None
    return (case.evaluated_at.astimezone(dt.UTC).date() - dt.date.fromisoformat(observed)).days


@pytest.mark.parametrize("age", [31, 32, -1])
def test_reaches_staleness_and_future_edges(age: int) -> None:
    _reaches(f"age {age}", lambda case: _age(case) == age)


def test_reaches_typical_range_edge_in_mpg_us() -> None:
    _reaches(
        "117.60 mpg_us",
        lambda case: (
            case.request["vehicle"]["consumption"]["unit"] == "mpg_us"
            and spec.parse_decimal(case.request["vehicle"]["consumption"]["value"])
            in {Fraction("117.60"), Fraction("117.61")}
        ),
    )


def test_reaches_every_currency_exponent() -> None:
    for minor in (0, 2, 3):
        _reaches(
            f"minor {minor}",
            lambda case, minor=minor: (
                FIXTURE_MINOR_UNITS[case.request["energy_price"]["currency"]] == minor
            ),
        )


def test_reaches_utc_midnight() -> None:
    _reaches("midnight", lambda case: case.evaluated_at.time() == dt.time(0, 0, 0))
