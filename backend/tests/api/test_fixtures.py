"""Every contract fixture through the HTTP API (M1 plan §6: 100 % pass, exact equality)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.api.conftest import (
    FIXTURE_DIR,
    ClientFactory,
    evaluation_fixture_paths,
    load_fixture,
    parse_timestamp,
    post_json,
)

FIXTURES = evaluation_fixture_paths()


def test_fixture_set_is_complete() -> None:
    assert len(FIXTURES) == 54
    assert (FIXTURE_DIR / "r01-reference-data.json").is_file()


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_evaluation_fixture_reproduced_exactly(make_client: ClientFactory, path: Path) -> None:
    fixture = load_fixture(path)
    client = make_client(parse_timestamp(fixture["evaluated_at"]))
    response = post_json(client, fixture["request"])

    assert response.status_code == fixture["expected_status"]
    body = response.json()
    expected = fixture["expected"]
    if fixture["expected_status"] == 200:
        assert response.headers["content-type"] == "application/json"
        assert body == expected
    else:
        assert response.headers["content-type"] == "application/problem+json"
        assert body["status"] == expected["status"]
        assert body["code"] == expected["code"]
        got = {(e["pointer"], e["code"]) for e in body["errors"]}
        want = {(e["pointer"], e["code"]) for e in expected["errors"]}
        assert got == want
        assert len(body["errors"]) == len(got)  # at most one error per pointer


def test_reference_fixture_r01(make_client: ClientFactory) -> None:
    fixture = load_fixture(FIXTURE_DIR / "r01-reference-data.json")
    response = make_client(parse_timestamp("2026-12-03T12:00:00Z")).get(fixture["path"])
    assert response.status_code == fixture["expected_status"]
    body = response.json()
    expected = dict(fixture["expected"])

    currencies = {item["code"]: item["minor_units"] for item in body.pop("currencies")}
    expected.pop("currencies")
    assert body == expected
    for item in fixture["expected_currencies_subset"]:
        assert currencies[item["code"]] == item["minor_units"]
    for code in fixture["excluded_currencies"]:
        assert code not in currencies
    assert all(0 <= units <= 3 for units in currencies.values())
