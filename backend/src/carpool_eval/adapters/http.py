"""Bounded, quiet HTTP access to one provider (ADR-0010 §3).

* One request per ``interval`` per provider; a caller waits at most ``max_wait`` for a slot.
* No redirects are followed at all, no retries, no cookies, no proxy or netrc from the
  environment. A response larger than ``max_bytes`` or content-encoded is refused (identity is
  requested, so a small compressed body cannot expand past the bound).
* **URLs and bodies are never logged.** The HTTP library's own loggers are disabled because
  they record request URLs, which hold typed places. Failures carry a reason only.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

import httpx2

from carpool_eval.ports.providers import LookupFailure, LookupFailureReason

USER_AGENT: Final = "carpool-eval/0.1"
_LIBRARY_LOGGERS: Final = (
    "httpx2",
    "httpcore2.connection",
    "httpcore2.http11",
    "httpcore2.http2",
    "httpcore2.proxy",
    "httpcore2.socks",
)


def silence_http_library_logging() -> None:
    for name in _LIBRARY_LOGGERS:
        logging.getLogger(name).disabled = True


@dataclass(frozen=True, slots=True)
class Timing:
    """Injected so tests neither wait nor depend on the wall clock."""

    monotonic: Callable[[], float] = time.monotonic
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep


class RateLimiter:
    """Spaces request starts by ``interval`` seconds. Single event loop; no persistence."""

    def __init__(self, timing: Timing, *, interval: float = 1.0, max_wait: float = 2.0) -> None:
        self._timing = timing
        self._interval = interval
        self._max_wait = max_wait
        self._next_free = float("-inf")

    async def acquire(self) -> bool:
        """Reserve the next slot and wait for it, or return ``False`` if it is too far off."""
        now = self._timing.monotonic()
        slot = max(now, self._next_free)
        if slot - now > self._max_wait:
            return False
        self._next_free = slot + self._interval  # reserved before awaiting: no race
        if slot > now:
            await self._timing.sleep(slot - now)
        return True


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    status: int
    body: bytes


class ProviderClient:
    def __init__(
        self,
        *,
        base_url: str,
        timeout: float,
        max_bytes: int,
        timing: Timing,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        silence_http_library_logging()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_bytes = max_bytes
        self._limiter = RateLimiter(timing)
        self._transport = transport

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        payload: Mapping[str, Any] | None = None,
        timeout: float | None = None,
    ) -> ProviderResponse | LookupFailure:
        """One attempt. 200 and 400 are returned with their body; other statuses are failures."""
        if not await self._limiter.acquire():
            return LookupFailure(LookupFailureReason.RATE_LIMITED)
        limit = self._timeout if timeout is None else min(timeout, self._timeout)
        try:
            async with asyncio.timeout(limit):  # total time, not only per read
                return await self._send(method, path, params, payload, limit)
        except (TimeoutError, httpx2.TimeoutException):
            return LookupFailure(LookupFailureReason.TIMEOUT)
        except (httpx2.HTTPError, httpx2.InvalidURL, OSError):
            return LookupFailure(LookupFailureReason.UNAVAILABLE)

    async def _send(
        self,
        method: str,
        path: str,
        params: Mapping[str, str] | None,
        payload: Mapping[str, Any] | None,
        timeout: float,
    ) -> ProviderResponse | LookupFailure:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        }
        async with (
            httpx2.AsyncClient(
                follow_redirects=False,
                trust_env=False,
                timeout=timeout,
                transport=self._transport,
            ) as client,
            client.stream(
                method,
                self._base_url + path,
                params=None if params is None else dict(params),
                json=payload,
                headers=headers,
            ) as response,
        ):
            if response.status_code == 429:
                return LookupFailure(LookupFailureReason.RATE_LIMITED)
            if response.status_code not in (200, 400):
                return LookupFailure(LookupFailureReason.UNAVAILABLE)
            if response.headers.get("content-encoding", "identity").lower() != "identity":
                return LookupFailure(LookupFailureReason.BAD_RESPONSE)
            body = bytearray()
            async for chunk in response.aiter_raw():
                body += chunk
                if len(body) > self._max_bytes:
                    return LookupFailure(LookupFailureReason.BAD_RESPONSE)
            return ProviderResponse(response.status_code, bytes(body))


# ---------------------------------------------------------------- strict response parsing


class MalformedResponseError(ValueError):
    """The provider's answer does not have the expected shape. Never carries its content."""


def _reject_constant(_name: str) -> None:
    raise MalformedResponseError("non-standard JSON constant")


def parse_object(body: bytes) -> dict[str, Any]:
    """A JSON object with non-integers as ``Decimal`` (no binary rounding)."""
    try:
        value = json.loads(
            body.decode("utf-8"), parse_float=Decimal, parse_constant=_reject_constant
        )
    except (ValueError, ArithmeticError, RecursionError):
        raise MalformedResponseError("not JSON") from None
    return as_object(value)


def as_object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MalformedResponseError("expected an object")
    return value


def as_list(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise MalformedResponseError("expected an array")
    return value


def as_string(value: object) -> str:
    if not isinstance(value, str):
        raise MalformedResponseError("expected a string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise MalformedResponseError("string is not valid Unicode") from None
    return value


def as_number(value: object, minimum: int, maximum: int) -> Decimal:
    """A finite number within bounds (bounds also keep later exact arithmetic small)."""
    if isinstance(value, bool) or not isinstance(value, int | Decimal):
        raise MalformedResponseError("expected a number")
    number = Decimal(value)
    if not (number.is_finite() and minimum <= number <= maximum):
        raise MalformedResponseError("number out of range")
    return number
