"""Strict-mode and precedence behaviour beyond the fixtures (calculation-spec §5, ADR-0004 §8)."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import base_request, post_json


def errors_of(response: Any) -> set[tuple[str, str]]:
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["code"] == "validation_failed"
    return {(e["pointer"], e["code"]) for e in body["errors"]}


def mutated(path: list[str | int], value: object) -> dict[str, Any]:
    request = copy.deepcopy(base_request())
    target: Any = request
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return request


def without(path: list[str]) -> dict[str, Any]:
    request = copy.deepcopy(base_request())
    target: Any = request
    for key in path[:-1]:
        target = target[key]
    del target[path[-1]]
    return request


# ---------------------------------------------------------------- Pydantic strict mode


@pytest.mark.parametrize("value", [3.0, "3", True, 3.5, None, [3]])
def test_occupant_count_rejects_non_integer_tokens(client: TestClient, value: object) -> None:
    response = post_json(client, mutated(["occupancy", "occupant_count"], value))
    assert errors_of(response) == {("/occupancy/occupant_count", "invalid_type")}


@pytest.mark.parametrize("value", [350, 350.0, True, ["350"], {"v": "350"}])
def test_decimal_fields_reject_non_strings(client: TestClient, value: object) -> None:
    response = post_json(client, mutated(["trip", "distance", "value"], value))
    assert errors_of(response) == {("/trip/distance/value", "invalid_type")}


@pytest.mark.parametrize(
    "text",
    [
        "350\n", " 350", "350 ", "3.5e2", "-5", "+5", "1,5", "350.", ".5", "0350", "00",
        "1234567890123", "1.1234567", "", "١٢", "NaN", "Infinity", "0x10", "3_50",
    ],
)  # fmt: skip
def test_decimal_fields_require_full_pattern_match(client: TestClient, text: str) -> None:
    response = post_json(client, mutated(["trip", "distance", "value"], text))
    assert errors_of(response) == {("/trip/distance/value", "invalid_decimal")}


def test_largest_decimal_syntax_is_accepted_then_range_checked(client: TestClient) -> None:
    response = post_json(client, mutated(["trip", "distance", "value"], "999999999999.999999"))
    assert errors_of(response) == {("/trip/distance/value", "value_out_of_range")}


def test_enum_with_unknown_string_is_unsupported_value(client: TestClient) -> None:
    response = post_json(client, mutated(["trip", "distance", "unit"], "nm"))
    assert errors_of(response) == {("/trip/distance/unit", "unsupported_value")}


def test_enum_with_lone_surrogate_string_is_unsupported_value(client: TestClient) -> None:
    # json.dumps escapes it as \ud800: valid JSON, a string that is not an enum value (Q-98).
    response = post_json(client, mutated(["trip", "distance", "unit"], "\ud800"))
    assert errors_of(response) == {("/trip/distance/unit", "unsupported_value")}


@pytest.mark.parametrize("value", [5, True, None, ["km"]])
def test_enum_with_non_string_is_invalid_type(client: TestClient, value: object) -> None:
    response = post_json(client, mutated(["trip", "distance", "unit"], value))
    assert errors_of(response) == {("/trip/distance/unit", "invalid_type")}


@pytest.mark.parametrize(
    ("path", "pointer"),
    [
        (["advertised_price"], "/advertised_price"),
        (["additional_expenses"], "/additional_expenses"),
        (["energy_price", "observed_on"], "/energy_price/observed_on"),
        (["trip"], "/trip"),
        (["energy_price", "source", "provider_id"], "/energy_price/source/provider_id"),
    ],
)
def test_null_is_never_accepted(client: TestClient, path: list[str | int], pointer: str) -> None:
    request = mutated(path, None)
    if pointer.endswith("provider_id"):
        request["energy_price"]["source"]["kind"] = "provider"
        request["energy_price"]["source"]["retrieved_at"] = "2026-12-03T11:00:00Z"
    assert errors_of(post_json(client, request)) == {(pointer, "invalid_type")}


def test_missing_required_object_reports_required(client: TestClient) -> None:
    assert errors_of(post_json(client, without(["trip"]))) == {("/trip", "required")}


def test_unknown_nested_field_is_reported_at_its_pointer(client: TestClient) -> None:
    response = post_json(client, mutated(["vehicle", "consumption", "colour"], "red"))
    assert errors_of(response) == {("/vehicle/consumption/colour", "unknown_field")}


def test_unknown_field_name_is_escaped_in_pointer(client: TestClient) -> None:
    response = post_json(client, mutated(["a/b~c"], 1))
    assert errors_of(response) == {("/a~1b~0c", "unknown_field")}


def test_provider_source_requires_provider_fields(client: TestClient) -> None:
    response = post_json(client, mutated(["trip", "distance", "source"], {"kind": "provider"}))
    assert errors_of(response) == {
        ("/trip/distance/source/provider_id", "required"),
        ("/trip/distance/source/retrieved_at", "required"),
    }


@pytest.mark.parametrize(
    "retrieved_at", ["2026-12-03", "2026-12-03T25:00:00Z", "yesterday", "2026-12-03T11:00:00"]
)
def test_malformed_retrieved_at_is_invalid_type(client: TestClient, retrieved_at: str) -> None:
    source = {"kind": "provider", "provider_id": "mock_router", "retrieved_at": retrieved_at}
    response = post_json(client, mutated(["trip", "distance", "source"], source))
    assert errors_of(response) == {("/trip/distance/source/retrieved_at", "invalid_type")}


@pytest.mark.parametrize("provider_id", ["Mock", "a b", "x" * 65, ""])
def test_malformed_provider_id_is_invalid_type(client: TestClient, provider_id: str) -> None:
    source = {"kind": "provider", "provider_id": provider_id, "retrieved_at": "2026-12-03T11:00Z"}
    source["retrieved_at"] = "2026-12-03T11:00:00+01:00"
    response = post_json(client, mutated(["trip", "distance", "source"], source))
    assert errors_of(response) == {("/trip/distance/source/provider_id", "invalid_type")}


def test_retrieved_at_on_user_source_is_unknown_field(client: TestClient) -> None:
    source = {"kind": "user_entered", "retrieved_at": "2026-12-03T11:00:00Z"}
    response = post_json(client, mutated(["energy_price", "source"], source))
    assert errors_of(response) == {("/energy_price/source/retrieved_at", "unknown_field")}


@pytest.mark.parametrize("currency", ["eur", "EURO", "ZZZ", "XAU", "CLF"])
def test_unsupported_currency_codes(client: TestClient, currency: str) -> None:
    response = post_json(client, mutated(["energy_price", "currency"], currency))
    assert errors_of(response) == {("/energy_price/currency", "unknown_currency")}


@pytest.mark.parametrize("observed_on", ["2026-12-3", "2026/12/03", "20261203", "2026-13-01"])
def test_malformed_observed_on_is_invalid_type(client: TestClient, observed_on: str) -> None:
    response = post_json(client, mutated(["energy_price", "observed_on"], observed_on))
    assert errors_of(response) == {("/energy_price/observed_on", "invalid_type")}


# ---------------------------------------------------------------- phases and precedence


def test_phase_two_still_runs_on_fields_valid_in_phase_one(client: TestClient) -> None:
    request = mutated(["advertised_price", "currency"], "ZZZ")
    request["trip"]["distance"]["value"] = "20001"
    request["occupancy"]["occupant_count"] = 12
    assert errors_of(post_json(client, request)) == {
        ("/advertised_price/currency", "unknown_currency"),
        ("/trip/distance/value", "value_out_of_range"),
        ("/occupancy/occupant_count", "value_out_of_range"),
    }


def test_distance_range_skipped_when_unit_invalid(client: TestClient) -> None:
    request = mutated(["trip", "distance", "unit"], "nm")
    request["trip"]["distance"]["value"] = "30000"
    assert errors_of(post_json(client, request)) == {("/trip/distance/unit", "unsupported_value")}


def test_phase_three_skipped_when_phase_two_fails(client: TestClient) -> None:
    request = mutated(["vehicle", "energy_type"], "electricity")  # unit now incompatible
    request["energy_price"]["amount"] = "10000000.000001"
    assert errors_of(post_json(client, request)) == {("/energy_price/amount", "value_out_of_range")}


def test_both_units_incompatible_and_consumption_range_skipped(client: TestClient) -> None:
    request = mutated(["vehicle", "energy_type"], "electricity")
    request["vehicle"]["consumption"]["value"] = "0"
    assert errors_of(post_json(client, request)) == {
        ("/vehicle/consumption/unit", "unit_incompatible_with_energy_type"),
        ("/energy_price/per_unit", "unit_incompatible_with_energy_type"),
    }


def test_phase_values_are_not_ranged_in_a_unit_that_does_not_fit(client: TestClient) -> None:
    body = base_request()
    body["vehicle"]["energy_type"] = "electricity"
    body["energy_price"]["per_unit"] = "kwh"
    body["vehicle"]["consumption_basis"] = "official_rating"
    phases = dict.fromkeys(("low", "medium", "high", "extra_high"), "0")
    body["vehicle"]["official_rating"] = {"cycle": "wltp", "phases": phases}
    assert errors_of(post_json(client, body)) == {
        ("/vehicle/consumption/unit", "unit_incompatible_with_energy_type")
    }


def test_price_unit_incompatible_alone_still_checks_consumption_range(client: TestClient) -> None:
    request = mutated(["energy_price", "per_unit"], "kwh")
    request["vehicle"]["consumption"]["value"] = "100.01"
    assert errors_of(post_json(client, request)) == {
        ("/energy_price/per_unit", "unit_incompatible_with_energy_type"),
        ("/vehicle/consumption/value", "value_out_of_range"),
    }


@pytest.mark.parametrize(("value", "ok"), [("0.5", True), ("0.499999", False), ("100", True)])
def test_liquid_hard_consumption_bounds_are_inclusive(
    client: TestClient, value: str, *, ok: bool
) -> None:
    response = post_json(client, mutated(["vehicle", "consumption", "value"], value))
    if ok:
        assert response.status_code == 200
    else:
        assert errors_of(response) == {("/vehicle/consumption/value", "value_out_of_range")}


def test_advertised_out_of_range_wins_over_decimal_places(client: TestClient) -> None:
    response = post_json(client, mutated(["advertised_price", "amount"], "1000000000.001"))
    assert errors_of(response) == {("/advertised_price/amount", "value_out_of_range")}


def test_expense_decimal_places_follow_expense_currency(client: TestClient) -> None:
    request = base_request()
    request["energy_price"]["currency"] = "JPY"
    request["energy_price"]["amount"] = "180"
    request["advertised_price"] = {"amount": "1500", "currency": "JPY"}
    request["additional_expenses"] = [
        {"kind": "toll", "amount": "100.5", "currency": "JPY", "source": {"kind": "user_entered"}},
        {"kind": "toll", "amount": "100.00", "currency": "JPY", "source": {"kind": "user_entered"}},
    ]
    assert errors_of(post_json(client, request)) == {
        ("/additional_expenses/0/amount", "too_many_decimal_places")
    }


def test_expense_amount_range(client: TestClient) -> None:
    request = base_request()
    request["additional_expenses"] = [
        {"kind": "other", "amount": "1000000001", "currency": "EUR", "source": {"kind": "user_entered"}}
    ]  # fmt: skip
    assert errors_of(post_json(client, request)) == {
        ("/additional_expenses/0/amount", "value_out_of_range")
    }


def test_too_many_items_with_other_errors(client: TestClient) -> None:
    request = base_request()
    request["additional_expenses"] = [{"kind": "bogus"}] * 11
    request["occupancy"]["occupant_count"] = 1
    assert errors_of(post_json(client, request)) == {
        ("/additional_expenses", "too_many_items"),
        ("/occupancy/occupant_count", "value_out_of_range"),
    }


def test_expenses_not_a_list_is_invalid_type(client: TestClient) -> None:
    response = post_json(client, mutated(["additional_expenses"], {"kind": "toll"}))
    assert errors_of(response) == {("/additional_expenses", "invalid_type")}


def test_expense_item_errors_are_reported_per_item(client: TestClient) -> None:
    request = base_request()
    request["additional_expenses"] = [
        5,
        {"kind": "toll", "amount": "1", "currency": "EUR", "source": {"kind": "provider"}},
    ]
    assert errors_of(post_json(client, request)) == {
        ("/additional_expenses/0", "invalid_type"),
        ("/additional_expenses/1/source/provider_id", "required"),
        ("/additional_expenses/1/source/retrieved_at", "required"),
    }


def test_huge_integer_occupant_count_is_out_of_range(client: TestClient) -> None:
    response = post_json(client, mutated(["occupancy", "occupant_count"], 10**30))
    assert errors_of(response) == {("/occupancy/occupant_count", "value_out_of_range")}


def test_error_bodies_never_echo_submitted_values(client: TestClient) -> None:
    marker = "SECRET-VALUE-4711"
    request = mutated(["trip", "distance", "value"], marker)
    request[marker] = marker
    response = post_json(client, request)
    assert response.status_code == 422
    # The unknown field's *name* is part of its pointer by design; its value never appears.
    body = response.text.replace(f"/{marker}", "")
    assert marker not in body
