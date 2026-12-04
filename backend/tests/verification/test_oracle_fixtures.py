"""The independent oracle reproduces every normative fixture (testing doc §2, plan §6).

200 fixtures: exact JSON equality of the full body. 422 fixtures: status, code and the set of
``{pointer, code}`` pairs. R01: exact equality on every field except ``currencies``.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.verification.fixture_data import (
    EXCLUDED_CURRENCIES,
    EXPECTED_EVALUATION_FIXTURE_COUNT,
    EXPECTED_EVALUATION_FIXTURE_IDS,
    FIXTURE_MINOR_UNITS,
    REFERENCE_FIXTURE_ID,
    EvaluationFixture,
    all_fixture_files,
    evaluation_fixtures,
    reference_fixture,
)
from tests.verification.oracle import (
    OracleValidationError,
    build_reference_data,
    evaluate,
)

FIXTURES = evaluation_fixtures()


def _differences(expected: object, actual: object, path: str = "") -> list[str]:
    """Located differences, for readable failure messages (type-strict: 1 != True != "1")."""
    if type(expected) is not type(actual):
        return [f"{path or '/'}: expected {expected!r}, oracle {actual!r}"]
    if isinstance(expected, dict) and isinstance(actual, dict):
        found: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            if key not in actual:
                found.append(f"{path}/{key}: missing in oracle output")
            elif key not in expected:
                found.append(f"{path}/{key}: unexpected in oracle output")
            else:
                found += _differences(expected[key], actual[key], f"{path}/{key}")
        return found
    if isinstance(expected, list) and isinstance(actual, list):
        found = []
        if len(expected) != len(actual):
            found.append(f"{path}: length expected {len(expected)}, oracle {len(actual)}")
        for index, (left, right) in enumerate(zip(expected, actual, strict=False)):
            found += _differences(left, right, f"{path}/{index}")
        return found
    return [] if expected == actual else [f"{path}: expected {expected!r}, oracle {actual!r}"]


def test_fixture_inventory_is_complete() -> None:
    ids = [fixture.fixture_id for fixture in FIXTURES]
    assert len(ids) == EXPECTED_EVALUATION_FIXTURE_COUNT
    assert len(set(ids)) == len(ids), "duplicate fixture ids"
    assert set(ids) == EXPECTED_EVALUATION_FIXTURE_IDS
    # 54 evaluation fixtures + R01, and nothing else in the directory.
    assert len(all_fixture_files()) == EXPECTED_EVALUATION_FIXTURE_COUNT + 1
    assert reference_fixture()["id"] == REFERENCE_FIXTURE_ID


def test_fixture_status_split_matches_readme() -> None:
    statuses = {fixture.fixture_id: fixture.expected_status for fixture in FIXTURES}
    unprocessable = {fid for fid, status in statuses.items() if status == 422}
    assert unprocessable == {"E4", "E6"} | {f"X{n:02d}" for n in range(1, 24)}
    assert all(status in {200, 422} for status in statuses.values())


@pytest.mark.parametrize("fixture", FIXTURES, ids=[f.fixture_id for f in FIXTURES])
def test_oracle_reproduces_fixture(fixture: EvaluationFixture) -> None:
    if fixture.expected_status == 200:
        result = evaluate(
            fixture.request, evaluated_at=fixture.evaluated_at, minor_units=FIXTURE_MINOR_UNITS
        )
        differences = _differences(fixture.expected, result.body)
        assert not differences, "\n".join(differences)
        assert result.body == fixture.expected
        return

    assert fixture.expected_status == 422
    assert fixture.expected["status"] == 422
    assert fixture.expected["code"] == "validation_failed"
    with pytest.raises(OracleValidationError) as raised:
        evaluate(
            fixture.request, evaluated_at=fixture.evaluated_at, minor_units=FIXTURE_MINOR_UNITS
        )
    expected_errors = {(error["pointer"], error["code"]) for error in fixture.expected["errors"]}
    assert len(expected_errors) == len(fixture.expected["errors"]), "duplicate expected errors"
    assert raised.value.errors == expected_errors


def test_oracle_reproduces_reference_data_except_currencies() -> None:
    fixture = reference_fixture()
    expected: dict[str, Any] = fixture["expected"]
    built = build_reference_data(FIXTURE_MINOR_UNITS)
    assert set(built) == set(expected)
    for key, value in expected.items():
        if key == "currencies":
            continue
        differences = _differences(value, built[key], f"/{key}")
        assert not differences, "\n".join(differences)


def test_reference_fixture_currency_expectations_agree_with_iso_test_data() -> None:
    fixture = reference_fixture()
    subset = {
        entry["code"]: entry["minor_units"] for entry in fixture["expected_currencies_subset"]
    }
    for code, minor_units in subset.items():
        assert FIXTURE_MINOR_UNITS[code] == minor_units, code
    assert set(fixture["excluded_currencies"]) == EXCLUDED_CURRENCIES
    assert not set(FIXTURE_MINOR_UNITS) & EXCLUDED_CURRENCIES
