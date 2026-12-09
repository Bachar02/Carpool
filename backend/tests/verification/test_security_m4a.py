"""M4a independent security, privacy and reliability review (Agent 5).

Black box over HTTP through the composition seam (``carpool_eval.main`` / ``carpool_eval.config``,
reached through ``tests.api`` helpers). Providers are fakes (MOCK): no network. Known defects are
``xfail(strict=True)`` with their finding ID from ``docs/reviews/M4a-security-privacy-review.md``:
when a fix lands the test starts passing and the strict marker forces its removal.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from carpool_eval.config import ConfigurationError
from tests.api.conftest import base_request
from tests.api.lookup_support import (
    JSON_HEADERS,
    REPO_ROOT,
    FakeTransport,
    encode_polyline,
    feature,
    make_client,
    places_reply,
    reply,
    trip,
)

REQUEST_LOGGER = "carpool_eval.request"
PLACE = "ZZPLACEQUERYTEXT"
NEAR_LAT = "47.1234567"
NEAR_LON = "-3.7654321"
NEAR = {"lat": NEAR_LAT, "lon": NEAR_LON}
ROUTE_BODY = {
    "origin": {"lat": "11.1111111", "lon": "22.2222222"},
    "destination": {"lat": "33.3333333", "lon": "44.4444444"},
}
PREDICTION_BODY = {
    "vehicle": {
        "powertrain": "petrol",
        "consumption": {"value": "6.5", "unit": "l_per_100km"},
        "rating_cycle": "wltp",
    },
    "route": {"distance_km": "15", "duration_seconds": 1200},
}
POST_ENDPOINTS = ("/v1/evaluations", "/v1/places/search", "/v1/routes", "/v1/predictions")
GET_ENDPOINTS = (
    "/v1/reference",
    "/health",
    "/v1/vehicles",
    "/v1/vehicles/search",
    "/v1/energy-prices",
)
SECURITY_HEADERS = (
    "content-security-policy",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
    "x-frame-options",
    "cache-control",
)


class _Collect(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(f"{record.name} {record.getMessage()} {record.exc_info}")


@contextmanager
def all_logs() -> Iterator[_Collect]:
    """Every record of every logger: the root at DEBUG plus the non-propagating request log."""
    collect = _Collect()
    root = logging.getLogger()
    request_log = logging.getLogger(REQUEST_LOGGER)
    level = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(collect)
    request_log.addHandler(collect)
    try:
        yield collect
    finally:
        root.removeHandler(collect)
        request_log.removeHandler(collect)
        root.setLevel(level)


def post(client: TestClient, path: str, body: object) -> Any:
    return client.post(path, content=json.dumps(body), headers=JSON_HEADERS)


def assert_problem(response: Any, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].split(";")[0] == "application/problem+json"
    body = response.json()
    assert (body["status"], body["code"]) == (status, code)
    assert {"type", "title", "status", "code"} <= body.keys()
    for name in SECURITY_HEADERS:
        assert name in response.headers, name
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["x-request-id"])
    assert not any(name.startswith("access-control-") for name in response.headers)


# ---------------------------------------------------------------- privacy: the `near` field


@pytest.mark.parametrize(
    "answer",
    [
        places_reply(feature(name="Somewhere")),
        httpx2.ConnectError(f"https://photon.example/api/?q={PLACE}&lat={NEAR_LAT}&lon={NEAR_LON}"),
        httpx2.ReadTimeout(f"{NEAR_LAT},{NEAR_LON}"),
        reply(f"{PLACE} {NEAR_LAT}".encode(), status=500),
        reply(f"{PLACE} {NEAR_LAT}".encode(), status=429),
        RuntimeError(f"{PLACE} {NEAR_LAT} {NEAR_LON}"),  # unexpected: becomes a 500
    ],
    ids=["ok", "connect_error", "timeout", "http_500", "http_429", "unexpected"],
)
def test_near_and_query_never_reach_logs_or_problems(
    answer: object, capsys: pytest.CaptureFixture[str]
) -> None:
    transport = FakeTransport(answer)
    with all_logs() as logs:
        response = post(make_client(transport), "/v1/places/search", {"query": PLACE, "near": NEAR})
    # The bias really was sent to the provider (so the check below is not vacuous).
    sent = transport.requests[0].url.params
    assert (sent["q"], sent["lat"], sent["lon"]) == (PLACE, NEAR_LAT, NEAR_LON)
    captured = capsys.readouterr()
    logged = "\n".join(logs.lines) + captured.out + captured.err
    assert logs.lines
    for value in (PLACE, NEAR_LAT, NEAR_LON, "photon.example", "komoot"):
        assert value not in logged
    if response.status_code != 200:
        for value in (PLACE, NEAR_LAT, NEAR_LON):
            assert value not in response.text
    else:
        assert NEAR_LAT not in response.text  # the bias is not echoed


def test_invalid_near_logs_pointers_and_codes_only() -> None:
    body = {
        "query": PLACE,
        "near": {"lat": "47.12345678", "lon": NEAR_LON, NEAR_LAT: NEAR_LON},
    }
    transport = FakeTransport()
    with all_logs() as logs:
        response = post(make_client(transport), "/v1/places/search", body)
    assert_problem(response, 422, "validation_failed")
    assert transport.requests == []
    logged = "\n".join(logs.lines)
    assert '"/near/?:unknown_field"' in logged
    assert '"/near/lat:invalid_decimal"' in logged
    for value in (PLACE, NEAR_LAT, NEAR_LON, "47.12345678"):
        assert value not in logged


@pytest.mark.parametrize(
    ("path", "query"),
    [
        ("/v1/vehicles/search", f"market=fr&q={PLACE}&{PLACE}=1"),
        ("/v1/vehicles", f"market={PLACE}"),
        ("/v1/energy-prices", f"country={PLACE}&energy_type=gasoline"),
    ],
)
def test_query_strings_are_never_logged(path: str, query: str) -> None:
    with all_logs() as logs:
        response = make_client().get(f"{path}?{query}")
    assert_problem(response, 422, "validation_failed")
    logged = "\n".join(logs.lines)
    assert path in logged
    assert PLACE not in logged


@pytest.mark.xfail(
    strict=True,
    reason="SEC-02: /v1/evaluations logs unknown field names verbatim (api/routes.py:_record_errors)",
)
def test_evaluation_unknown_field_names_are_not_logged_verbatim() -> None:
    body = base_request()
    body[PLACE] = "x"
    body["trip"][NEAR_LAT] = NEAR_LON
    with all_logs() as logs:
        response = post(make_client(), "/v1/evaluations", body)
    assert_problem(response, 422, "validation_failed")
    logged = "\n".join(logs.lines)
    assert PLACE not in logged
    assert NEAR_LAT not in logged


# ---------------------------------------------------------------- error format, limits, methods


@pytest.mark.parametrize("path", POST_ENDPOINTS)
def test_post_endpoints_reject_bad_transport_level_input_with_problems(path: str) -> None:
    client = make_client()
    assert_problem(client.post(path, content="{}"), 415, "unsupported_media_type")
    assert_problem(
        client.post(path, content="{}", headers={"content-type": "text/json"}),
        415,
        "unsupported_media_type",
    )
    assert_problem(client.post(path, content="[]", headers=JSON_HEADERS), 400, "malformed_request")
    assert_problem(
        client.post(path, content=b"\xff\xfe{}", headers=JSON_HEADERS), 400, "malformed_request"
    )
    assert_problem(
        client.post(path, content=" " * (16 * 1024 + 1), headers=JSON_HEADERS),
        413,
        "payload_too_large",
    )

    def chunks() -> Iterator[bytes]:
        for _ in range(20):
            yield b" " * 1024

    assert_problem(
        client.post(path, content=chunks(), headers=JSON_HEADERS), 413, "payload_too_large"
    )
    assert_problem(client.get(path), 405, "method_not_allowed")
    assert client.put(path).headers["allow"] == "POST"


@pytest.mark.parametrize("path", GET_ENDPOINTS)
def test_get_endpoints_reject_other_methods_with_problems(path: str) -> None:
    client = make_client()
    for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
        response = client.request(method, path)
        assert_problem(response, 405, "method_not_allowed")
        assert response.headers["allow"] == "GET"


def test_unknown_paths_are_404_problems() -> None:
    client = make_client()
    for path in ("/v1/places", "/v1/vehicles/search/x", "/api/v1/evaluations", "/openapi.json"):
        assert_problem(client.get(path), 404, "not_found")


HOSTILE_BODIES = [
    b'{"a":' + b"[" * 900 + b"]" * 900 + b"}",  # deep, below the recursion limit
    b"[" * 5000 + b"]" * 5000,  # past the recursion limit
    b'{"a":1e400}',  # float overflow to infinity
    b'{"a":NaN}',
    b'{"a":1,"a":2}',
    b'{"a":' + b"9" * 5000 + b"}",
    b'{"\\ud800":1}',
    b'"just a string"',
    b"",
]


@pytest.mark.parametrize("path", POST_ENDPOINTS)
@pytest.mark.parametrize("body", HOSTILE_BODIES, ids=lambda b: f"{len(b)}b")
def test_hostile_json_is_400_or_422_never_500(path: str, body: bytes) -> None:
    transport = FakeTransport()
    response = make_client(transport).post(path, content=body, headers=JSON_HEADERS)
    assert response.status_code in (400, 422), response.text
    assert_problem(response, response.status_code, response.json()["code"])
    assert transport.requests == []


@pytest.mark.parametrize(
    ("path", "body", "pointer"),
    [
        ("/v1/places/search", {"query": "a" * 121}, "/query"),
        (
            "/v1/places/search",
            {"query": "abc", "near": {"lat": "90.0000001", "lon": "0"}},
            "/near/lat",
        ),
        ("/v1/places/search", {"query": "abc", "near": {"lat": 47.1, "lon": "0"}}, "/near/lat"),
        ("/v1/places/search", {"query": "abc", "near": None}, "/near"),
        ("/v1/routes", {**ROUTE_BODY, "origin": {"lat": "1e2", "lon": "0"}}, "/origin/lat"),
        ("/v1/routes", {**ROUTE_BODY, "via": []}, "/via"),
        ("/v1/predictions", {**PREDICTION_BODY, "occupant_count": 10**30}, "/occupant_count"),
        ("/v1/predictions", {**PREDICTION_BODY, "origin": "x"}, "/origin"),
    ],
)
def test_lookup_and_prediction_field_limits(path: str, body: object, pointer: str) -> None:
    transport = FakeTransport()
    response = post(make_client(transport), path, body)
    assert_problem(response, 422, "validation_failed")
    assert pointer in {error["pointer"] for error in response.json()["errors"]}
    assert transport.requests == []


@pytest.mark.parametrize(
    ("query", "pointer"),
    [
        ("market=fr&q=" + "a" * 61, "/q"),
        ("market=fr&q=a", "/q"),
        ("market=" + "a" * 9 + "&q=golf", "/market"),
        ("market=fr&q=golf&q=polo", "/q"),
        ("market=fr&q=golf&extra=1", "/extra"),
    ],
)
def test_vehicle_search_query_limits(query: str, pointer: str) -> None:
    response = make_client().get(f"/v1/vehicles/search?{query}")
    assert_problem(response, 422, "validation_failed")
    assert pointer in {error["pointer"] for error in response.json()["errors"]}


# ---------------------------------------------------------------- reliability and fallbacks


def test_with_both_providers_disabled_everything_but_lookups_works() -> None:
    settings_env = {"CARPOOL_PHOTON_ENABLED": "false", "CARPOOL_VALHALLA_ENABLED": "false"}
    transport = FakeTransport()  # empty: any provider call would fail the request
    client = make_client(transport, env=settings_env)
    assert post(client, "/v1/evaluations", base_request()).status_code == 200
    assert post(client, "/v1/predictions", PREDICTION_BODY).status_code == 200
    for path in ("/health", "/v1/reference", "/v1/vehicles"):
        assert client.get(path).status_code == 200
    assert client.get("/v1/vehicles/search?market=fr&q=clio").status_code == 200
    assert client.get("/v1/energy-prices?country=FR&energy_type=gasoline").status_code == 200
    assert_problem(post(client, "/v1/places/search", {"query": PLACE}), 502, "provider_unavailable")
    assert_problem(post(client, "/v1/routes", ROUTE_BODY), 502, "provider_unavailable")
    assert transport.requests == []


@pytest.mark.parametrize(
    "failure",
    [httpx2.ConnectError("down"), httpx2.ReadTimeout("slow"), reply({}, 503), reply({}, 429)],
    ids=["connect", "timeout", "503", "429"],
)
def test_manual_distance_path_survives_provider_outage(failure: object) -> None:
    """Photon then Valhalla fail; the manual-distance evaluation still answers on the same app."""
    transport = FakeTransport(failure, failure)
    client = make_client(transport)
    assert post(client, "/v1/places/search", {"query": PLACE}).status_code in (429, 502, 504)
    assert post(client, "/v1/routes", ROUTE_BODY).status_code in (429, 502, 504)
    assert len(transport.requests) == 2  # one attempt each: no retry, also not on 429
    evaluation = post(client, "/v1/evaluations", base_request())
    assert evaluation.status_code == 200
    assert evaluation.json()["inputs_used"]["distance"]["source"]["kind"] == "user_entered"


def test_invalid_route_model_disables_predictions_only(tmp_path: Path) -> None:
    model = tmp_path / "model.json"
    model.write_text("{}", encoding="utf-8")
    client = make_client(env={"CARPOOL_ROUTE_MODEL_PATH": str(model)})
    response = post(client, "/v1/predictions", PREDICTION_BODY)
    assert response.status_code == 200
    assert response.json() == {
        "status": "unavailable",
        "generated_at": "2026-12-04T10:30:15Z",
        "reason": "model_not_available",
    }
    assert post(client, "/v1/evaluations", base_request()).status_code == 200


def test_explicit_missing_route_model_is_an_actionable_startup_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="CARPOOL_ROUTE_MODEL_PATH"):
        make_client(env={"CARPOOL_ROUTE_MODEL_PATH": str(tmp_path / "absent.json")})


def test_invalid_snapshot_is_an_actionable_startup_error(tmp_path: Path) -> None:
    (tmp_path / "energy-prices.json").write_text('[{"country": "FR"}]', encoding="utf-8")
    with pytest.raises(ConfigurationError, match=r"energy-prices\.json entry 0"):
        make_client(env={"CARPOOL_LOOKUP_DATA_DIR": str(tmp_path)})


def test_missing_snapshots_start_silently_with_empty_lookups(tmp_path: Path) -> None:
    """Records current behaviour (SEC-06): no error and no log line; data looks 'not covered'."""
    with all_logs() as logs:
        client = make_client(env={"CARPOOL_LOOKUP_DATA_DIR": str(tmp_path)})
    assert not [line for line in logs.lines if "snapshot" in line.lower()]
    assert client.get("/v1/vehicles").json() == {"markets": []}
    prices = client.get("/v1/energy-prices?country=FR&energy_type=gasoline")
    assert prices.json() == {"prices": []}


def test_no_local_rate_limit_on_non_provider_endpoints() -> None:
    """Records current behaviour (SEC-03): openapi.yaml declares 429 but nothing produces it."""
    client = make_client()
    statuses = {post(client, "/v1/evaluations", base_request()).status_code for _ in range(60)}
    assert statuses == {200}


def _zigzag_shape(points: int) -> str:
    """A legal polyline whose Douglas-Peucker splits peel one point at a time (worst case)."""
    path = []
    for index in range(points):
        amplitude = 1.0 - 0.9 * index / points
        path.append((10.0 + (amplitude if index % 2 else -amplitude), 10.0 + index * 1e-4))
    return encode_polyline(path)


# SEC-01, fixed by the technical lead on 2026-12-09 (Visvalingam-Whyatt with a heap).
def test_hostile_route_geometry_is_simplified_quickly() -> None:
    # 2001 points (just over MAX_GEOMETRY_POINTS) took about 4 s; 4000 took 62 s and 8000 took
    # 232 s in the review probe. The provider may send up to 50 000 points before pre-decimation.
    route = reply({"trip": trip(legs=[{"shape": _zigzag_shape(2001)}])})
    client = make_client(FakeTransport(route, reply({}, 503), reply({}, 503)))
    started = time.perf_counter()
    response = post(client, "/v1/routes", ROUTE_BODY)
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert elapsed < 2.0, f"{elapsed:.1f} s"


# ---------------------------------------------------------------- frontend: no secret, no provider

FRONTEND = REPO_ROOT / "frontend"
_SECRET_PATTERN = re.compile(
    r"(api[_-]?key|secret|password|bearer\s|authorization|photon\.komoot|valhalla1?\.|"
    r"openstreetmap\.de|CARPOOL_)",
    re.IGNORECASE,
)


def _frontend_sources() -> list[Path]:
    files = [FRONTEND / "index.html", FRONTEND / "vite.config.ts", FRONTEND / ".env.example"]
    for pattern in ("*.ts", "*.tsx"):
        files += [
            path
            for path in (FRONTEND / "src").rglob(pattern)
            if ".test." not in path.name and "generated" not in path.parts
        ]
    return [path for path in files if path.is_file()]


def test_frontend_holds_no_secret_and_never_names_a_provider_backend() -> None:
    hits = [
        f"{path.relative_to(REPO_ROOT)}:{number}"
        for path in _frontend_sources()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if _SECRET_PATTERN.search(line) and not line.startswith("#")
    ]
    assert hits == []


def test_frontend_reads_only_the_api_mode_from_the_build_environment() -> None:
    names = {
        name
        for path in _frontend_sources()
        for name in re.findall(r"VITE_[A-Z0-9_]+", path.read_text(encoding="utf-8"))
    }
    assert names == {"VITE_API_MODE"}
