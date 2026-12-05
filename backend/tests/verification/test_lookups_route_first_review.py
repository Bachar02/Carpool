"""Agent 5 independent review of the route-first lookups. Providers are fakes (MOCK): no network."""

from __future__ import annotations

import asyncio
import logging

import httpx2
import pytest

from carpool_eval.config import ConfigurationError, load_settings
from tests.api.lookup_support import (
    JSON_HEADERS,
    FakeTime,
    FakeTransport,
    feature,
    make_client,
    places_reply,
    reply,
    route_reply,
)

SECRET = "ZZSECRETPLACE"  # pragma: allowlist secret
BODY = {
    "origin": {"lat": "11.1111111", "lon": "22.2222222"},
    "destination": {"lat": "33.3333333", "lon": "44.4444444"},
}
FORBIDDEN = (SECRET, "11.1111111", "22.2222222", "33.3333333", "44.4444444")


class _Collect(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(f"{record.name} {record.getMessage()} {record.exc_info}")


@pytest.mark.parametrize(
    "answer",
    [
        httpx2.ReadTimeout(f"{SECRET} 11.1111111"),
        httpx2.ConnectError(f"{SECRET}"),
        httpx2.RemoteProtocolError(f"{SECRET}"),
        OSError(f"{SECRET}"),
        ValueError(f"{SECRET} 11.1111111"),  # unexpected: becomes a 500
        reply(SECRET.encode(), status=302, headers={"location": f"https://evil.invalid/{SECRET}"}),
        reply(SECRET.encode(), status=429),
        reply(SECRET.encode(), status=500),
        reply(SECRET.encode(), headers={"content-encoding": "gzip"}),
        reply(b"x" * (9 * 1024 * 1024)),
        reply({"error_code": 999, "error": SECRET}, status=400),
        reply({"features": [{"geometry": SECRET}], "trip": SECRET}),
    ],
    ids=lambda a: type(a).__name__,
)
@pytest.mark.parametrize("path", ["/v1/places/search", "/v1/routes"])
def test_no_place_reaches_any_logger_or_response(
    path: str, answer: object, capsys: pytest.CaptureFixture[str]
) -> None:
    collect = _Collect()
    root = logging.getLogger()
    request_log = logging.getLogger("carpool_eval.request")
    level = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(collect)
    request_log.addHandler(collect)
    try:
        transport = FakeTransport(answer)
        client = make_client(transport)
        body = {"query": SECRET} if "places" in path else BODY
        response = client.post(path, json=body, headers=JSON_HEADERS)
    finally:
        root.removeHandler(collect)
        request_log.removeHandler(collect)
        root.setLevel(level)
    assert response.status_code >= 400
    assert len(transport.requests) == 1, "no retry, no redirect following"
    captured = capsys.readouterr()
    text = "\n".join(collect.lines) + captured.out + captured.err + response.text
    assert collect.lines
    for forbidden in FORBIDDEN:
        assert forbidden not in text


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org",
        "file:///etc/passwd",
        "https://user:pw@example.org",  # pragma: allowlist secret
        "https://example.org?x=1",
        "https://example.org#x",
        "https://exa mple.org",
        "http://127.0.0.1.evil.example",
        "//example.org",
        "https://example.org:99999",
    ],
)
def test_unsafe_provider_urls_stop_startup(url: str) -> None:
    with pytest.raises(ConfigurationError):
        load_settings({"CARPOOL_ENV": "test", "CARPOOL_PHOTON_URL": url})


class _FrozenTime(FakeTime):
    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(0)  # concurrent callers all arrive at the same instant


def test_one_caller_can_exhaust_the_shared_provider_budget() -> None:
    """Records current behaviour: there is no per-client limit (ADR-0010 'before public deployment')."""
    transport = FakeTransport(*[places_reply(feature(name="Paris")) for _ in range(8)])

    async def run() -> list[int]:
        app = make_client(transport, time=_FrozenTime()).app
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://test"
        ) as client:
            responses = await asyncio.gather(
                *[client.post("/v1/places/search", json={"query": "Paris"}) for _ in range(8)]
            )
        return [r.status_code for r in responses]

    statuses = asyncio.run(run())
    assert statuses.count(200) == 3  # now, +1 s, +2 s; everyone else is refused
    assert statuses.count(429) == 5


def test_route_response_over_the_limit_is_refused() -> None:
    client = make_client(FakeTransport(route_reply(), reply(b"{}"), reply(b"x" * (9 << 20))))
    response = client.post("/v1/routes", json=BODY, headers=JSON_HEADERS)
    assert response.status_code == 200
    assert "road_breakdown" not in response.json()["routes"][0]
