"""HTTP errors, body limit, security headers, request ids and log privacy (ADR-0005, ADR-0007)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from carpool_eval.api import routes
from carpool_eval.api.middleware import MAX_BODY_BYTES, REQUEST_LOGGER_NAME, SecurityMiddleware
from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock
from tests.api.conftest import base_request, post_json

SECURITY_HEADERS = {
    "content-security-policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "x-frame-options": "DENY",
    "cache-control": "no-store",
}


def assert_problem(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["status"] == status
    assert body["code"] == code
    assert body["type"] == "about:blank"
    assert isinstance(body["title"], str)


def assert_security_headers(response: Any) -> None:
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value
    assert "permissions-policy" in response.headers
    assert not any(name.lower().startswith("access-control-") for name in response.headers)
    request_id = response.headers["x-request-id"]
    assert len(request_id) == 32
    int(request_id, 16)


# ---------------------------------------------------------------- media type and JSON


@pytest.mark.parametrize("content_type", [None, "text/plain", "application/x-www-form-urlencoded"])
def test_non_json_content_type_is_415(client: TestClient, content_type: str | None) -> None:
    headers = {} if content_type is None else {"content-type": content_type}
    response = client.post("/v1/evaluations", content=b"{}", headers=headers)
    assert_problem(response, 415, "unsupported_media_type")


def test_json_with_charset_parameter_is_accepted(client: TestClient) -> None:
    response = client.post(
        "/v1/evaluations",
        content=json.dumps(base_request()),
        headers={"content-type": "Application/JSON; charset=utf-8"},
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"{",
        b"[]",
        b'"text"',
        b"null",
        b'{"a": NaN}',
        b'{"a": Infinity}',
        b'{"a": 1, "a": 2}',
        b"\xff\xfe{}",
        b"[" * 5000 + b"]" * 5000,
    ],
)
def test_malformed_json_is_400(client: TestClient, body: bytes) -> None:
    response = client.post(
        "/v1/evaluations", content=body, headers={"content-type": "application/json"}
    )
    assert_problem(response, 400, "malformed_request")


# ---------------------------------------------------------------- body limit (L15)


def _padded_body(size: int) -> bytes:
    body = json.dumps(base_request()).encode("utf-8")
    return body + b" " * (size - len(body))


def test_body_of_exactly_16_kib_is_accepted(client: TestClient) -> None:
    response = client.post(
        "/v1/evaluations",
        content=_padded_body(MAX_BODY_BYTES),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 200


def test_declared_oversize_body_is_413(client: TestClient) -> None:
    response = client.post(
        "/v1/evaluations",
        content=_padded_body(MAX_BODY_BYTES + 1),
        headers={"content-type": "application/json"},
    )
    assert_problem(response, 413, "payload_too_large")
    assert_security_headers(response)


def test_chunked_oversize_body_is_413(client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        for _ in range(40):
            yield b" " * 1024

    response = client.post(
        "/v1/evaluations", content=chunks(), headers={"content-type": "application/json"}
    )
    assert "content-length" not in response.request.headers
    assert_problem(response, 413, "payload_too_large")


def test_invalid_content_length_header_falls_back_to_streaming_limit(client: TestClient) -> None:
    response = client.post(
        "/v1/evaluations",
        content=_padded_body(MAX_BODY_BYTES + 10),
        headers={"content-type": "application/json", "content-length": "abc"},
    )
    assert response.status_code in {400, 413}


# ---------------------------------------------------------------- routing problems


def test_unknown_path_is_404_problem(client: TestClient) -> None:
    response = client.get("/v1/unknown")
    assert_problem(response, 404, "not_found")
    assert_security_headers(response)


def test_wrong_method_is_405_problem_with_allow(client: TestClient) -> None:
    response = client.get("/v1/evaluations")
    assert_problem(response, 405, "method_not_allowed")
    assert response.headers["allow"] == "POST"


def test_api_docs_are_not_exposed(client: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert_security_headers(response)


def test_unexpected_exception_is_generic_500(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app(settings=load_settings({"CARPOOL_ENV": "test"}))
    service = app.state.evaluation_service

    def explode(*_: object) -> None:
        raise RuntimeError("internal detail that must not leak")

    monkeypatch.setattr(type(service), "evaluate", explode)
    # Default TestClient re-raises server exceptions: passing proves the middleware handled it.
    client = TestClient(app)
    response = post_json(client, base_request())
    assert_problem(response, 500, "internal_error")
    assert_security_headers(response)  # review Q-55
    assert "internal detail" not in response.text
    assert "Traceback" not in response.text


def test_unexpected_exception_is_logged_without_its_message(
    monkeypatch: pytest.MonkeyPatch, request_log: pytest.LogCaptureFixture
) -> None:
    app = create_app(settings=load_settings({"CARPOOL_ENV": "test"}))

    def explode(*_: object) -> None:
        raise RuntimeError("SECRET-EXCEPTION-TEXT")

    monkeypatch.setattr(type(app.state.evaluation_service), "evaluate", explode)
    post_json(TestClient(app), base_request())
    messages = [json.loads(r.getMessage()) for r in request_log.records]
    events = {m["event"]: m for m in messages}
    assert events["unhandled_exception"]["exception"] == "RuntimeError"
    assert events["request"]["status"] == 500
    assert events["request"]["outcome"] == "exception"  # review Q-99
    assert "SECRET-EXCEPTION-TEXT" not in request_log.text
    assert all("SECRET" not in r.getMessage() for r in request_log.records)


@pytest.mark.parametrize(
    "body",
    [
        b'{"\\ud800": 1}',  # lone high surrogate in a key (review Q-59)
        b'{"trip": {"\\udfff": 1}}',  # lone low surrogate in a nested key
    ],
)
def test_key_with_lone_surrogate_is_400(client: TestClient, body: bytes) -> None:
    response = client.post(
        "/v1/evaluations", content=body, headers={"content-type": "application/json"}
    )
    assert_problem(response, 400, "malformed_request")


@pytest.mark.parametrize(("digits", "sign"), [(21, ""), (5000, ""), (5000, "-")])
def test_huge_occupant_count_is_out_of_range_not_500(
    client: TestClient, digits: int, sign: str
) -> None:
    request = json.dumps(base_request())
    count = json.dumps(base_request()["occupancy"]["occupant_count"])
    body = request.replace(f'"occupant_count": {count}', f'"occupant_count": {sign}{"9" * digits}')
    assert body != request
    response = client.post(
        "/v1/evaluations", content=body, headers={"content-type": "application/json"}
    )
    assert_problem(response, 422, "validation_failed")
    assert response.json()["errors"] == [
        {"pointer": "/occupancy/occupant_count", "code": "value_out_of_range"}
    ]


# ---------------------------------------------------------------- headers, CORS, request id


def test_security_headers_on_success_and_validation_errors(client: TestClient) -> None:
    ok = post_json(client, base_request())
    assert ok.status_code == 200
    assert_security_headers(ok)
    bad = post_json(client, {"trip": 1})
    assert bad.status_code == 422
    assert_security_headers(bad)


def test_no_cors_headers_even_for_cross_origin_preflight(client: TestClient) -> None:
    response = client.options(
        "/v1/evaluations",
        headers={
            "origin": "https://evil.example",
            "access-control-request-method": "POST",
        },
    )
    assert response.status_code == 405
    assert not any(name.lower().startswith("access-control-") for name in response.headers)
    simple = client.get("/health", headers={"origin": "https://evil.example"})
    assert not any(name.lower().startswith("access-control-") for name in simple.headers)


def test_request_id_is_server_generated(client: TestClient) -> None:
    first = client.get("/health", headers={"x-request-id": "client-chosen-id"})
    second = client.get("/health")
    assert first.headers["x-request-id"] != "client-chosen-id"
    assert first.headers["x-request-id"] != second.headers["x-request-id"]


# ---------------------------------------------------------------- logging (ADR-0005)


@pytest.fixture
def request_log(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger=REQUEST_LOGGER_NAME)
    yield caplog
    logger.removeHandler(caplog.handler)


def _records(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    return [json.loads(r.getMessage()) for r in caplog.records if r.name == REQUEST_LOGGER_NAME]


def test_one_structured_log_line_per_request_without_values(
    request_log: pytest.LogCaptureFixture,
) -> None:
    client = TestClient(
        create_app(
            settings=load_settings({"CARPOOL_ENV": "test"}),
            clock=fixed_clock(datetime(2026, 12, 3, 12, tzinfo=UTC)),
        )
    )
    marker_request = base_request()
    marker_request["trip"]["distance"]["value"] = "123.456789"
    post_json(client, marker_request)
    bad = base_request()
    bad["trip"]["distance"]["value"] = "SECRET-DISTANCE"
    post_json(client, bad)
    client.get("/health?token=SECRET-QUERY")

    records = _records(request_log)
    assert [r["status"] for r in records] == [200, 422, 200]
    assert [r["route"] for r in records] == ["/v1/evaluations", "/v1/evaluations", "/health"]
    assert records[1]["errors"] == ["/trip/distance/value:invalid_decimal"]
    for record in records:
        assert set(record) <= {
            "event", "request_id", "method", "route", "status", "latency_ms", "errors", "outcome"
        }  # fmt: skip
        assert "outcome" not in record  # only abnormal requests carry an outcome
    text = request_log.text + "".join(r.getMessage() for r in request_log.records)
    for forbidden in ("123.456789", "SECRET", "testclient", "token", "127.0.0.1"):
        assert forbidden not in text


def test_unmatched_route_is_logged_without_path(request_log: pytest.LogCaptureFixture) -> None:
    client = TestClient(create_app(settings=load_settings({"CARPOOL_ENV": "test"})))
    client.get("/private/place-name-Berlin")
    records = _records(request_log)
    assert records[-1]["route"] == "unmatched"
    assert "Berlin" not in request_log.records[-1].getMessage()


def test_lifespan_passes_through_middleware() -> None:
    app = create_app(settings=load_settings({"CARPOOL_ENV": "test"}))
    with TestClient(app) as client:  # runs the ASGI lifespan protocol
        assert client.get("/health").status_code == 200


async def _drive(scope_headers: list[tuple[bytes, bytes]], body: bytes) -> list[dict[str, Any]]:
    sent: list[dict[str, Any]] = []
    called = False

    async def app(scope: Any, receive: Any, send: Any) -> None:
        nonlocal called
        called = True
        await receive()
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    messages = [{"type": "http.request", "body": body, "more_body": False}]

    async def receive() -> dict[str, Any]:
        return messages.pop(0) if messages else {"type": "http.disconnect"}

    async def send(message: Any) -> None:
        sent.append(message)

    scope = {"type": "http", "method": "POST", "headers": scope_headers}
    await SecurityMiddleware(app)(scope, receive, send)
    return sent


@pytest.mark.parametrize("length", [b"abc", b"-1"])
def test_unparseable_content_length_uses_streaming_limit(length: bytes) -> None:
    small = asyncio.run(_drive([(b"content-length", length)], b"{}"))
    assert small[0]["status"] == 204
    big = asyncio.run(_drive([(b"content-length", length)], b" " * (MAX_BODY_BYTES + 1)))
    assert big[0]["status"] == 413


def test_client_disconnect_before_body_is_not_an_error(
    request_log: pytest.LogCaptureFixture,
) -> None:
    # Review Q-96 and Q-99: no response is sent, nothing is logged at ERROR, and the request
    # line records the outcome with a null status.
    reached = False

    async def app(scope: Any, receive: Any, send: Any) -> None:
        nonlocal reached
        reached = True

    sent: list[Any] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.disconnect"}

    async def send(message: Any) -> None:
        sent.append(message)

    scope = {"type": "http", "method": "POST", "headers": []}
    asyncio.run(SecurityMiddleware(app)(scope, receive, send))
    assert not reached
    assert sent == []
    assert all(r.levelno < logging.ERROR for r in request_log.records)
    record = _records(request_log)[-1]
    assert record["status"] is None
    assert record["outcome"] == "client_disconnected"


def test_cancellation_propagates_and_is_logged_as_aborted(
    request_log: pytest.LogCaptureFixture,
) -> None:
    async def app(scope: Any, receive: Any, send: Any) -> None:
        raise asyncio.CancelledError

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Any) -> None:
        raise AssertionError("no response may be sent")

    scope = {"type": "http", "method": "GET", "headers": []}
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(SecurityMiddleware(app)(scope, receive, send))
    record = _records(request_log)[-1]
    assert record["status"] is None
    assert record["outcome"] == "aborted"


def test_loggable_field_names_are_exactly_the_contract_property_names() -> None:
    # Review SEC-02: names outside this list are logged as "?", so it must not drift.
    document = yaml.safe_load(
        (Path(__file__).resolve().parents[3] / "contracts" / "openapi.yaml").read_text("utf-8")
    )
    names: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            properties = node.get("properties")
            if isinstance(properties, dict):
                names.update(str(name) for name in properties)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(document["components"]["schemas"])
    assert set(routes._CONTRACT_FIELD_NAMES) == names
    assert routes._loggable_pointer("/trip/Rue de la Paix/0/amount") == "/trip/?/0/amount"
