"""Wave-3 re-review: attempts to break the fixes for Q-55, Q-56, Q-57, Q-59 and Q-61.

Agent 5 (docs/reviews/M1-quality-review.md §8). Only the composition seam is imported
(``create_app`` with a fixed clock). The Q-55 fault-injection tests add a probe route to the
composed app and drive the whole ASGI stack directly, because a failure after the response has
started, or a cancellation, cannot be provoked through the public API.

Known defects are ``xfail(strict=True)`` with their finding number. Assertions state the
required behaviour; they are never weakened to match the implementation.
"""

from __future__ import annotations

import asyncio
import copy
import datetime as dt
import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.responses import StreamingResponse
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
TABLE = supported_minor_units()
SECRET = "SECRET-7f3a-do-not-log"
BACKSLASH = chr(92)

type Message = dict[str, Any]


def make_app(clock: Any = None) -> Any:
    return create_app(
        settings=load_settings({"CARPOOL_ENV": "test"}),
        clock=clock if clock is not None else fixed_clock(NOW),
    )


def make_client(at: dt.datetime = NOW) -> TestClient:
    return TestClient(make_app(fixed_clock(at)), raise_server_exceptions=False)


def base_request() -> dict[str, Any]:
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E1")
    request: dict[str, Any] = copy.deepcopy(fixture.request)
    return request


def post_text(client: TestClient, text: str | bytes) -> Any:
    body = text.encode("utf-8") if isinstance(text, str) else text
    return client.post("/v1/evaluations", content=body, headers=JSON_HEADERS)


def with_token(location: tuple[str, ...], token: str) -> str:
    """The base request with the raw JSON ``token`` placed at ``location``."""
    request = base_request()
    node: Any = request
    for part in location[:-1]:
        node = node[part]
    node[location[-1]] = "__TOKEN__"
    return json.dumps(request).replace('"__TOKEN__"', token)


def with_extra_member(raw_member: str) -> str:
    """The base request with one more top-level member written as raw JSON text."""
    return json.dumps(base_request())[:-1] + ", " + raw_member + "}"


def error_set(response: Any) -> set[tuple[str, str]]:
    return {(e["pointer"], e["code"]) for e in response.json()["errors"]}


def assert_security_headers(response: Any) -> None:
    missing = [name for name in SECURITY_HEADERS if name not in response.headers]
    assert not missing, f"status {response.status_code} lacks {missing}"


@pytest.fixture
def all_logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    """Every record from every logger, DEBUG and up."""
    caplog.set_level(logging.DEBUG)
    request_logger = logging.getLogger("carpool_eval.request")
    request_logger.addHandler(caplog.handler)
    yield caplog
    request_logger.removeHandler(caplog.handler)


def log_text(caplog: pytest.LogCaptureFixture) -> str:
    parts = []
    for record in caplog.records:
        parts.append(record.getMessage())
        if record.exc_info is not None:
            parts.append(logging.Formatter().formatException(record.exc_info))
        if record.exc_text:
            parts.append(record.exc_text)
    return "\n".join(parts)


# ===================================================================== Q-55 re-review
PROBE_PATH = "/__wave3_probe"


def _http_scope(path: str = "/v1/evaluations") -> dict[str, Any]:
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": [(b"content-type", b"application/json"), (b"host", b"testserver")],
        "client": ("203.0.113.9", 50000),
        "server": ("testserver", 80),
    }


def _drive(app: Any, incoming: list[Message], path: str = "/v1/evaluations") -> list[Message]:
    """Run one ASGI request; return what the app sent. Exceptions propagate."""
    queue = list(incoming)
    sent: list[Message] = []

    async def receive() -> Message:
        if queue:
            return queue.pop(0)
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(dict(message))

    asyncio.run(app(_http_scope(path), receive, send))
    return sent


def _app_with_probe_route(endpoint: Any) -> Any:
    """The composed app plus one POST route, so faults run through the real middleware stack."""
    app = make_app()
    app.add_api_route(PROBE_PATH, endpoint, methods=["POST"])
    return app


BODY_MESSAGE: Message = {"type": "http.request", "body": b"{}", "more_body": False}


def test_500_log_and_response_never_contain_the_exception_message(
    all_logs: pytest.LogCaptureFixture,
) -> None:
    def broken_clock() -> dt.datetime:
        raise RuntimeError(SECRET)

    client = TestClient(make_app(broken_clock), raise_server_exceptions=False)
    response = post_text(client, json.dumps(base_request()))
    assert response.status_code == 500
    assert_conforms_problem(response.json(), status=500)
    assert_security_headers(response)
    assert SECRET not in response.text
    text = log_text(all_logs)
    assert SECRET not in text
    unhandled = [
        json.loads(r.getMessage())
        for r in all_logs.records
        if "unhandled_exception" in r.getMessage()
    ]
    assert len(unhandled) == 1
    assert unhandled[0]["exception"] == "RuntimeError"
    assert unhandled[0]["request_id"] == response.headers["x-request-id"]


def test_exception_after_response_start_sends_no_second_start(
    all_logs: pytest.LogCaptureFixture,
) -> None:
    async def chunks() -> Any:
        yield b"{"
        raise RuntimeError(SECRET)

    async def starts_then_fails() -> StreamingResponse:
        return StreamingResponse(chunks(), media_type="application/json")

    sent = _drive(_app_with_probe_route(starts_then_fails), [BODY_MESSAGE], PROBE_PATH)
    starts = [m for m in sent if m["type"] == "http.response.start"]
    assert len(starts) == 1
    assert starts[0]["status"] == 200
    assert not any(m.get("body", b"").startswith(b'{"type"') for m in sent)
    assert SECRET not in log_text(all_logs)
    assert "unhandled_exception" in log_text(all_logs)


@pytest.mark.parametrize("exception_type", [asyncio.CancelledError, KeyboardInterrupt])
def test_base_exceptions_are_not_turned_into_500(exception_type: type[BaseException]) -> None:
    async def interrupted() -> None:
        raise exception_type

    app = _app_with_probe_route(interrupted)
    sent: list[Message] = []

    async def receive() -> Message:
        return BODY_MESSAGE

    async def send(message: Message) -> None:
        sent.append(dict(message))

    with pytest.raises(exception_type):
        asyncio.run(app(_http_scope(PROBE_PATH), receive, send))
    assert [m for m in sent if m["type"] == "http.response.start"] == []


@pytest.mark.xfail(
    strict=True,
    reason="Q-96: a client disconnect while the body is read is logged as an unhandled 500",
)
def test_client_disconnect_is_not_logged_as_unhandled_server_error(
    all_logs: pytest.LogCaptureFixture,
) -> None:
    # The client goes away before sending the body. Starlette raises ClientDisconnect from
    # request.body(); this is not a server fault and must not raise an error-level alarm.
    _drive(make_app(), [{"type": "http.disconnect"}])
    errors = [r for r in all_logs.records if r.levelno >= logging.ERROR]
    assert errors == [], [r.getMessage()[:120] for r in errors]


@pytest.mark.xfail(
    strict=True,
    reason="Q-97: an exception while SecurityMiddleware reads the body escapes the handler",
)
def test_exception_while_reading_body_is_still_handled_by_the_security_layer() -> None:
    sent: list[Message] = []

    async def receive() -> Message:
        raise RuntimeError(SECRET)

    async def send(message: Message) -> None:
        sent.append(dict(message))

    # Required: nothing escapes to the server (which would log the message), and any response
    # sent carries the security headers.
    asyncio.run(make_app()(_http_scope(), receive, send))
    for message in sent:
        if message["type"] == "http.response.start":
            names = {name for name, _ in message["headers"]}
            assert b"x-request-id" in names
            assert b"cache-control" in names


# ===================================================================== Q-56 re-review
@pytest.mark.parametrize(
    "token",
    [
        "9" * 19,  # > 2^63 - 1, still under the bound
        "9223372036854775808",  # 2^63
        "18446744073709551616",  # 2^64, 20 digits
        "9" * 20,  # largest token converted exactly
        "1" + "0" * 20,  # 21 digits: bounded
        "9" * 4301,  # past CPython's int() limit
        "-" + "9" * 20,
        "-" + "9" * 21,
        "-0",
        "-1",
        "0",
    ],
)
def test_out_of_range_integer_tokens_in_occupant_count(token: str) -> None:
    response = post_text(make_client(), with_token(("occupancy", "occupant_count"), token))
    assert response.status_code == 422
    assert_conforms_problem(response.json(), status=422)
    assert error_set(response) == {("/occupancy/occupant_count", "value_out_of_range")}
    assert_security_headers(response)


@pytest.mark.parametrize(
    "token", ["2.0", "-0.0", "3e0", "1E400", "-1e400", "0." + "0" * 5000 + "3"]
)
def test_non_integer_number_tokens_in_occupant_count(token: str) -> None:
    response = post_text(make_client(), with_token(("occupancy", "occupant_count"), token))
    assert response.status_code == 422
    assert error_set(response) == {("/occupancy/occupant_count", "invalid_type")}


@pytest.mark.parametrize("token", ["9" * 21, "-" + "9" * 21, "9" * 5000, "-0", "0"])
@pytest.mark.parametrize(
    "location",
    [
        ("trip", "distance", "value"),
        ("vehicle", "consumption", "value"),
        ("energy_price", "amount"),
        ("advertised_price", "amount"),
    ],
)
def test_integer_tokens_in_decimal_string_fields(location: tuple[str, ...], token: str) -> None:
    response = post_text(make_client(), with_token(location, token))
    assert response.status_code == 422
    assert error_set(response) == {(spec.json_pointer(*location), "invalid_type")}


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("9" * 25, {("/additional_expenses", "invalid_type")}),
        (
            "[" + ",".join(["9" * 25] * 3) + "]",
            {(f"/additional_expenses/{i}", "invalid_type") for i in range(3)},
        ),
        ("[" + ",".join(["9" * 25] * 11) + "]", {("/additional_expenses", "too_many_items")}),
        (
            "[" + ",".join(["-" + "9" * 4400] * 3) + "]",
            {(f"/additional_expenses/{i}", "invalid_type") for i in range(3)},
        ),
    ],
)
def test_huge_integers_in_additional_expenses(token: str, expected: set[tuple[str, str]]) -> None:
    response = post_text(make_client(), with_token(("additional_expenses",), token))
    assert response.status_code == 422
    assert error_set(response) == expected


def test_huge_integers_in_an_unknown_member_and_at_top_level() -> None:
    client = make_client()
    unknown = post_text(client, with_extra_member('"x": [' + ",".join(["9" * 500] * 25) + "]"))
    assert unknown.status_code == 422
    assert error_set(unknown) == {("/x", "unknown_field")}
    top = post_text(client, "9" * 5000)
    assert top.status_code == 400
    assert top.json()["code"] == "malformed_request"
    assert_security_headers(top)


# ===================================================================== Q-59 re-review
def test_paired_surrogate_escape_in_a_key_is_valid_text() -> None:
    # "😀" is one astral character, valid UTF-8: an ordinary unknown field.
    key = BACKSLASH + "ud83d" + BACKSLASH + "ude00"
    response = post_text(make_client(), with_extra_member(f'"{key}": 1'))
    assert response.status_code == 422
    assert error_set(response) == {("/\U0001f600", "unknown_field")}


@pytest.mark.parametrize(
    "body",
    [
        # low surrogate before high surrogate: two lone surrogates
        with_extra_member('"' + BACKSLASH + "ude00" + BACKSLASH + 'ud83d": 1'),
        # lone surrogate key nested inside a known object
        with_token(
            ("vehicle", "consumption", "source"),
            '{"kind": "user_entered", "' + BACKSLASH + 'udc00": 1}',
        ),
        # lone surrogate key inside an array element
        with_token(("additional_expenses",), '[{"' + BACKSLASH + 'udfff": 1}]'),
    ],
)
def test_lone_surrogate_keys_anywhere_are_malformed(body: str) -> None:
    response = post_text(make_client(), body)
    assert response.status_code == 400
    assert response.json()["code"] == "malformed_request"
    assert_security_headers(response)


def test_raw_utf8_encoded_surrogate_bytes_are_malformed() -> None:
    body = json.dumps(base_request())[:-1].encode() + b', "\xed\xa0\x80": 1}'
    response = post_text(make_client(), body)
    assert response.status_code == 400


@pytest.mark.parametrize(
    "location",
    [
        ("energy_price", "currency"),
        ("advertised_price", "currency"),
        ("trip", "distance", "value"),
        ("energy_price", "observed_on"),
    ],
)
def test_lone_surrogate_in_a_value_is_a_field_error_not_500(
    location: tuple[str, ...], all_logs: pytest.LogCaptureFixture
) -> None:
    # Values are never echoed, so a lone surrogate in a value is an ordinary field error.
    body = with_token(location, '"' + BACKSLASH + 'ud800"')
    response = post_text(make_client(), body)
    assert response.status_code == 422
    with pytest.raises(spec.OracleValidationError) as rejected:
        spec.evaluate(json.loads(body), evaluated_at=NOW, minor_units=TABLE)
    assert error_set(response) == rejected.value.errors
    assert "unhandled_exception" not in log_text(all_logs)


ENUM_LOCATIONS = [
    ("trip", "distance", "unit"),
    ("trip", "distance", "source", "kind"),
    ("vehicle", "energy_type"),
    ("vehicle", "consumption", "unit"),
    ("vehicle", "consumption_basis"),
    ("energy_price", "per_unit"),
    ("occupancy", "cost_sharing_method"),
]


@pytest.mark.xfail(
    strict=True,
    reason="Q-98: a lone surrogate in an enum value is reported as invalid_type (pydantic "
    "string_unicode falls through to the type-mismatch mapping)",
)
@pytest.mark.parametrize("location", ENUM_LOCATIONS)
def test_lone_surrogate_in_an_enum_value_is_not_a_type_error(location: tuple[str, ...]) -> None:
    # The token is a JSON string, so invalid_type is wrong. Two answers are defensible and the
    # choice is Agent 1's: the oracle's unsupported_value (the string is not in the enum), or
    # 400 malformed_request, consistent with the Q-59 treatment of keys.
    body = with_token(location, '"' + BACKSLASH + 'ud800"')
    response = post_text(make_client(), body)
    if response.status_code == 400:
        assert response.json()["code"] == "malformed_request"
        return
    assert response.status_code == 422
    with pytest.raises(spec.OracleValidationError) as rejected:
        spec.evaluate(json.loads(body), evaluated_at=NOW, minor_units=TABLE)
    assert error_set(response) == rejected.value.errors


# ===================================================================== Q-57 re-review
@pytest.mark.parametrize(
    "retrieved_at",
    [
        "2026-12-03T12:00:00+24:00",
        "2026-12-03T12:00:00-24:00",
        "2026-12-03T12:00:00+23:60",
        "2026-12-03T12:00:00+99:99",
        "2026-12-03T12:00:00+2:00",
        "2026-12-03T12:00:00+0200",
        "2026-12-03T12:00:00+02",
        "2026-12-03T24:00:00Z",
        "0000-01-01T00:00:00Z",
        "2026-12-03T12:00:00-00:00",
        "2026-12-03T12:00:00+23:59",
        "2026-12-03T12:00:00-23:59",
        "9999-12-31T23:59:59.999999999-23:59",  # UTC instant past year 9999
        "0001-01-01T00:00:00+23:59",  # UTC instant before year 1
        "2026-12-03T12:00:00." + "1" * 2000 + "Z",
    ],
)
def test_retrieved_at_offsets_and_extremes_match_the_oracle(retrieved_at: str) -> None:
    request = base_request()
    request["trip"]["distance"]["source"] = {
        "kind": "provider",
        "provider_id": "mock_router",
        "retrieved_at": retrieved_at,
    }
    response = post_text(make_client(), json.dumps(request))
    if spec.is_rfc3339_date_time(retrieved_at):
        assert response.status_code == 200, response.text
        expected = spec.evaluate(request, evaluated_at=NOW, minor_units=TABLE).body
        assert response.json() == expected
        assert_conforms_evaluation_result(response.json())
    else:
        assert response.status_code == 422, response.text
        assert error_set(response) == {("/trip/distance/source/retrieved_at", "invalid_type")}


# ===================================================================== Q-61 re-review
@pytest.mark.parametrize(
    ("observed_on", "evaluated_at"),
    [
        ("0001-01-01", dt.datetime(1, 1, 1, 0, tzinfo=dt.UTC)),
        ("0001-01-01", dt.datetime(1, 1, 31, 0, tzinfo=dt.UTC)),
        ("0001-01-01", dt.datetime(1, 2, 2, 0, tzinfo=dt.UTC)),
        ("0001-01-02", dt.datetime(1, 1, 1, 0, tzinfo=dt.UTC)),
        ("0001-01-03", dt.datetime(1, 1, 1, 0, tzinfo=dt.UTC)),
        ("9999-12-31", dt.datetime(1, 1, 1, 0, tzinfo=dt.UTC)),
        ("0001-01-01", dt.datetime(9999, 12, 31, 23, 59, 59, tzinfo=dt.UTC)),
        ("9999-12-30", dt.datetime(9999, 12, 31, 12, tzinfo=dt.UTC)),
        ("9999-11-30", dt.datetime(9999, 12, 31, 12, tzinfo=dt.UTC)),
        ("9999-12-31", NOW),
        ("0001-01-01", NOW),
    ],
)
def test_observed_on_at_the_date_range_limits(observed_on: str, evaluated_at: dt.datetime) -> None:
    request = base_request()
    request["energy_price"]["observed_on"] = observed_on
    response = post_text(make_client(evaluated_at), json.dumps(request))
    assert response.status_code in {200, 422}, response.text
    try:
        expected = spec.evaluate(request, evaluated_at=evaluated_at, minor_units=TABLE).body
    except spec.OracleValidationError as rejected:
        assert response.status_code == 422
        assert error_set(response) == rejected.errors
        return
    assert response.status_code == 200
    body = response.json()
    if evaluated_at.year >= 1000:
        assert body == expected
    else:
        # evaluated_at formatting below year 1000 is platform-dependent (wave-2 §4.3, not
        # filed); everything else must match the oracle.
        body.pop("evaluated_at", None)
        expected = dict(expected)
        expected.pop("evaluated_at", None)
        assert body == expected
