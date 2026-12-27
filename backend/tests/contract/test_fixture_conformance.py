"""Every normative fixture conforms to ``contracts/openapi.yaml`` and the non-schema rules."""

from __future__ import annotations

from typing import Any

import pytest

from tests.contract.conformance import (
    assert_conforms_evaluation_result,
    assert_conforms_problem,
    assert_conforms_reference_data,
    schema_errors,
    schema_validator,
)
from tests.verification.fixture_data import (
    FIXTURE_MINOR_UNITS,
    EvaluationFixture,
    evaluation_fixtures,
    reference_fixture,
)

FIXTURES = evaluation_fixtures()
SUCCESS = [fixture for fixture in FIXTURES if fixture.expected_status == 200]
UNPROCESSABLE = [fixture for fixture in FIXTURES if fixture.expected_status == 422]

# 422 fixtures whose request is already rejected by the JSON Schema. The others are rejected
# only by server-side rules the schema cannot express (ranges after unit conversion, the
# currency table, decimal places per currency, dates relative to the clock, cross-field rules).
SCHEMA_INVALID_REQUESTS = frozenset(
    {"X01", "X02", "X03", "X09", "X10", "X11", "X12", "X13", "X16", "X17", "X18", "X20", "X21"}
    | {"X22", "X23", "X29"}
)
SERVER_RULE_ONLY_REQUESTS = frozenset(
    {"E4", "E6", "X04", "X05", "X06", "X07", "X08", "X14", "X15", "X19"}
    | {"X24", "X25", "X26", "X27", "X28"}
)


def _ids(fixtures: list[EvaluationFixture]) -> list[str]:
    return [fixture.fixture_id for fixture in fixtures]


def test_schema_classification_covers_every_422_fixture() -> None:
    assert set(_ids(UNPROCESSABLE)) == SCHEMA_INVALID_REQUESTS | SERVER_RULE_ONLY_REQUESTS
    assert not SCHEMA_INVALID_REQUESTS & SERVER_RULE_ONLY_REQUESTS


@pytest.mark.parametrize("fixture", SUCCESS, ids=_ids(SUCCESS))
def test_success_fixture_body_conforms(fixture: EvaluationFixture) -> None:
    assert_conforms_evaluation_result(fixture.expected)


@pytest.mark.parametrize("fixture", SUCCESS, ids=_ids(SUCCESS))
def test_success_fixture_request_is_schema_valid(fixture: EvaluationFixture) -> None:
    assert schema_errors("EvaluationRequest", fixture.request) == []


@pytest.mark.parametrize("fixture", UNPROCESSABLE, ids=_ids(UNPROCESSABLE))
def test_validation_fixture_problem_body_conforms(fixture: EvaluationFixture) -> None:
    # Fixtures do not assert type/title/detail (README); add contract-required members.
    body = {"type": "about:blank", "title": "Unprocessable Content", **fixture.expected}
    assert_conforms_problem(body, status=422)


def _pointer_tokens(pointer: str) -> tuple[str, ...]:
    if pointer == "":
        return ()
    return tuple(token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/"))


@pytest.mark.parametrize("fixture", UNPROCESSABLE, ids=_ids(UNPROCESSABLE))
def test_validation_fixture_request_schema_verdict(fixture: EvaluationFixture) -> None:
    errors = list(schema_validator("EvaluationRequest").iter_errors(fixture.request))
    if fixture.fixture_id in SERVER_RULE_ONLY_REQUESTS:
        assert errors == [], [error.message for error in errors]
        return
    assert errors, f"{fixture.fixture_id} should fail the request schema"
    # Each expected error is located at its pointer, or at the parent object for
    # unknown_field / required (JSON Schema reports those on the containing object).
    locations = {tuple(str(part) for part in error.absolute_path) for error in errors}
    for expected in fixture.expected["errors"]:
        tokens = _pointer_tokens(expected["pointer"])
        assert tokens in locations or tokens[:-1] in locations, (
            f"{fixture.fixture_id}: no schema error at or above {expected['pointer']}: {locations}"
        )


def _reference_body_with_currencies() -> dict[str, Any]:
    fixture = reference_fixture()
    body = dict(fixture["expected"])
    body["currencies"] = [
        {"code": code, "minor_units": minor} for code, minor in sorted(FIXTURE_MINOR_UNITS.items())
    ]
    return body


def test_reference_fixture_conforms_with_realistic_currencies() -> None:
    assert_conforms_reference_data(_reference_body_with_currencies())


def test_reference_fixture_placeholder_is_not_a_valid_body() -> None:
    # Guards against a consumer replaying R01 verbatim: the currencies placeholder is a string.
    assert schema_errors("ReferenceData", reference_fixture()["expected"]) != []
