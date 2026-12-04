"""ASGI middleware: request id, body limit, security headers and the request log.

* The 16 KiB body limit (L15) is enforced while reading, including chunked bodies, before any
  JSON parsing (ADR-0007 §4). A declared ``Content-Length`` above the limit is rejected
  without reading.
* Every response gets the security headers of ADR-0007 §3 and a server-generated
  ``X-Request-Id`` (ADR-0005). No CORS headers are ever sent.
* One structured log line per request: request id, method, route template, status (null if
  no response was started), latency, an ``outcome`` for disconnects, exceptions and aborts
  and, for 422, the error pointers and codes. Never bodies, query strings, IPs or values.
"""

from __future__ import annotations

import json
import logging
import time
import traceback
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any, Final

from carpool_eval.api.responses import PROBLEM_MEDIA_TYPE, problem_body

type Scope = MutableMapping[str, Any]
type Message = MutableMapping[str, Any]
type Receive = Callable[[], Awaitable[Message]]
type Send = Callable[[Message], Awaitable[None]]
type ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

MAX_BODY_BYTES: Final = 16 * 1024  # L15
REQUEST_LOGGER_NAME: Final = "carpool_eval.request"
STATE_KEY: Final = "carpool_eval"

SECURITY_HEADERS: Final[tuple[tuple[bytes, bytes], ...]] = (
    # API responses are data, never documents: the strictest CSP applies.
    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"permissions-policy", b"geolocation=(), camera=(), microphone=()"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"cache-control", b"no-store"),
)

_logger = logging.getLogger(REQUEST_LOGGER_NAME)


class _BodyTooLargeError(Exception):
    pass


async def _read_limited_body(scope: Scope, receive: Receive) -> list[Message]:
    """Read all ``http.request`` messages, failing as soon as the limit is exceeded.

    A declared ``Content-Length`` above the limit fails before anything is read.
    """
    declared = _declared_length(scope)
    if declared is not None and declared > MAX_BODY_BYTES:
        raise _BodyTooLargeError
    messages: list[Message] = []
    total = 0
    while True:
        message = await receive()
        messages.append(message)
        if message["type"] != "http.request":
            return messages
        total += len(message.get("body", b""))
        if total > MAX_BODY_BYTES:
            raise _BodyTooLargeError
        if not message.get("more_body", False):
            return messages


def _declared_length(scope: Scope) -> int | None:
    for name, value in scope.get("headers", []):
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


class SecurityMiddleware:
    """Outermost middleware: request id, body limit, headers, request log."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        state: dict[str, Any] = {"request_id": request_id, "errors": None}
        scope.setdefault("state", {})[STATE_KEY] = state
        started = time.perf_counter()
        status_holder: dict[str, Any] = {"status": 500, "started": False}

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
                status_holder["started"] = True
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if not name.lower().startswith(b"access-control-")
                ]
                headers.extend(SECURITY_HEADERS)
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)

        try:
            failed = False
            too_large = False
            try:
                buffered = await _read_limited_body(scope, receive)
                if buffered and buffered[-1]["type"] == "http.disconnect":
                    # The client left before sending its whole body: nobody to answer, and
                    # not a server fault (review Q-96).
                    state["outcome"] = "client_disconnected"
                    return

                async def replay() -> Message:
                    if buffered:
                        return buffered.pop(0)
                    return await receive()

                await self.app(scope, replay, send_with_headers)
            except _BodyTooLargeError:
                too_large = True
            except Exception as exc:  # noqa: BLE001 - last-resort handler (review Q-55, Q-97)
                # Handled here, inside the header-adding wrapper, so a 500 still carries the
                # security headers and request id. Only the exception type and code locations
                # are logged: exception messages could contain submitted values (ADR-0005).
                failed = True
                state["outcome"] = "exception"
                _log_exception(request_id, exc)
            # Responses for handled failures are sent outside the except blocks, so a transport
            # error while sending them does not chain the original exception, whose message may
            # hold submitted values, as its __context__ (review Q-101).
            if failed and not status_holder["started"]:
                await _send_problem(
                    send_with_headers, 500, "internal_error", "Unexpected server error."
                )
            elif too_large:
                await _send_problem(
                    send_with_headers, 413, "payload_too_large", "Body exceeds 16 KiB."
                )
        except BaseException:  # cancellation, shutdown or a failed send: record, never handle
            state.setdefault("outcome", "aborted")
            raise
        finally:
            # status is null when no response was started (review Q-99).
            status = status_holder["status"] if status_holder["started"] else None
            self._log(scope, state, status, started)

    @staticmethod
    def _log(scope: Scope, state: dict[str, Any], status: int | None, started: float) -> None:
        route = scope.get("route")
        template = getattr(route, "path", None) or "unmatched"
        record: dict[str, Any] = {
            "event": "request",
            "request_id": state["request_id"],
            "method": scope.get("method"),
            "route": template,
            "status": status,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
        if state.get("errors"):
            record["errors"] = state["errors"]
        if state.get("outcome"):
            record["outcome"] = state["outcome"]  # client_disconnected, exception or aborted
        _logger.info(json.dumps(record, separators=(",", ":")))


def _log_exception(request_id: str, exc: Exception) -> None:
    # Deliberately not logger.exception: the traceback text would include the message.
    _logger.error(
        json.dumps(
            {
                "event": "unhandled_exception",
                "request_id": request_id,
                "exception": type(exc).__name__,
                "frames": [
                    f"{frame.filename}:{frame.lineno}:{frame.name}"
                    for frame in traceback.extract_tb(exc.__traceback__)
                ],
            },
            separators=(",", ":"),
        )
    )


async def _send_problem(send: Send, status: int, code: str, detail: str) -> None:
    body = json.dumps(problem_body(status, code, detail)).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", PROBLEM_MEDIA_TYPE.encode("ascii")),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
