"""Agent 5 independent review of consumption prediction (ADR-0011). No network.

Black box: only the composition seam is imported. Expected figures are recomputed here from the
committed artifact. Finding numbers refer to
docs/reviews/prediction-review.md.
"""

from __future__ import annotations

import io
import json
import logging
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from carpool_eval.config import load_settings
from carpool_eval.main import create_app

ARTIFACT = Path(__file__).resolve().parents[2] / "data" / "models" / "route-model-v1.json"
JSON_HEADERS = {"content-type": "application/json"}


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(settings=load_settings({"CARPOOL_ENV": "test"})))


def _fixed(value: Fraction, places: int) -> str:
    scaled = abs(value) * 10**places
    units = (2 * scaled.numerator + scaled.denominator) // (2 * scaled.denominator)
    digits = str(units).rjust(places + 1, "0")
    sign = "-" if value < 0 and units else ""
    return f"{sign}{digits[:-places]}.{digits[-places:]}"


def _expected(rated: Fraction, cycle: str, distance: Fraction, seconds: int) -> dict[str, Any]:
    model = json.loads(ARTIFACT.read_text(encoding="utf-8"))["powertrains"]["petrol"]
    a, b, c = (Fraction(model[name]) for name in "abc")

    def curve(speed: Fraction) -> Fraction:
        return a / speed + b + c * speed * speed

    speed = distance * 3600 / seconds
    inside = Fraction(model["speed_min_kmh"]) <= speed <= Fraction(model["speed_max_kmh"])
    if not inside or distance > Fraction(model["distance_max_km"]):
        return {"reason": "outside_model_range"}
    if cycle == "epa_label":
        city, highway = curve(Fraction("34.1")), curve(Fraction("77.7"))
        reference = Fraction("0.55") * city + Fraction("0.45") * highway
    else:
        reference = curve(Fraction("46.5"))
    consumption = rated * curve(speed) / reference
    row = [r for r in model["intervals"] if Fraction(r["min_distance_km"]) <= distance][-1]
    return {
        "consumption": _fixed(consumption, 2),
        "energy": _fixed(consumption * distance / 100, 2),
        "range": (
            _fixed(consumption * Fraction(row["low_ratio"]), 2),
            _fixed(consumption * Fraction(row["high_ratio"]), 2),
        ),
    }


def _request(
    value: str, distance: str, seconds: int, *, powertrain: str = "petrol", cycle: str = "wltp"
) -> dict[str, Any]:
    return {
        "vehicle": {
            "powertrain": powertrain,
            "consumption": {"value": value, "unit": "l_per_100km"},
            "rating_cycle": cycle,
        },
        "route": {"distance_km": distance, "duration_seconds": seconds},
    }


@pytest.mark.parametrize("cycle", ["wltp", "epa_label"])
@pytest.mark.parametrize(
    ("value", "distance", "seconds"),
    [
        ("6.5", "150", 5400),  # beyond both training limits
        ("7", "2.5", 600),
        ("5.4", "20.1", 1500),  # exactly the training distance: a range is given
        ("5.4", "20.100001", 1500),  # just beyond: no range
        ("8.123456", "15", 900),
    ],
)
def test_prediction_matches_an_independent_recomputation(
    client: TestClient, cycle: str, value: str, distance: str, seconds: int
) -> None:
    response = client.post("/v1/predictions", json=_request(value, distance, seconds, cycle=cycle))
    assert response.status_code == 200
    body = response.json()
    expected = _expected(Fraction(value), cycle, Fraction(distance), seconds)
    if body["status"] == "unavailable":
        assert {"reason": body["reason"]} == expected
        return
    spread = body["range"]
    assert {
        "consumption": body["consumption"]["value"],
        "energy": body["energy"]["value"],
        "range": (spread["low"]["value"], spread["high"]["value"]),
    } == expected


@pytest.mark.parametrize("seconds", [5200, 4680, 3600])  # 90, 100 and 130 km/h
def test_motorway_trips_get_no_figure(client: TestClient, seconds: int) -> None:
    """PR-01: no extrapolated figure, and no consumption anywhere in the answer."""
    body = client.post("/v1/predictions", json=_request("6.5", "130", seconds)).json()
    assert (body["status"], body["reason"]) == ("unavailable", "outside_model_range")
    assert "consumption" not in body


@pytest.mark.parametrize(
    "payload",
    [
        {**_request("6", "10", 600), "ZZSECRET": "ZZSECRET"},  # pragma: allowlist secret
        _request("ZZSECRET", "10", 600),
        _request("6", "10", 600, powertrain="ZZSECRET"),
    ],
)
def test_no_client_text_in_prediction_logs(payload: dict[str, Any]) -> None:
    assert "ZZSECRET" not in _logged(lambda c: c.post("/v1/predictions", json=payload))


@pytest.mark.parametrize(
    "query",
    ["market=us&q=ZZSECRET", "market=us&q=ZZSECRET&ZZSECRET=1", "market=ZZSECRETZZ&q=ab"],
)
def test_no_client_text_in_search_logs(query: str) -> None:
    assert "ZZSECRET" not in _logged(lambda c: c.get(f"/v1/vehicles/search?{query}"))


def _logged(send: Any) -> str:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    logger = logging.getLogger("carpool_eval.request")
    client = TestClient(create_app(settings=load_settings({"CARPOOL_ENV": "test"})))
    logger.addHandler(handler)
    try:
        send(client)
    finally:
        logger.removeHandler(handler)
    assert stream.getvalue(), "the request line was not captured"
    return stream.getvalue()


@pytest.mark.parametrize(
    "raw",
    [b"[" * 8000, b'{"route":1,"route":2}', b'{"occupant_count":NaN}', b"\xff\xfe"],
    ids=["deep", "duplicate-key", "nan", "bad-utf8"],
)
def test_malformed_bodies_are_400(client: TestClient, raw: bytes) -> None:
    response = client.post("/v1/predictions", content=raw, headers=JSON_HEADERS)
    assert response.status_code == 400


def test_omitted_powertrain_wins_over_missing_rating(client: TestClient) -> None:
    body = _request("6", "10", 600, powertrain="hybrid", cycle="none")
    assert client.post("/v1/predictions", json=body).json()["reason"] == "unsupported_powertrain"


@pytest.mark.parametrize(
    ("value", "distance", "seconds"), [("90", "3", 600), ("0.5", "15", 700), ("0.5", "150", 5400)]
)
def test_predicted_figure_is_usable_by_the_evaluator(
    client: TestClient, value: str, distance: str, seconds: int
) -> None:
    body = client.post("/v1/predictions", json=_request(value, distance, seconds)).json()
    if body["status"] == "predicted":
        assert Fraction("0.5") <= Fraction(body["consumption"]["value"]) <= 100
