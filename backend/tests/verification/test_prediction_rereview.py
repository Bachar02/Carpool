"""Agent 5 second review of the prediction fixes (docs/reviews/prediction-rereview.md). No network.

Black box over HTTP through the composition seam only (``carpool_eval.main``, ``carpool_eval.config``).
Limits are read from the committed artifact; the second evaluation is checked against the
independent oracle. Finding numbers refer to docs/reviews/prediction-review.md.
"""

from __future__ import annotations

import datetime as dt
import json
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock
from tests.verification import oracle as spec
from tests.verification.fixture_data import supported_minor_units

ARTIFACT = Path(__file__).resolve().parents[2] / "data" / "models" / "route-model-v1.json"
PETROL = json.loads(ARTIFACT.read_text(encoding="utf-8"))["powertrains"]["petrol"]
SUPPORTED_RANGE = {
    "distance_max_km": PETROL["distance_max_km"],
    "speed_min_kmh": PETROL["speed_min_kmh"],
    "speed_max_kmh": PETROL["speed_max_kmh"],
}
NOW = dt.datetime(2026, 12, 9, 12, 0, tzinfo=dt.UTC)
TABLE = supported_minor_units()
FIGURE_KEYS = {"consumption", "energy", "range", "rated_consumption", "factors"}


@pytest.fixture(scope="module")
def client() -> TestClient:
    settings = load_settings({"CARPOOL_ENV": "test"})
    return TestClient(create_app(settings=settings, clock=fixed_clock(NOW)))


def _predict(
    client: TestClient,
    value: str,
    distance: str,
    seconds: int,
    *,
    powertrain: str = "petrol",
    cycle: str = "wltp",
) -> dict[str, Any]:
    body = {
        "vehicle": {
            "powertrain": powertrain,
            "consumption": {"value": value, "unit": "l_per_100km"},
            "rating_cycle": cycle,
        },
        "route": {"distance_km": distance, "duration_seconds": seconds},
    }
    response = client.post("/v1/predictions", json=body)
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer


def _second_evaluation(prediction: dict[str, Any], distance: str) -> dict[str, Any]:
    """What frontend/src/features/prediction/useRouteAdjusted.ts sends (amendment 2)."""
    return {
        "trip": {"distance": {"value": distance, "unit": "km", "source": {"kind": "user_entered"}}},
        "vehicle": {
            "energy_type": "gasoline",
            "consumption": {
                "value": prediction["consumption"]["value"],
                "unit": prediction["consumption"]["unit"],
                "source": {
                    "kind": "provider",
                    "provider_id": prediction["model"]["id"],
                    "retrieved_at": prediction["generated_at"],
                },
            },
            "consumption_basis": "official_rating",
        },
        "energy_price": {
            "amount": "1.80",
            "currency": "EUR",
            "per_unit": "l",
            "source": {"kind": "user_entered"},
        },
        "occupancy": {"occupant_count": 3, "cost_sharing_method": "equal_including_driver"},
        "advertised_price": {"amount": "1.00", "currency": "EUR"},
    }


# ------------------------------------------------------------- range gate (PR-01, amendment 2)


@pytest.mark.parametrize(
    ("distance", "seconds", "inside"),
    [
        ("20.1", 1500, True),  # distance exactly at the limit
        ("20.100001", 1500, False),
        ("8.79", 360, True),  # 87.9 km/h exactly
        ("8.7901", 360, False),
        ("1.31", 360, True),  # 13.1 km/h exactly
        ("1.3099", 360, False),
        ("143.512", 5700, False),  # the frontend test route
    ],
)
def test_range_gate_is_inclusive_and_gives_no_figure_outside(
    client: TestClient, distance: str, seconds: int, inside: bool
) -> None:
    assert Fraction(PETROL["distance_max_km"]) == Fraction("20.1")  # limits the rows assume
    body = _predict(client, "6.5", distance, seconds)
    if inside:
        assert body["status"] == "predicted"
        return
    assert (body["status"], body["reason"]) == ("unavailable", "outside_model_range")
    assert body["supported_range"] == SUPPORTED_RANGE
    assert not FIGURE_KEYS & body.keys()


# ------------------------------------------------------------- unusable result (PR-11)


@pytest.mark.parametrize(
    ("value", "distance", "seconds"),
    [("90", "3", 600), ("60", "1.31", 360), ("0.5", "15", 700), ("0.55", "8.79", 360)],
)
def test_unusable_result_is_outside_model_range_with_the_tested_limits(
    client: TestClient, value: str, distance: str, seconds: int
) -> None:
    body = _predict(client, value, distance, seconds)
    assert (body["status"], body["reason"]) == ("unavailable", "outside_model_range")
    assert body["supported_range"] == SUPPORTED_RANGE  # spec, availability row 5
    assert not FIGURE_KEYS & body.keys()


RATINGS = ["0.5", "0.56", "2", "6.5", "12.345678", "52", "100"]
ROUTES = [("1.31", 360), ("5", 600), ("4.65", 360), ("20.1", 1500), ("8.79", 360)]


@pytest.mark.parametrize("cycle", ["wltp", "epa_label"])
def test_every_predicted_figure_is_accepted_as_an_official_rating(
    client: TestClient, cycle: str
) -> None:
    """PR-04/PR-11 end to end: band -10/+20, understatement note, and equal to the oracle."""
    predicted = 0
    for value in RATINGS:
        for distance, seconds in ROUTES:
            prediction = _predict(client, value, distance, seconds, cycle=cycle)
            if prediction["status"] != "predicted":
                assert prediction["reason"] == "outside_model_range"
                continue
            predicted += 1
            request = _second_evaluation(prediction, distance)
            response = client.post("/v1/evaluations", json=request)
            assert response.status_code == 200, (value, distance, response.text)
            body = response.json()
            assert body["estimate"]["range_basis"] == {
                "source": "consumption_basis",
                "basis": "official_rating",
                "lower_pct": "10",
                "upper_pct": "20",
            }
            codes = [note["code"] for note in body["assumptions"]]
            assert "official_rating_may_understate" in codes
            expected = spec.evaluate(request, evaluated_at=NOW, minor_units=TABLE).body
            assert body == expected, (value, distance)
    assert predicted >= 20  # the grid really exercised the evaluator


# ------------------------------------------------------------- availability precedence, PR-12


@pytest.mark.parametrize(
    ("powertrain", "cycle", "reason"),
    [
        ("hybrid", "none", "unsupported_powertrain"),
        ("hybrid", "wltp", "unsupported_powertrain"),  # withheld (amendment 2)
        ("hybrid", "epa_label", "unsupported_powertrain"),
        ("diesel", "none", "unsupported_powertrain"),
        ("plug_in_hybrid", "wltp", "unsupported_powertrain"),
        ("petrol", "none", "needs_official_rating"),
    ],
)
def test_availability_precedence_with_the_committed_model(
    client: TestClient, powertrain: str, cycle: str, reason: str
) -> None:
    body = _predict(client, "6", "10", 600, powertrain=powertrain, cycle=cycle)
    assert (body["status"], body["reason"]) == ("unavailable", reason)
    assert not FIGURE_KEYS & body.keys()


@pytest.mark.parametrize(
    ("powertrain", "cycle", "reason"),
    [
        ("petrol", "wltp", "model_not_available"),
        ("petrol", "none", "needs_official_rating"),
        ("hybrid", "none", "needs_official_rating"),
        ("hybrid", "wltp", "model_not_available"),
        ("diesel", "wltp", "unsupported_powertrain"),
    ],
)
def test_availability_precedence_without_a_valid_model(
    tmp_path: Path, powertrain: str, cycle: str, reason: str
) -> None:
    broken = tmp_path / "model.json"
    broken.write_text("{}", encoding="utf-8")
    settings = load_settings({"CARPOOL_ENV": "test", "CARPOOL_ROUTE_MODEL_PATH": str(broken)})
    client = TestClient(create_app(settings=settings, clock=fixed_clock(NOW)))
    body = _predict(client, "6", "10", 600, powertrain=powertrain, cycle=cycle)
    assert (body["status"], body["reason"]) == ("unavailable", reason)
    assert "supported_range" not in body


# ------------------------------------------------------------- PR-02, PR-10


def test_evaluation_figures_are_route_blind_not_rating_only(client: TestClient) -> None:
    body = _predict(client, "6", "10", 600)
    assert set(body["model"]["evaluation"]) == {
        "route_blind_mape_percent",
        "model_mape_percent",
        "held_out_trips",
        "held_out_vehicles",
    }
    assert "rating_only" not in json.dumps(body)


@pytest.mark.parametrize(("distance", "seconds"), [("0", 600), ("0.0", 600), ("10", 0)])
def test_zero_length_routes_are_rejected(client: TestClient, distance: str, seconds: int) -> None:
    body = {
        "vehicle": {
            "powertrain": "petrol",
            "consumption": {"value": "6", "unit": "l_per_100km"},
            "rating_cycle": "wltp",
        },
        "route": {"distance_km": distance, "duration_seconds": seconds},
    }
    assert client.post("/v1/predictions", json=body).status_code == 422
