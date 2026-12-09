"""Place search and routing against fake transports: success, failures, limits and privacy."""

from __future__ import annotations

import asyncio
import json
import logging
from fractions import Fraction
from typing import Any

import httpx2
import pytest

from carpool_eval.adapters import valhalla
from carpool_eval.adapters.geometry import decode_polyline, simplify
from carpool_eval.adapters.http import MalformedResponseError, RateLimiter
from tests.api.lookup_support import (
    JSON_HEADERS,
    SHAPE,
    FakeTime,
    FakeTransport,
    Reply,
    assert_conforms,
    feature,
    make_client,
    places_reply,
    reply,
    route_reply,
    trace_reply,
    trip,
)

SEARCH = "/v1/places/search"
ROUTES = "/v1/routes"
ENDPOINTS = {
    SEARCH: {"query": "Sousse"},
    ROUTES: {
        "origin": {"lat": "36.8065", "lon": "10.1815"},
        "destination": {"lat": "35.8288", "lon": "10.6405"},
    },
}
NO_AVOID = reply({"error_code": 442}, 400)


def post(client: Any, path: str, body: object = None) -> Any:
    payload = ENDPOINTS[path] if body is None else body
    return client.post(path, content=json.dumps(payload), headers=JSON_HEADERS)


# ---------------------------------------------------------------- places


def test_place_search_maps_photon_features() -> None:
    transport = FakeTransport(
        places_reply(
            feature(name="Sousse", state="Gouvernorat Sousse", country="Tunisie", countrycode="TN"),
            feature(street="Rue de Test", housenumber="4", city="Sousse", countrycode="??"),
            feature(country="nothing to show"),
        )
    )
    response = post(make_client(transport), SEARCH, {"query": "Sous & co", "language": "fr"})
    assert response.status_code == 200
    assert_conforms(SEARCH, "post", response)
    assert response.json()["places"] == [
        {
            "label": "Sousse",
            "context": "Gouvernorat Sousse, Tunisie",
            "country_code": "TN",
            "location": {"lat": "35.8288284", "lon": "10.6405254"},
        },
        {
            "label": "4 Rue de Test",
            "context": "Sousse",
            "location": {"lat": "35.8288284", "lon": "10.6405254"},
        },
    ]
    (request,) = transport.requests
    assert request.url.scheme == "https"
    assert request.url.host == "photon.komoot.io"
    assert request.url.path == "/api/"
    assert dict(request.url.params) == {"q": "Sous & co", "limit": "6", "lang": "fr"}
    assert request.headers["user-agent"] == "carpool-eval/0.1"
    assert request.headers["accept-encoding"] == "identity"
    assert "cookie" not in request.headers
    assert "referer" not in request.headers


def test_near_is_sent_as_photon_location_bias() -> None:
    transport = FakeTransport(places_reply(feature(name="Ariana")))
    body = {"query": "Ariana", "language": "en", "near": {"lat": "36.879", "lon": "10.3277"}}
    response = post(make_client(transport), SEARCH, body)
    assert response.status_code == 200
    (request,) = transport.requests
    assert dict(request.url.params) == {
        "q": "Ariana",
        "limit": "6",
        "lang": "en",
        "lat": "36.879",
        "lon": "10.3277",
    }


def test_administrative_boundaries_rank_after_other_places() -> None:
    # Photon's English answer for "Ariana" (2026-12-09): the governorate boundary first, its
    # point about 12 km north of the town.
    transport = FakeTransport(
        places_reply(
            feature(name="Ariana", osm_key="boundary", type="state", country="Tunisia"),
            feature(name="Ariana", osm_key="place", type="city", state="Gouvernorat Ariana"),
            feature(name="Ariana", osm_key="place", type="hamlet", state="Emilia-Romagna"),
        )
    )
    places = post(make_client(transport), SEARCH, {"query": "Ariana"}).json()["places"]
    assert [p["context"] for p in places] == ["Gouvernorat Ariana", "Emilia-Romagna", "Tunisia"]


def test_place_search_may_be_empty_and_is_capped_at_six() -> None:
    assert post(make_client(FakeTransport(places_reply())), SEARCH).json()["places"] == []
    many = places_reply(*[feature(name=f"P{n}") for n in range(9)])
    assert len(post(make_client(FakeTransport(many)), SEARCH).json()["places"]) == 6


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"[]",
        {},
        {"features": {}},
        {"features": [1]},
        {"features": [{"geometry": {"type": "Line", "coordinates": [1, 2]}, "properties": {}}]},
        {"features": [{"geometry": {"type": "Point", "coordinates": [1]}, "properties": {}}]},
        {"features": [{"geometry": {"type": "Point", "coordinates": [1, 91]}, "properties": {}}]},
        {"features": [{"geometry": {"type": "Point", "coordinates": ["1", 2]}, "properties": {}}]},
        {"features": [feature(name=5)]},
        {"features": [feature(name="\ud800")]},
        b'{"features": NaN}',
    ],
)
def test_malformed_place_response_is_provider_unavailable(body: object) -> None:
    response = post(make_client(FakeTransport(reply(body))), SEARCH)
    assert response.status_code == 502
    assert response.json()["code"] == "provider_unavailable"
    assert_conforms(SEARCH, "post", response)


# ---------------------------------------------------------------- shared failure handling


async def _hang() -> Reply:
    await asyncio.sleep(30)
    raise AssertionError("not reached")


@pytest.mark.parametrize("path", [SEARCH, ROUTES])
@pytest.mark.parametrize(
    ("answer", "status", "code"),
    [
        (httpx2.ReadTimeout("t"), 504, "provider_timeout"),
        (httpx2.ConnectError("c"), 502, "provider_unavailable"),
        (reply({}, 429), 429, "rate_limited"),
        (reply({}, 503), 502, "provider_unavailable"),
        (reply({}, 302, {"location": "https://elsewhere.example/"}), 502, "provider_unavailable"),
        (reply({}, 301, {"location": "/other"}), 502, "provider_unavailable"),
        (reply(b" " * (9 * 1024 * 1024)), 502, "provider_unavailable"),
        (reply({}, 200, {"content-encoding": "gzip"}), 502, "provider_unavailable"),
    ],
)
def test_provider_failures_map_to_problems_without_retry(
    path: str, answer: object, status: int, code: str
) -> None:
    transport = FakeTransport(answer)
    response = post(make_client(transport), path)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert_conforms(path, "post", response)
    assert len(transport.requests) == 1  # no retry, no redirect followed


def test_total_time_is_bounded() -> None:
    client = make_client(FakeTransport(_hang), env={"CARPOOL_PHOTON_TIMEOUT_SECONDS": "1"})
    assert post(client, SEARCH).status_code == 504


@pytest.mark.parametrize(
    ("path", "name"), [(SEARCH, "CARPOOL_PHOTON_ENABLED"), (ROUTES, "CARPOOL_VALHALLA_ENABLED")]
)
def test_disabled_provider_is_never_called(path: str, name: str) -> None:
    transport = FakeTransport()
    response = post(make_client(transport, env={name: "false"}), path)
    assert (response.status_code, response.json()["code"]) == (502, "provider_unavailable")
    assert transport.requests == []


def test_configured_base_url_is_used() -> None:
    transport = FakeTransport(places_reply())
    env = {"CARPOOL_PHOTON_URL": "http://127.0.0.1:2322/photon/"}
    post(make_client(transport, env=env), SEARCH)
    assert str(transport.requests[0].url).startswith("http://127.0.0.1:2322/photon/api/?")


def test_rate_limiter_waits_briefly_then_refuses() -> None:
    time = FakeTime()

    async def run() -> list[bool]:
        limiter = RateLimiter(time.timing)

        async def never_advance(_seconds: float) -> None:
            return None

        results = [await limiter.acquire(), await limiter.acquire()]
        assert time.slept == [1.0]
        frozen = RateLimiter(type(time.timing)(lambda: 0.0, never_advance))
        results += [await frozen.acquire() for _ in range(4)]
        return results

    assert asyncio.run(run()) == [True, True, True, True, True, False]


def test_rate_limited_locally_returns_429_and_providers_are_independent() -> None:
    transport = FakeTransport(
        *[places_reply() for _ in range(3)], route_reply(), NO_AVOID, NO_AVOID
    )
    time = FakeTime()
    client = make_client(transport, time=time)

    async def no_advance(seconds: float) -> None:
        return None

    time.sleep = no_advance  # type: ignore[method-assign]
    frozen = make_client(transport, time=time)
    statuses = [post(frozen, SEARCH).status_code for _ in range(4)]
    assert statuses == [200, 200, 200, 429]
    assert post(client, ROUTES).status_code == 200


# ---------------------------------------------------------------- routes


def test_routes_success_with_avoid_variant_breakdown_and_elevation() -> None:
    avoid = trip(147.649, 14612.0)
    avoid["summary"]["has_toll"] = False
    transport = FakeTransport(
        route_reply(), route_reply(avoid), trace_reply(), trace_reply(("primary", 147.649))
    )
    time = FakeTime()
    response = post(make_client(transport, time=time), ROUTES)
    assert response.status_code == 200
    assert_conforms(ROUTES, "post", response)
    body = response.json()
    first, second = body["routes"]
    assert (first["id"], first["variant"]) == ("route-1", "recommended")
    assert (second["id"], second["variant"]) == ("route-2", "avoid_motorways_tolls")
    assert first["distance"] == {"value": "154.675", "unit": "km"}
    assert first["duration_seconds"] == 7138
    assert first["elevation"] == {"ascent_m": "8", "descent_m": "10"}
    assert (first["has_toll"], first["has_ferry"]) == (True, False)
    assert first["geometry"][0] == [10.1815, 36.8065]
    assert first["road_breakdown"] == [
        {"category": "motorway", "distance_km": "142.300", "share_percent": "92.0"},
        {"category": "major", "distance_km": "11.875", "share_percent": "7.7"},
        {"category": "local", "distance_km": "0.500", "share_percent": "0.3"},
    ]
    assert body["provenance"] == {
        "provider_id": "fossgis_valhalla",
        "retrieved_at": "2026-12-04T10:30:15Z",
    }
    assert [r.url.path for r in transport.requests] == [
        "/route",
        "/route",
        "/trace_attributes",
        "/trace_attributes",
    ]
    assert all(r.method == "POST" and not r.url.query for r in transport.requests)
    sent = [json.loads(r.content) for r in transport.requests]
    assert sent[0]["locations"][0] == {"lat": 36.8065, "lon": 10.1815}
    assert sent[0]["alternates"] == 2
    assert sent[1]["costing_options"] == {"auto": {"use_tolls": 0.0, "use_highways": 0.0}}
    assert sent[2]["encoded_polyline"] == SHAPE
    assert time.slept == [1.0, 1.0, 1.0]  # one request per second


def test_identical_avoid_route_and_unavailable_extras_are_omitted() -> None:
    bare = trip(legs=[{"shape": SHAPE}], summary={"length": 10.0005, "time": 60})
    transport = FakeTransport(route_reply(bare), route_reply(bare), reply({}, 400))
    response = post(make_client(transport), ROUTES)
    assert_conforms(ROUTES, "post", response)
    (route,) = response.json()["routes"]
    assert route["distance"]["value"] == "10.001"  # half away from zero, exact
    assert set(route) == {"id", "variant", "distance", "duration_seconds", "geometry"}


def test_alternatives_are_capped_and_keep_a_place_for_the_avoid_route() -> None:
    avoid = trip(300.0, 20000.0)
    transport = FakeTransport(
        route_reply(trip(), trip(160.0), trip(170.0)),
        route_reply(avoid),
        reply({}, 503),
        reply(b"bad"),
        httpx2.ReadTimeout("t"),
    )
    response = post(make_client(transport), ROUTES)
    assert_conforms(ROUTES, "post", response)
    assert [r["variant"] for r in response.json()["routes"]] == [
        "recommended",
        "alternative",
        "avoid_motorways_tolls",
    ]
    assert all("road_breakdown" not in r for r in response.json()["routes"])
    assert [r.url.path for r in transport.requests][2:] == ["/trace_attributes"] * 3


def test_alternatives_get_road_mix_and_speeds_too() -> None:
    # Bug of 2026-12-05 (Ariana to La Marsa): an alternative route showed no road mix or speeds
    # because alternatives were never traced.
    speeds = reply(
        {
            "units": "kilometers",
            "edges": [{"road_class": "primary", "length": 154.675, "speed": 70}],
        }
    )
    transport = FakeTransport(route_reply(trip(), trip(time=7500.0)), NO_AVOID, speeds, speeds)
    routes = post(make_client(transport), ROUTES).json()["routes"]
    assert [r["variant"] for r in routes] == ["recommended", "alternative"]
    for route in routes:
        assert route["road_breakdown"] == [
            {"category": "major", "distance_km": "154.675", "share_percent": "100.0"}
        ]
        assert route["speed_profile"] == [
            {"speed_band": "60_to_90", "distance_km": "154.675", "share_percent": "100.0"}
        ]


@pytest.mark.parametrize(
    "trace",
    [
        trace_reply(("motorway", 10.0)),  # does not cover the route
        reply({"units": "miles", "edges": []}),
        reply({"units": "kilometers"}),
        httpx2.ReadTimeout("t"),
        reply({}, 429),
    ],
)
def test_bad_trace_omits_the_breakdown_only(trace: object) -> None:
    transport = FakeTransport(route_reply(), NO_AVOID, trace)
    response = post(make_client(transport), ROUTES)
    assert response.status_code == 200
    assert "road_breakdown" not in response.json()["routes"][0]


def test_ferry_and_unknown_road_classes_are_other() -> None:
    edges = [{"road_class": "motorway", "use": "ferry", "length": 4}, {"length": 6}]
    shares = valhalla.road_breakdown(
        json.dumps({"units": "kilometers", "edges": edges}).encode(), Fraction(10)
    )
    assert shares is not None
    assert [(s.category.value, s.share_percent) for s in shares] == [("other", "100.0")]


def test_slow_provider_skips_optional_calls() -> None:
    time = FakeTime()

    async def slow() -> Reply:
        time.now += 9
        return route_reply()

    transport = FakeTransport(slow)
    response = post(make_client(transport, time=time), ROUTES)
    assert response.status_code == 200
    assert len(transport.requests) == 1


def test_multi_leg_or_sentinel_elevation_is_omitted() -> None:
    legs = [{"shape": SHAPE, "elevation": [1, 32768]}, {"shape": SHAPE, "elevation": [1, 2]}]
    transport = FakeTransport(route_reply(trip(legs=legs)), NO_AVOID)
    (route,) = post(make_client(transport), ROUTES).json()["routes"]
    assert "elevation" not in route
    assert "road_breakdown" not in route
    assert len(transport.requests) == 2


@pytest.mark.parametrize("error_code", [154, 170, 171, 442])
def test_no_route(error_code: int) -> None:
    response = post(make_client(FakeTransport(reply({"error_code": error_code}, 400))), ROUTES)
    assert (response.status_code, response.json()["code"]) == (404, "no_route")
    assert_conforms(ROUTES, "post", response)


@pytest.mark.parametrize(
    "answer",
    [
        reply({"error_code": 999}, 400),
        reply({"error_code": [1]}, 400),
        reply(b"{", 400),
        reply({}),
        reply({"trip": trip(units="miles")}),
        reply({"trip": trip(summary={"length": -1, "time": 1})}),
        reply({"trip": trip(summary={"length": "1", "time": 1})}),
        reply(b'{"trip":{"units":"kilometers","summary":{"length":1e999999,"time":1}}}'),
        reply({"trip": trip(summary={"length": 1, "time": 1, "has_toll": "yes"})}),
        reply({"trip": trip(legs=[])}),
        reply({"trip": trip(legs=[{"shape": "\x01"}])}),
        reply({"trip": trip(), "alternates": {}}),
    ],
)
def test_malformed_route_response_is_provider_unavailable(answer: object) -> None:
    response = post(make_client(FakeTransport(answer)), ROUTES)
    assert (response.status_code, response.json()["code"]) == (502, "provider_unavailable")


def test_polyline_decoding_and_simplification() -> None:
    for bad in ("_", "~" * 20, "?"):
        with pytest.raises(MalformedResponseError):
            decode_polyline(bad)
    zigzag = [(n * 0.001, (n % 2) * 0.01) for n in range(60_001)]
    result = simplify(zigzag, 2000)
    assert 2 <= len(result) <= 2000
    assert (result[0], result[-1]) == (zigzag[0], zigzag[-1])
    assert simplify([(0.0, 0.0), (0.0, 0.0)], 2000) == ((0.0, 0.0), (0.0, 0.0))


# ---------------------------------------------------------------- request validation


def _errors(response: Any) -> list[tuple[str, str]]:
    return [(e["pointer"], e["code"]) for e in response.json()["errors"]]


@pytest.mark.parametrize(
    ("path", "body", "expected"),
    [
        (SEARCH, {}, [("/query", "required")]),
        (SEARCH, {"query": "ab"}, [("/query", "value_out_of_range")]),
        (SEARCH, {"query": "a" * 121}, [("/query", "value_out_of_range")]),
        (SEARCH, {"query": None}, [("/query", "invalid_type")]),
        (SEARCH, {"query": "ab\ud800"}, [("/query", "unsupported_value")]),
        (SEARCH, {"query": "abc", "language": "ar"}, [("/language", "unsupported_value")]),
        (SEARCH, {"query": "abc", "language": None}, [("/language", "invalid_type")]),
        (SEARCH, {"query": "abc", "limit": 3}, [("/limit", "unknown_field")]),
        (SEARCH, {"query": "abc", "near": "Tunis"}, [("/near", "invalid_type")]),
        (
            SEARCH,
            {"query": "abc", "near": {"lat": "91", "lon": 10, "alt": "1"}},
            [
                ("/near/alt", "unknown_field"),
                ("/near/lat", "value_out_of_range"),
                ("/near/lon", "invalid_type"),
            ],
        ),
        (ROUTES, {}, [("/destination", "required"), ("/origin", "required")]),
        (
            ROUTES,
            {"origin": "Tunis", "destination": {"lat": 35.8, "lon": "181", "alt": "1"}},
            [
                ("/destination/alt", "unknown_field"),
                ("/destination/lat", "invalid_type"),
                ("/destination/lon", "value_out_of_range"),
                ("/origin", "invalid_type"),
            ],
        ),
        (
            ROUTES,
            {"origin": {"lat": "01"}, "destination": {"lat": "90.0000001", "lon": "1.00000001"}},
            [
                ("/destination/lat", "value_out_of_range"),
                ("/destination/lon", "invalid_decimal"),
                ("/origin/lat", "invalid_decimal"),
                ("/origin/lon", "required"),
            ],
        ),
    ],
)
def test_strict_request_validation(path: str, body: object, expected: list[Any]) -> None:
    transport = FakeTransport()
    response = post(make_client(transport), path, body)
    assert response.status_code == 422
    assert _errors(response) == expected
    assert_conforms(path, "post", response)
    assert transport.requests == []


@pytest.mark.parametrize("path", [SEARCH, ROUTES])
def test_content_type_json_and_method_checks(path: str) -> None:
    client = make_client()
    assert client.post(path, content="{}").status_code == 415
    assert client.post(path, content="{", headers=JSON_HEADERS).status_code == 400
    assert client.post(path, content=" " * 17000, headers=JSON_HEADERS).status_code == 413
    assert client.get(path).status_code == 405


# ---------------------------------------------------------------- privacy


def test_no_place_text_or_coordinate_in_any_log_record(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    names = ("carpool_eval.request",)
    for name in names:
        logging.getLogger(name).addHandler(caplog.handler)
    try:
        transport = FakeTransport(
            places_reply(feature(name="SECRETPLACE")),
            httpx2.ConnectError("failed for SECRETPLACE https://x/?q=SECRETPLACE"),
            reply(b"SECRETPLACE"),
            route_reply(),
            NO_AVOID,
            trace_reply(),
            RuntimeError("SECRETPLACE 36.8065"),
        )
        client = make_client(transport)
        for _ in range(3):
            post(client, SEARCH, {"query": "SECRETPLACE"})
        post(client, ROUTES)
        assert post(client, SEARCH, {"query": "SECRETPLACE"}).status_code == 500
        unknown_field = {"query": "abc", "SECRETPLACE": "SECRETPLACE"}  # pragma: allowlist secret
        post(client, SEARCH, unknown_field)
        post(client, ROUTES, {"origin": {"SECRETPLACE": "36.8065"}})
        post(client, SEARCH, {"query": "abc", "near": {"lat": "36.8065", "lon": "x10.1815"}})
    finally:
        for name in names:
            logging.getLogger(name).removeHandler(caplog.handler)
    assert caplog.records
    text = caplog.text + "".join(record.getMessage() for record in caplog.records)
    for forbidden in ("SECRETPLACE", "36.8065", "10.1815", "photon.komoot", "valhalla1"):
        assert forbidden not in text
    assert "/?:unknown_field" in text
    assert logging.getLogger("httpx2").disabled
