"""``Route.speed_profile`` and ``GET /v1/vehicles/search``. Synthetic (MOCK) data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest

from tests.api.lookup_support import (
    JSON_HEADERS,
    FakeTransport,
    assert_conforms,
    make_client,
    reply,
    route_reply,
    trip,
)
from tests.api.test_lookups_snapshots import MARKET, VEHICLE, write

ROUTES = "/v1/routes"
SEARCH = "/v1/vehicles/search"
POINTS = {
    "origin": {"lat": "36.8", "lon": "10.1"},
    "destination": {"lat": "35.8", "lon": "10.6"},
}


def _route(*edges: dict[str, Any]) -> tuple[dict[str, Any], FakeTransport]:
    transport = FakeTransport(
        route_reply(trip(100.0)),
        reply({"error_code": 442}, 400),
        reply({"units": "kilometers", "edges": list(edges)}),
    )
    response = make_client(transport).post(ROUTES, content=json.dumps(POINTS), headers=JSON_HEADERS)
    assert_conforms(ROUTES, "post", response)
    return response.json()["routes"][0], transport


def edge(length: float, speed: object) -> dict[str, Any]:
    return {"road_class": "motorway", "length": length, "speed": speed}


def test_speed_profile_bands_include_their_lower_bound() -> None:
    route, transport = _route(
        edge(5, 29), edge(5, 30), edge(15, 59), edge(25, 60), edge(30, 90), edge(20, 130)
    )
    assert route["speed_profile"] == [
        {"speed_band": "under_30", "distance_km": "5.000", "share_percent": "5.0"},
        {"speed_band": "30_to_60", "distance_km": "20.000", "share_percent": "20.0"},
        {"speed_band": "60_to_90", "distance_km": "25.000", "share_percent": "25.0"},
        {"speed_band": "over_90", "distance_km": "50.000", "share_percent": "50.0"},
    ]
    filters = json.loads(transport.requests[2].content)["filters"]
    assert "edge.speed" in filters["attributes"]


@pytest.mark.parametrize("speed", [None, "50", -1, 501])
def test_unusable_speed_omits_only_the_profile(speed: object) -> None:
    route, _ = _route(edge(50, 80), edge(50, speed))
    assert "speed_profile" not in route
    assert route["road_breakdown"][0]["category"] == "motorway"


def test_uncovered_trace_omits_both() -> None:
    route, _ = _route(edge(10, 80))
    assert "speed_profile" not in route
    assert "road_breakdown" not in route


# ---------------------------------------------------------------- vehicle search


def _search(env: dict[str, str] | None, **query: str) -> Any:
    response = make_client(env=env).get(f"{SEARCH}?{urlencode(query)}")
    assert_conforms(SEARCH, "get", response)
    return response


def _pairs(response: Any) -> list[str]:
    return [f"{m['make']} {m['model']}" for m in response.json()["matches"]]


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    names = [
        ("Citroën", "C3"),
        ("Citroën", "C4 Cactus"),
        ("Abarth", "Citroen Tribute"),
        ("Zed", "Alpha"),
        *[("Many", f"M{n:02}") for n in range(30)],
    ]
    vehicles = [
        VEHICLE | {"id": f"us-{n}", "make": make, "model": model}
        for n, (make, model) in enumerate(names)
    ]
    vehicles.append(vehicles[0] | {"id": "us-again"})  # a second variant, one match
    return write(tmp_path, [MARKET], vehicles, [])


def test_make_prefix_first_ignoring_case_and_accents(env: dict[str, str]) -> None:
    expected = ["Citroën C3", "Citroën C4 Cactus", "Abarth Citroen Tribute"]
    assert _pairs(_search(env, market="us", q="CITROEN")) == expected
    assert _pairs(_search(env, market="us", q="citroën")) == expected


def test_every_word_must_occur(env: dict[str, str]) -> None:
    assert _pairs(_search(env, market="us", q="cactus citro")) == ["Citroën C4 Cactus"]
    assert _pairs(_search(env, market="us", q="cactus zed")) == []


def test_results_are_capped_and_alphabetical(env: dict[str, str]) -> None:
    assert _pairs(_search(env, market="us", q="many")) == [f"Many M{n:02}" for n in range(20)]


@pytest.mark.parametrize(("market", "q"), [("de", "citroen"), ("us", "   "), ("us", "́́")])
def test_nothing_to_match(env: dict[str, str], market: str, q: str) -> None:
    assert _search(env, market=market, q=q).json() == {"matches": []}


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({}, [("/market", "required"), ("/q", "required")]),
        ({"market": "us", "q": "a"}, [("/q", "value_out_of_range")]),
        ({"market": "us", "q": "a" * 61}, [("/q", "value_out_of_range")]),
        ({"market": "m" * 9, "q": "ab"}, [("/market", "value_out_of_range")]),
        ({"market": "us", "q": "ab", "x": "1"}, [("/x", "unknown_field")]),
    ],
)
def test_search_validation(query: dict[str, str], expected: list[Any]) -> None:
    response = _search(None, **query)
    assert response.status_code == 422
    assert [(e["pointer"], e["code"]) for e in response.json()["errors"]] == expected


def test_committed_snapshot_is_searchable() -> None:
    assert _pairs(_search(None, market="fr", q="renault clio"))
