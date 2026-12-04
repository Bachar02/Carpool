"""Black-box differential tests: the HTTP API against the independent oracle (Agent 5, wave 2).

The API is driven only through ``create_app`` (``carpool_eval.main``) and ``load_settings``
(``carpool_eval.config``), the composition seam. Nothing else from ``carpool_eval`` is
imported; the oracle and the strategies never import it (``test_oracle_units`` guards this).

Expectations are exact: the full body for 200, the ``{pointer, code}`` set for 422. Every
live body is also checked with the contract-conformance harness. The server uses the real
ISO 4217 table (Agent 4); the oracle uses the same table derived independently from the raw
CSV with the spec §5.5 exclusions (``supported_minor_units``).

Reproducibility: run with ``HYPOTHESIS_PROFILE=ci`` (``derandomize=True`` in
``tests/conftest.py``), so the generated examples are a fixed function of each test.
"""

from __future__ import annotations

import datetime as dt
import json
from functools import cache
from typing import Any

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock
from tests.contract.conformance import (
    assert_conforms_evaluation_result,
    assert_conforms_problem,
    assert_conforms_reference_data,
)
from tests.verification import oracle as spec
from tests.verification.fixture_data import (
    EvaluationFixture,
    evaluation_fixtures,
    reference_fixture,
    supported_minor_units,
)
from tests.verification.strategies import (
    ERROR_CODES,
    EvaluationCase,
    InvalidCase,
    evaluation_cases,
    invalid_cases,
    multi_error_cases,
    phase3_suppressed_cases,
)

TABLE = supported_minor_units()
JSON_HEADERS = {"content-type": "application/json"}
GENERATION = settings(suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow])


@cache
def _settings() -> Any:
    return load_settings({"CARPOOL_ENV": "test"})


def client_at(evaluated_at: dt.datetime) -> TestClient:
    app = create_app(settings=_settings(), clock=fixed_clock(evaluated_at))
    return TestClient(app, raise_server_exceptions=False)


def post(evaluated_at: dt.datetime, request: object) -> Any:
    # json.dumps keeps JSON float tokens (3.0) and escapes non-ASCII, as a client would send.
    body = json.dumps(request).encode("utf-8")
    return client_at(evaluated_at).post("/v1/evaluations", content=body, headers=JSON_HEADERS)


def _differences(expected: object, actual: object, path: str = "") -> list[str]:
    if type(expected) is not type(actual):
        return [f"{path or '/'}: oracle {expected!r}, api {actual!r}"]
    if isinstance(expected, dict) and isinstance(actual, dict):
        found: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            if key not in actual or key not in expected:
                found.append(f"{path}/{key}: present in only one body")
            else:
                found += _differences(expected[key], actual[key], f"{path}/{key}")
        return found
    if isinstance(expected, list) and isinstance(actual, list):
        found = [] if len(expected) == len(actual) else [f"{path}: lengths differ"]
        for index, (left, right) in enumerate(zip(expected, actual, strict=False)):
            found += _differences(left, right, f"{path}/{index}")
        return found
    return [] if expected == actual else [f"{path}: oracle {expected!r}, api {actual!r}"]


def assert_api_matches_oracle_success(evaluated_at: dt.datetime, request: dict[str, Any]) -> None:
    expected = spec.evaluate(request, evaluated_at=evaluated_at, minor_units=TABLE).body
    response = post(evaluated_at, request)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    differences = _differences(expected, body)
    assert not differences, "\n".join(differences[:20])
    assert body == expected
    assert_conforms_evaluation_result(body)


def _api_errors(response: Any) -> frozenset[tuple[str, str]]:
    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert_conforms_problem(body, status=422)
    assert body["code"] == "validation_failed"
    return frozenset((error["pointer"], error["code"]) for error in body["errors"])


def assert_api_matches_oracle_rejection(case: InvalidCase) -> None:
    with pytest.raises(spec.OracleValidationError) as raised:
        spec.evaluate(case.request, evaluated_at=case.evaluated_at, minor_units=TABLE)
    assert raised.value.errors == case.expected_errors, case.description
    actual = _api_errors(post(case.evaluated_at, case.request))
    assert actual == case.expected_errors, (
        f"{case.description}\n  only api: {sorted(actual - case.expected_errors)}"
        f"\n  only oracle: {sorted(case.expected_errors - actual)}"
    )


# ----------------------------------------------------------------- normative fixtures
FIXTURES = evaluation_fixtures()


@pytest.mark.parametrize("fixture", FIXTURES, ids=[f.fixture_id for f in FIXTURES])
def test_api_and_oracle_agree_on_fixture(fixture: EvaluationFixture) -> None:
    if fixture.expected_status == 200:
        assert_api_matches_oracle_success(fixture.evaluated_at, fixture.request)
        assert post(fixture.evaluated_at, fixture.request).json() == fixture.expected
        return
    expected = {(error["pointer"], error["code"]) for error in fixture.expected["errors"]}
    assert _api_errors(post(fixture.evaluated_at, fixture.request)) == expected


# ----------------------------------------------------------------- generated cases
@GENERATION
@given(evaluation_cases(minor_units=TABLE))
def test_api_matches_oracle_on_valid_requests(case: EvaluationCase) -> None:
    assert_api_matches_oracle_success(case.evaluated_at, case.request)


@pytest.mark.parametrize("code", ERROR_CODES)
@settings(GENERATION, max_examples=75)
@given(data=st.data())
def test_api_matches_oracle_per_error_code(code: str, data: st.DataObject) -> None:
    assert_api_matches_oracle_rejection(data.draw(invalid_cases(code, minor_units=TABLE)))


@settings(GENERATION, max_examples=150)
@given(invalid_cases(minor_units=TABLE))
def test_api_matches_oracle_on_any_invalid_request(case: InvalidCase) -> None:
    assert_api_matches_oracle_rejection(case)


@settings(GENERATION, max_examples=150)
@given(multi_error_cases(minor_units=TABLE))
def test_api_reports_every_field_error(case: InvalidCase) -> None:
    assert_api_matches_oracle_rejection(case)


@settings(GENERATION, max_examples=150)
@given(phase3_suppressed_cases(minor_units=TABLE))
def test_api_skips_cross_field_checks_after_field_errors(case: InvalidCase) -> None:
    assert_api_matches_oracle_rejection(case)


# ----------------------------------------------------------------- reference data and health
def test_reference_endpoint_matches_oracle() -> None:
    response = client_at(dt.datetime(2026, 12, 3, 12, tzinfo=dt.UTC)).get("/v1/reference")
    assert response.status_code == 200
    body = response.json()
    assert_conforms_reference_data(body)
    expected = spec.build_reference_data(TABLE)
    for key, value in expected.items():
        if key != "currencies":
            assert body[key] == value, key
    served = {(entry["code"], entry["minor_units"]) for entry in body["currencies"]}
    assert served == set(TABLE.items())
    assert set(body) == set(expected)
    # R01's normative currency expectations hold for the live body.
    fixture = reference_fixture()
    for entry in fixture["expected_currencies_subset"]:
        assert (entry["code"], entry["minor_units"]) in served
    assert not {code for code, _ in served} & set(fixture["excluded_currencies"])


def test_health_is_ok() -> None:
    response = client_at(dt.datetime(2026, 12, 3, 12, tzinfo=dt.UTC)).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
