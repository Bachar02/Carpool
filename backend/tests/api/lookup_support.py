"""Test doubles for the lookup tests. All provider data here is synthetic (MOCK): no network.

Response shapes follow the probed examples in ``docs/data/research/route-first-providers.md``.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import yaml
from fastapi.testclient import TestClient

from carpool_eval.adapters.http import Timing
from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock
from tests.contract.conformance import FORMAT_CHECKER, ContractValidator

REPO_ROOT = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 4, 10, 30, 15, 123456, tzinfo=UTC)
JSON_HEADERS = {"content-type": "application/json"}

type Handler = Callable[[httpx2.Request], Any]


class _Stream(httpx2.AsyncByteStream):
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for chunk in self._chunks:
            yield chunk


@dataclass(frozen=True)
class Reply:
    """A canned answer. A fresh response is built per request, so a ``Reply`` can be reused."""

    data: bytes
    status: int
    headers: Mapping[str, str]

    def response(self) -> httpx2.Response:
        return httpx2.Response(self.status, headers=dict(self.headers), stream=_Stream([self.data]))


def reply(body: object, status: int = 200, headers: Mapping[str, str] | None = None) -> Reply:
    data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
    return Reply(data, status, headers or {})


class FakeTransport(httpx2.AsyncBaseTransport):
    """Answers each request from a queue; an exception in the queue is raised."""

    def __init__(self, *answers: object) -> None:
        self.answers = list(answers)
        self.requests: list[httpx2.Request] = []

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        await request.aread()
        answer = self.answers.pop(0)
        if callable(answer):
            answer = await answer()
        if isinstance(answer, Exception):
            raise answer
        assert isinstance(answer, Reply)
        return answer.response()


class FakeTime:
    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds
        await asyncio.sleep(0)

    @property
    def timing(self) -> Timing:
        return Timing(self.monotonic, self.sleep)


def make_client(
    transport: FakeTransport | None = None,
    *,
    env: Mapping[str, str] | None = None,
    time: FakeTime | None = None,
) -> TestClient:
    settings = load_settings({"CARPOOL_ENV": "test", **(env or {})})
    return TestClient(
        create_app(
            settings=settings,
            clock=fixed_clock(NOW),
            provider_transport=transport if transport is not None else FakeTransport(),
            timing=(time or FakeTime()).timing,
        )
    )


# ---------------------------------------------------------------- contract conformance


def _document() -> dict[str, Any]:
    path = REPO_ROOT / "contracts" / "lookups.openapi.yaml"
    document: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return document


def assert_conforms(path: str, method: str, response: Any) -> None:
    """The body matches the schema the lookup contract gives for this operation and status."""
    document = _document()
    if response.status_code == 200:
        content = document["paths"][path][method]["responses"]["200"]["content"]
        media = "application/json"
    else:
        content = document["components"]["responses"]["Problem"]["content"]
        media = "application/problem+json"
        assert response.json()["status"] == response.status_code
    assert response.headers["content-type"].split(";")[0] == media
    schema = {**content[media]["schema"], "components": document["components"]}
    validator = ContractValidator(schema, format_checker=FORMAT_CHECKER)
    errors = [error.message for error in validator.iter_errors(response.json())]
    assert not errors, errors


# ---------------------------------------------------------------- synthetic provider data


def encode_polyline(points: list[tuple[float, float]]) -> str:
    """``(lat, lon)`` pairs at six decimals."""
    out: list[str] = []
    previous = (0, 0)
    for lat, lon in points:
        current = (round(lat * 1e6), round(lon * 1e6))
        for value, before in zip(current, previous, strict=True):
            delta = value - before
            bits = ~(delta << 1) if delta < 0 else delta << 1
            while bits >= 0x20:
                out.append(chr((0x20 | (bits & 0x1F)) + 63))
                bits >>= 5
            out.append(chr(bits + 63))
        previous = current
    return "".join(out)


SHAPE = encode_polyline([(36.8065, 10.1815), (36.4, 10.5), (35.8288, 10.6405)])


def trip(length: float = 154.675, time: float = 7137.587, **changes: Any) -> dict[str, Any]:
    result: dict[str, Any] = {
        "summary": {"length": length, "time": time, "has_toll": True, "has_ferry": False},
        "legs": [{"shape": SHAPE, "elevation": [7.2, 2.4, 10.4, 5.0]}],
        "units": "kilometers",
        "status": 0,
    }
    result.update(changes)
    return result


def route_reply(*trips: dict[str, Any]) -> Reply:
    first, *others = trips or (trip(),)
    body: dict[str, Any] = {"trip": first}
    if others:
        body["alternates"] = [{"trip": item} for item in others]
    return reply(body)


def trace_reply(*edges: tuple[str, float]) -> Any:
    edges = edges or (("motorway", 142.3), ("trunk", 7.2), ("primary", 4.675), ("residential", 0.5))
    return reply(
        {"units": "kilometers", "edges": [{"road_class": c, "length": n} for c, n in edges]}
    )


def feature(**properties: Any) -> dict[str, Any]:
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": {"type": "Point", "coordinates": [10.6405254, 35.8288284]},
    }


def places_reply(*features: dict[str, Any]) -> Any:
    return reply({"type": "FeatureCollection", "features": list(features)})
