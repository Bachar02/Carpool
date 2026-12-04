"""Wave-4 re-review: attempts to break the fixes for Q-96 to Q-99.

Agent 5 (docs/reviews/M1-quality-review.md §10). Only the composition seam is imported. The
tests drive the composed ASGI app directly with scripted ``receive``/``send`` callables, so
disconnects, transport faults and cancellations can be injected at exact points.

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

from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock
from tests.verification.fixture_data import evaluation_fixtures

NOW = dt.datetime(2026, 12, 3, 12, 0, 0, tzinfo=dt.UTC)
SECRET = "SECRET-4b1e"  # pragma: allowlist secret - a log-leak marker, not a credential
REQUEST_LOGGER = "carpool_eval.request"

type Message = dict[str, Any]
type Scripted = Message | BaseException


def make_app(clock: Any = None) -> Any:
    return create_app(
        settings=load_settings({"CARPOOL_ENV": "test"}),
        clock=clock if clock is not None else fixed_clock(NOW),
    )


def valid_body() -> bytes:
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E1")
    return json.dumps(copy.deepcopy(fixture.request)).encode()


def http_scope(
    path: str = "/v1/evaluations",
    method: str = "POST",
    *,
    query: bytes = b"",
    headers: list[tuple[bytes, bytes]] | None = None,
) -> dict[str, Any]:
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": query,
        "root_path": "",
        "headers": headers if headers is not None else [(b"content-type", b"application/json")],
        "client": ("203.0.113.9", 50000),
        "server": ("testserver", 80),
    }


class Run:
    """One scripted ASGI request: what was sent and what escaped the app."""

    def __init__(
        self,
        app: Any,
        script: list[Scripted],
        scope: dict[str, Any] | None = None,
        *,
        fail_send_on: str | None = None,
    ) -> None:
        self.sent: list[Message] = []
        self.escaped: BaseException | None = None
        queue = list(script)

        async def receive() -> Message:
            if not queue:
                return {"type": "http.disconnect"}
            item = queue.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item

        async def send(message: Message) -> None:
            if message["type"] == fail_send_on:
                raise OSError("transport failure")
            self.sent.append(dict(message))

        try:
            asyncio.run(app(scope if scope is not None else http_scope(), receive, send))
        except BaseException as exc:  # noqa: BLE001 - recorded for the assertions
            self.escaped = exc

    @property
    def starts(self) -> list[Message]:
        return [m for m in self.sent if m["type"] == "http.response.start"]


def chunk(body: bytes, *, more: bool) -> Message:
    return {"type": "http.request", "body": body, "more_body": more}


DISCONNECT: Message = {"type": "http.disconnect"}


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    caplog.set_level(logging.DEBUG)
    request_logger = logging.getLogger(REQUEST_LOGGER)
    request_logger.addHandler(caplog.handler)
    yield caplog
    request_logger.removeHandler(caplog.handler)


def request_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    lines = []
    for record in caplog.records:
        if record.name != REQUEST_LOGGER:
            continue
        parsed = json.loads(record.getMessage())
        if parsed.get("event") == "request":
            lines.append(parsed)
    return lines


def all_text(caplog: pytest.LogCaptureFixture) -> str:
    parts = []
    for record in caplog.records:
        parts.append(record.getMessage())
        if record.exc_info is not None:
            parts.append(logging.Formatter().formatException(record.exc_info))
    return "\n".join(parts)


def errors_logged(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage()[:120] for r in caplog.records if r.levelno >= logging.ERROR]


# ===================================================================== Q-96 re-review
@pytest.mark.parametrize("chunks_before", [0, 1, 3])
def test_disconnect_mid_body_after_some_chunks(
    chunks_before: int, logs: pytest.LogCaptureFixture
) -> None:
    body = json.dumps({"trip": {"distance": {"value": SECRET}}}).encode()
    pieces = [body[i * 8 : (i + 1) * 8] for i in range(chunks_before)]
    run = Run(make_app(), [*(chunk(p, more=True) for p in pieces), DISCONNECT])
    assert run.escaped is None
    assert run.sent == []
    assert errors_logged(logs) == []
    (line,) = request_lines(logs)
    assert line["status"] is None
    assert line["outcome"] == "client_disconnected"
    assert SECRET not in all_text(logs)


@pytest.mark.parametrize("path", ["/health", "/v1/reference", "/no-such-route"])
def test_disconnect_on_get(path: str, logs: pytest.LogCaptureFixture) -> None:
    run = Run(make_app(), [DISCONNECT], http_scope(path, "GET", headers=[]))
    assert run.escaped is None
    assert run.starts == []
    assert errors_logged(logs) == []
    (line,) = request_lines(logs)
    assert line["status"] is None
    assert line["outcome"] == "client_disconnected"


def test_complete_body_then_disconnect_is_answered_normally(
    logs: pytest.LogCaptureFixture,
) -> None:
    # The body is complete; a later disconnect is not consumed by the buffering step.
    run = Run(make_app(), [chunk(valid_body(), more=False), DISCONNECT])
    assert run.escaped is None
    assert [m["status"] for m in run.starts] == [200]
    (line,) = request_lines(logs)
    assert line["status"] == 200
    assert "outcome" not in line


def test_oversize_body_then_disconnect_is_still_413(logs: pytest.LogCaptureFixture) -> None:
    run = Run(make_app(), [chunk(b"a" * (17 * 1024), more=True), DISCONNECT])
    assert [m["status"] for m in run.starts] == [413]
    (line,) = request_lines(logs)
    assert line["status"] == 413


# ===================================================================== Q-97 re-review
def test_receive_failing_mid_body_is_a_500_with_headers_and_no_message(
    logs: pytest.LogCaptureFixture,
) -> None:
    run = Run(make_app(), [chunk(b'{"a":', more=True), RuntimeError(SECRET)])
    assert run.escaped is None
    (start,) = run.starts
    assert start["status"] == 500
    names = {name for name, _ in start["headers"]}
    assert {b"x-request-id", b"cache-control", b"content-security-policy"} <= names
    assert SECRET not in all_text(logs)
    (line,) = request_lines(logs)
    assert line["status"] == 500
    assert line["outcome"] == "exception"


# ===================================================================== BaseException handling
@pytest.mark.parametrize("exception_type", [asyncio.CancelledError, KeyboardInterrupt, SystemExit])
def test_base_exception_during_body_read_is_recorded_and_reraised(
    exception_type: type[BaseException], logs: pytest.LogCaptureFixture
) -> None:
    run = Run(make_app(), [chunk(b"{", more=True), exception_type()])
    assert isinstance(run.escaped, exception_type)
    assert run.starts == []
    (line,) = request_lines(logs)
    assert line["status"] is None
    assert line["outcome"] == "aborted"
    assert not any("unhandled_exception" in text for text in errors_logged(logs))


# ===================================================================== Q-99 re-review
def test_failed_send_of_a_normal_response_is_logged_as_an_exception(
    logs: pytest.LogCaptureFixture,
) -> None:
    run = Run(make_app(), [chunk(valid_body(), more=False)], fail_send_on="http.response.body")
    assert run.escaped is None
    (line,) = request_lines(logs)
    assert line["status"] == 200
    assert line["outcome"] == "exception"


# Q-101 resolved: the 500 is sent outside the except block, so nothing is chained.
@pytest.mark.parametrize("fail_send_on", ["http.response.start", "http.response.body"])
def test_failed_send_of_the_500_does_not_carry_the_original_exception(
    fail_send_on: str, logs: pytest.LogCaptureFixture
) -> None:
    def broken_clock() -> dt.datetime:
        raise RuntimeError(SECRET)

    run = Run(make_app(broken_clock), [chunk(valid_body(), more=False)], fail_send_on=fail_send_on)
    # Required: whatever escapes to the server (which logs tracebacks with messages) must not
    # carry the original exception in its chain.
    chain: list[BaseException] = []
    current = run.escaped
    while current is not None and len(chain) < 10:
        chain.append(current)
        current = current.__cause__ or current.__context__
    assert not any(SECRET in str(exc) for exc in chain), [type(e).__name__ for e in chain]
    assert SECRET not in all_text(logs)
    (line,) = request_lines(logs)
    assert line["outcome"] == "exception"
    assert len(run.starts) <= 1


def test_failed_send_of_the_413_escapes_without_a_chain(logs: pytest.LogCaptureFixture) -> None:
    run = Run(
        make_app(), [chunk(b"a" * (17 * 1024), more=True)], fail_send_on="http.response.start"
    )
    assert isinstance(run.escaped, OSError)
    assert run.escaped.__context__ is None
    assert run.escaped.__cause__ is None
    (line,) = request_lines(logs)
    assert line["outcome"] == "aborted"
    assert errors_logged(logs) == []


def test_413_after_restructure_has_headers_and_a_single_start(
    logs: pytest.LogCaptureFixture,
) -> None:
    run = Run(make_app(), [chunk(b"a" * 9000, more=True), chunk(b"a" * 9000, more=True)])
    assert run.escaped is None
    (start,) = run.starts
    assert start["status"] == 413
    names = {name for name, _ in start["headers"]}
    assert {b"x-request-id", b"cache-control", b"content-security-policy"} <= names
    payload = json.loads(b"".join(m.get("body", b"") for m in run.sent[1:]))
    assert payload["code"] == "payload_too_large"
    (line,) = request_lines(logs)
    assert line["status"] == 413
    assert "outcome" not in line


def test_exception_after_start_sends_no_500_and_keeps_started_status(
    logs: pytest.LogCaptureFixture,
) -> None:
    run = Run(make_app(), [chunk(valid_body(), more=False)], fail_send_on="http.response.body")
    assert run.escaped is None
    assert [m["status"] for m in run.starts] == [200]
    (line,) = request_lines(logs)
    assert (line["status"], line["outcome"]) == (200, "exception")


# ===================================================================== values never logged
_SURFACES: list[tuple[str, dict[str, Any], list[Scripted]]] = [
    (
        "422 with secret values",
        http_scope(),
        [
            chunk(
                json.dumps({"trip": SECRET, "vehicle": {"energy_type": SECRET}}).encode(),
                more=False,
            )
        ],
    ),
    ("400 malformed with secret", http_scope(), [chunk(f'{{"a": "{SECRET}"'.encode(), more=False)]),
    (
        "415 with secret content type",
        http_scope(headers=[(b"content-type", f"text/{SECRET}".encode())]),
        [chunk(SECRET.encode(), more=False)],
    ),
    ("413 with secret", http_scope(), [chunk(SECRET.encode() * 2000, more=False)]),
    (
        "404 with secret path, query and credentials",
        http_scope(
            f"/{SECRET}",
            "GET",
            query=f"token={SECRET}".encode(),
            headers=[
                (b"authorization", f"Bearer {SECRET}".encode()),
                (b"cookie", f"s={SECRET}".encode()),
            ],
        ),
        [chunk(b"", more=False)],
    ),
    (
        "200 with secret query and headers",
        http_scope(
            query=f"x={SECRET}".encode(),
            headers=[
                (b"content-type", b"application/json"),
                (b"x-forwarded-for", SECRET.encode()),
                (b"user-agent", SECRET.encode()),
            ],
        ),
        [chunk(valid_body(), more=False)],
    ),
    (
        "disconnect with secret partial body",
        http_scope(),
        [chunk(SECRET.encode(), more=True), DISCONNECT],
    ),
]


@pytest.mark.parametrize(("name", "scope", "script"), _SURFACES, ids=[s[0] for s in _SURFACES])
def test_no_log_line_ever_contains_submitted_values(
    name: str, scope: dict[str, Any], script: list[Scripted], logs: pytest.LogCaptureFixture
) -> None:
    run = Run(make_app(), script, scope)
    assert run.escaped is None, name
    assert len(request_lines(logs)) == 1
    assert SECRET not in all_text(logs)


# ===================================================================== Q-98 re-review
@pytest.mark.parametrize(
    ("location", "expected"),
    [
        (("occupancy", "occupant_count"), "invalid_type"),  # strict int: a string is a type error
        (("trip", "distance", "source"), "invalid_type"),  # object expected
        (("additional_expenses",), "invalid_type"),  # array expected
        (("vehicle", "consumption", "unit"), "unsupported_value"),
    ],
)
def test_lone_surrogate_string_in_non_string_positions(
    location: tuple[str, ...], expected: str
) -> None:
    request: dict[str, Any] = json.loads(valid_body())
    node: Any = request
    for part in location[:-1]:
        node = node[part]
    node[location[-1]] = "__TOKEN__"
    body = json.dumps(request).replace('"__TOKEN__"', '"' + chr(92) + 'ud800"').encode()
    run = Run(make_app(), [chunk(body, more=False)])
    (start,) = run.starts
    assert start["status"] == 422
    payload = json.loads(b"".join(m.get("body", b"") for m in run.sent[1:]))
    pointer = "/" + "/".join(location)
    assert {(e["pointer"], e["code"]) for e in payload["errors"]} == {(pointer, expected)}
