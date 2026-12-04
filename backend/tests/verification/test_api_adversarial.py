"""Adversarial black-box tests of the M1 API (Agent 5 review, docs/reviews/M1-quality-review.md).

Only the composition seam is imported from the application. Known defects are recorded as
``xfail(strict=True)`` with their finding number: when a fix lands, the test starts passing,
strict mode turns that into a failure, and the marker must be removed. Assertions state the
required behaviour; they are never weakened to match the implementation.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import logging
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock
from tests.contract.conformance import assert_conforms_evaluation_result, assert_conforms_problem
from tests.verification import oracle as spec
from tests.verification.fixture_data import evaluation_fixtures, supported_minor_units

NOW = dt.datetime(2026, 12, 3, 12, 0, 0, tzinfo=dt.UTC)
JSON_HEADERS = {"content-type": "application/json"}
SECURITY_HEADERS = (
    "content-security-policy",
    "x-content-type-options",
    "referrer-policy",
    "x-frame-options",
    "cache-control",
    "x-request-id",
)
REQUEST_LOGGER = "carpool_eval.request"  # ADR-0005 request log (name read from main.py)
TABLE = supported_minor_units()


def make_client(clock: Callable[[], dt.datetime] | None = None) -> TestClient:
    app = create_app(
        settings=load_settings({"CARPOOL_ENV": "test"}),
        clock=clock if clock is not None else fixed_clock(NOW),
    )
    return TestClient(app, raise_server_exceptions=False)


def base_request() -> dict[str, Any]:
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E1")
    request: dict[str, Any] = copy.deepcopy(fixture.request)
    return request


def post_raw(client: TestClient, body: bytes) -> Any:
    return client.post("/v1/evaluations", content=body, headers=JSON_HEADERS)


def assert_security_headers(response: Any) -> None:
    missing = [name for name in SECURITY_HEADERS if name not in response.headers]
    assert not missing, f"status {response.status_code} lacks {missing}"
    assert not any(name.lower().startswith("access-control-") for name in response.headers)


# ----------------------------------------------------------------- 500 handling, Q-55 and Q-56
# Q-55 resolved: SecurityMiddleware is the last-resort handler, so 500s carry its headers.
def test_internal_error_response_carries_security_headers() -> None:
    def broken_clock() -> dt.datetime:
        raise RuntimeError("clock failure")

    response = post_raw(make_client(broken_clock), json.dumps(base_request()).encode())
    assert response.status_code == 500
    assert_conforms_problem(response.json(), status=500)
    assert response.headers["content-type"].startswith("application/problem+json")
    assert_security_headers(response)


@pytest.mark.parametrize(
    ("location", "expected_code"),
    [
        (("occupancy", "occupant_count"), "value_out_of_range"),
        (("trip", "distance", "value"), "invalid_type"),
    ],
)
# Q-56 resolved: integers over 20 digits are bounded before int() conversion.
def test_huge_json_integer_is_a_validation_error_not_500(
    location: tuple[str, ...], expected_code: str
) -> None:
    # Valid RFC 8259 JSON. Python's int() refuses >4300 digits (CVE-2020-10735 limit) and the
    # resulting ValueError escapes the JSONDecodeError handler. 5000 digits fit in 16 KiB.
    request = base_request()
    node: Any = request
    for part in location[:-1]:
        node = node[part]
    node[location[-1]] = "HUGE"
    body = json.dumps(request).replace('"HUGE"', "9" * 5000).encode()
    response = post_raw(make_client(), body)
    assert response.status_code == 422, response.status_code
    body_json = response.json()
    assert_conforms_problem(body_json, status=422)
    pointer = spec.json_pointer(*location)
    assert {(e["pointer"], e["code"]) for e in body_json["errors"]} == {(pointer, expected_code)}


# ----------------------------------------------------------------- offsets in retrieved_at, Q-57
@pytest.mark.parametrize("value", ["2026-12-03T12:00:00+05:60", "2026-12-03T12:00:00-01:99"])
# Q-57 resolved: offset minutes are limited to 00-59 by the date-time pattern.
def test_retrieved_at_offset_minutes_above_59_are_invalid(value: str) -> None:
    request = base_request()
    request["trip"]["distance"]["source"] = {
        "kind": "provider",
        "provider_id": "mock_router",
        "retrieved_at": value,
    }
    response = post_raw(make_client(), json.dumps(request).encode())
    assert response.status_code == 422
    assert {(e["pointer"], e["code"]) for e in response.json()["errors"]} == {
        ("/trip/distance/source/retrieved_at", "invalid_type")
    }


# ----------------------------------------------------------------- hand-made edge cases
def _estimate_in_xad(request: dict[str, Any]) -> None:
    request["energy_price"]["currency"] = "XAD"
    del request["advertised_price"]


def _zero_consumption_kwh_price(request: dict[str, Any]) -> None:
    request["vehicle"]["consumption"]["value"] = "0"
    request["energy_price"]["per_unit"] = "kwh"


def _edge_cases() -> dict[str, tuple[dt.datetime, dict[str, Any]]]:
    cases: dict[str, tuple[dt.datetime, dict[str, Any]]] = {}

    def case(name: str, change: Callable[[dict[str, Any]], None], at: dt.datetime = NOW) -> None:
        request = base_request()
        change(request)
        cases[name] = (at, request)

    def source(value: object) -> Callable[[dict[str, Any]], None]:
        return lambda r: r["trip"]["distance"].__setitem__("source", value)

    case("kind invalid + provider_id int", source({"kind": 5, "provider_id": 5}))
    case("kind unsupported + bad retrieved_at", source({"kind": "api", "retrieved_at": "x"}))
    case("kind missing + bad provider_id", source({"provider_id": "Bad Id"}))
    case("user source + null provider_id", source({"kind": "user_entered", "provider_id": None}))
    case("user source + valid retrieved_at", source({"kind": "user_entered", "retrieved_at": "2026-12-03T12:00:00Z"}))  # fmt: skip
    case("provider leap second", source({"kind": "provider", "provider_id": "p", "retrieved_at": "2016-12-31T23:59:60Z"}))  # fmt: skip
    case("provider space separator", source({"kind": "provider", "provider_id": "p", "retrieved_at": "2026-12-03 12:00:00Z"}))  # fmt: skip
    case("provider -00:00 and 9 fraction digits", source({"kind": "provider", "provider_id": "p", "retrieved_at": "2026-12-03t12:00:00.123456789-00:00"}))  # fmt: skip
    case("provider_id 64 chars", source({"kind": "provider", "provider_id": "a" * 64, "retrieved_at": "2026-12-03T12:00:00Z"}))  # fmt: skip
    case("provider_id 65 chars", source({"kind": "provider", "provider_id": "a" * 65, "retrieved_at": "2026-12-03T12:00:00Z"}))  # fmt: skip
    case("occupant_count -0 token", lambda r: r["occupancy"].__setitem__("occupant_count", json.loads("-0")))  # fmt: skip
    case("observed_on 0001-01-01", lambda r: r["energy_price"].__setitem__("observed_on", "0001-01-01"))  # fmt: skip
    case("observed_on 9999-12-31", lambda r: r["energy_price"].__setitem__("observed_on", "9999-12-31"))  # fmt: skip
    case("XAD accepted as estimate currency (Q-58)", _estimate_in_xad)
    case("consumption 0 l_per_100km with price unit incompatible", _zero_consumption_kwh_price)
    case("non-UTC clock: +1 day judged on the UTC date", lambda r: r["energy_price"].__setitem__("observed_on", "2026-12-05"), dt.datetime(2026, 12, 4, 1, 0, tzinfo=dt.timezone(dt.timedelta(hours=2))))  # fmt: skip
    case("non-UTC clock: stale judged on the UTC date", lambda r: r["energy_price"].__setitem__("observed_on", "2026-11-01"), dt.datetime(2026, 12, 3, 23, 30, tzinfo=dt.timezone(dt.timedelta(hours=-3))))  # fmt: skip
    case("unknown key with RFC 6901 characters", lambda r: r["trip"].__setitem__("a/b~c", 1))
    case("unknown key, non-ASCII", lambda r: r.__setitem__("prix_proposé", 1))
    return cases


EDGE_CASES = _edge_cases()


@pytest.mark.parametrize("name", list(EDGE_CASES))
def test_api_matches_oracle_on_edge_case(name: str) -> None:
    evaluated_at, request = EDGE_CASES[name]
    response = make_client(fixed_clock(evaluated_at)).post(
        "/v1/evaluations", content=json.dumps(request).encode(), headers=JSON_HEADERS
    )
    assert_security_headers(response)
    try:
        expected = spec.evaluate(request, evaluated_at=evaluated_at, minor_units=TABLE).body
    except spec.OracleValidationError as rejected:
        assert response.status_code == 422, response.text
        assert_conforms_problem(response.json(), status=422)
        actual = {(e["pointer"], e["code"]) for e in response.json()["errors"]}
        assert actual == rejected.errors
        return
    assert response.status_code == 200, response.text
    assert response.json() == expected
    assert_conforms_evaluation_result(response.json())


def test_overflowing_float_token_is_invalid_type() -> None:
    # 1e400 is valid JSON syntax (it decodes to inf); it is a number, not an integer.
    body = json.dumps(base_request()).replace('"occupant_count": 3', '"occupant_count": 1e400')
    response = post_raw(make_client(), body.encode())
    assert response.status_code == 422
    assert {(e["pointer"], e["code"]) for e in response.json()["errors"]} == {
        ("/occupancy/occupant_count", "invalid_type")
    }


# ----------------------------------------------------------------- transport-level limits
def test_lone_surrogate_key_does_not_crash() -> None:
    # Q-59: RFC 8259 allows the escape but the key cannot be echoed as UTF-8 in a pointer.
    body = json.dumps(base_request())[:-1] + ', "' + chr(92) + 'ud800": 1}'
    response = post_raw(make_client(), body.encode())
    assert response.status_code in {400, 422}
    assert_conforms_problem(response.json(), status=response.status_code)
    assert_security_headers(response)


def test_deeply_nested_body_is_400_or_413() -> None:
    nested = b'{"trip":' + b"[" * 5000 + b"]" * 5000 + b"}"
    response = post_raw(make_client(), nested)
    assert response.status_code == 400
    assert_conforms_problem(response.json(), status=400)
    assert_security_headers(response)


def test_chunked_oversize_body_is_413_with_headers() -> None:
    def chunks() -> Iterator[bytes]:
        yield b'{"x":"'
        for _ in range(20):
            yield b"a" * 1024
        yield b'"}'

    response = make_client().post("/v1/evaluations", content=chunks(), headers=JSON_HEADERS)
    assert response.status_code == 413
    assert_conforms_problem(response.json(), status=413)
    assert response.json()["code"] == "payload_too_large"
    assert_security_headers(response)


@pytest.mark.parametrize(
    ("method", "path", "headers", "body", "status", "code"),
    [
        ("POST", "/v1/evaluations", {"content-type": "text/plain"}, b"{}", 415, "unsupported_media_type"),
        ("POST", "/v1/evaluations", JSON_HEADERS, b"{\"a\":1,\"a\":2}", 400, "malformed_request"),
        ("POST", "/v1/evaluations", JSON_HEADERS, b"[]", 400, "malformed_request"),
        ("POST", "/v1/evaluations", JSON_HEADERS, b"\xef\xbb\xbf{}", 400, "malformed_request"),
        ("GET", "/v1/nothing", {}, b"", 404, "not_found"),
        ("DELETE", "/v1/evaluations", {}, b"", 405, "method_not_allowed"),
    ],
)  # fmt: skip
def test_transport_errors_are_conforming_problems(
    method: str, path: str, headers: dict[str, str], body: bytes, status: int, code: str
) -> None:
    response = make_client().request(method, path, content=body, headers=headers)
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    assert_conforms_problem(response.json(), status=status)
    assert response.json()["code"] == code
    assert_security_headers(response)


# ----------------------------------------------------------------- request-log privacy, Q-60
@pytest.fixture
def request_log(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    logger = logging.getLogger(REQUEST_LOGGER)
    logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger=REQUEST_LOGGER)
    yield caplog
    logger.removeHandler(caplog.handler)


def test_request_log_never_contains_submitted_values(request_log: pytest.LogCaptureFixture) -> None:
    request = base_request()
    request["trip"]["distance"]["value"] = "SECRET-VALUE-1"
    request["energy_price"]["currency"] = "SECRET-VALUE-2"
    request["notes"] = "SECRET-VALUE-3"
    post_raw(make_client(), json.dumps(request).encode())
    text = "".join(record.getMessage() for record in request_log.records)
    assert "SECRET-VALUE" not in text


def test_request_log_records_unknown_field_names(request_log: pytest.LogCaptureFixture) -> None:
    # Q-60 (Info): an unknown field NAME is client-controlled text and is logged inside its
    # pointer. This pins the current, ADR-compliant behaviour so a change is a decision.
    request = base_request()
    request["someone@example.com"] = 1
    post_raw(make_client(), json.dumps(request).encode())
    text = "".join(record.getMessage() for record in request_log.records)
    assert "someone@example.com" in text


# ----------------------------------------------------------------- clock range, Q-61
# Q-61 resolved: the future-date check no longer computes evaluation_date + 1 day.
def test_evaluation_on_the_last_representable_day_does_not_crash() -> None:
    request = base_request()
    request["energy_price"]["observed_on"] = "9999-12-31"
    client = make_client(fixed_clock(dt.datetime(9999, 12, 31, 12, tzinfo=dt.UTC)))
    response = post_raw(client, json.dumps(request).encode())
    assert response.status_code == 200
