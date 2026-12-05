"""``POST /v1/predictions`` against the MOCK artifact: contract, validation, availability."""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from carpool_eval.api.middleware import REQUEST_LOGGER_NAME
from carpool_eval.config import (
    DEFAULT_ROUTE_MODEL_PATH,
    ConfigurationError,
    load_settings,
)
from carpool_eval.main import create_app, fixed_clock
from tests.api.lookup_support import JSON_HEADERS, NOW, REPO_ROOT
from tests.contract.conformance import FORMAT_CHECKER, ContractValidator
from tests.prediction_support import artifact, write_artifact

URL = "/v1/predictions"


def body(**vehicle: Any) -> dict[str, Any]:
    return {
        "vehicle": {
            "powertrain": "petrol",
            "consumption": {"value": "8", "unit": "l_per_100km"},
            "rating_cycle": "wltp",
        }
        | vehicle,
        "route": {"distance_km": "93", "duration_seconds": 3600},
    }


def client_for(path: Path) -> TestClient:
    settings = replace(load_settings({"CARPOOL_ENV": "test"}), route_model_path=path)
    return TestClient(create_app(settings=settings, clock=fixed_clock(NOW)))


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    path = write_artifact(tmp_path, artifact())
    env = {"CARPOOL_ENV": "test", "CARPOOL_ROUTE_MODEL_PATH": str(path)}
    return TestClient(create_app(settings=load_settings(env), clock=fixed_clock(NOW)))


def post(client: TestClient, payload: object) -> Any:
    response = client.post(URL, content=json.dumps(payload), headers=JSON_HEADERS)
    assert_conforms(response)
    return response


def assert_conforms(response: Any) -> None:
    text = (REPO_ROOT / "contracts" / "predictions.openapi.yaml").read_text(encoding="utf-8")
    document = yaml.safe_load(text)
    responses = document["paths"][URL]["post"]["responses"]
    key, media = "default", "application/problem+json"
    if response.status_code == 200:
        key, media = "200", "application/json"
    assert response.headers["content-type"].split(";")[0] == media
    schema = {**responses[key]["content"][media]["schema"], "components": document["components"]}
    validator = ContractValidator(schema, format_checker=FORMAT_CHECKER)
    assert not [error.message for error in validator.iter_errors(response.json())]


def test_full_prediction(client: TestClient) -> None:
    payload = body()
    payload["route"] |= {"ascent_m": "1000", "descent_m": "0"}
    payload["conditions"] = {"outside_temperature_c": "10"}
    payload["occupant_count"] = 1
    response = post(client, payload)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    # 8 × 0.75 × 1.05 = 6.3 L/100 km → 5.859 L. Elevation changes nothing.
    assert response.json() == {
        "status": "predicted",
        "generated_at": "2026-12-04T10:30:15Z",
        "model": {
            "id": "mock_speed_curve",
            "version": "0.0.1",
            "kind": "physics_informed_regression",
            "maturity": "experimental",
            "dataset_name": "MOCK",
            "dataset_url": "https://example.test/",
            "dataset_licence": "MOCK",
            "evaluation": {
                "route_blind_mape_percent": "20.5",
                "model_mape_percent": "15.0",
                "held_out_trips": 1000,
                "held_out_vehicles": 40,
            },
        },
        "consumption": {"value": "6.30", "unit": "l_per_100km"},
        "energy": {"value": "5.86", "unit": "l"},
        "rated_consumption": {"value": "8.00", "unit": "l_per_100km"},
        "average_speed_kmh": "93.0",
        "range": {
            "low": {"value": "5.67", "unit": "l_per_100km"},
            "high": {"value": "6.93", "unit": "l_per_100km"},
            "coverage_percent": 80,
            "kind": "trip_variation",
        },
        "factors": [
            {"code": "route_speed", "effect_percent": "-25.0"},
            {"code": "temperature", "effect_percent": "5.0"},
        ],
        "inputs": [
            {"name": "rated_consumption", "origin": "supplied"},
            {"name": "distance", "origin": "supplied"},
            {"name": "duration", "origin": "supplied"},
            {"name": "elevation", "origin": "not_used"},
            {"name": "temperature", "origin": "supplied"},
            {"name": "traffic", "origin": "unavailable"},
            {"name": "vehicle_mass", "origin": "not_used"},
            {"name": "occupants", "origin": "not_used"},
        ],
        "limitations": [
            "experimental_model",
            "single_region_training_data",
            "no_live_traffic",
            "vehicle_specific_bias_not_covered",
        ],
    }


def test_empty_conditions_and_no_intervals(tmp_path: Path) -> None:
    document = artifact()
    document["powertrains"]["petrol"]["intervals"] = []
    client = client_for(write_artifact(tmp_path, document))
    result = post(client, body() | {"conditions": {}}).json()
    assert result["status"] == "predicted"
    assert "range" not in result


@pytest.mark.parametrize(
    ("vehicle", "reason"),
    [
        (
            {"powertrain": "electric", "consumption": {"value": "18", "unit": "kwh_per_100km"}},
            "unsupported_powertrain",
        ),
        ({"powertrain": "diesel"}, "unsupported_powertrain"),
        ({"rating_cycle": "none"}, "needs_official_rating"),
    ],
)
def test_unavailable_reasons(client: TestClient, vehicle: dict[str, Any], reason: str) -> None:
    response = post(client, body(**vehicle))
    assert response.status_code == 200
    assert response.json() == {
        "status": "unavailable",
        "generated_at": "2026-12-04T10:30:15Z",
        "reason": reason,
    }


def test_trip_outside_the_model_range_states_the_tested_limits(client: TestClient) -> None:
    payload = body()
    payload["route"] = {"distance_km": "150", "duration_seconds": 5400}
    assert post(client, payload).json() == {
        "status": "unavailable",
        "generated_at": "2026-12-04T10:30:15Z",
        "reason": "outside_model_range",
        "supported_range": {
            "distance_max_km": "100.0",
            "speed_min_kmh": "20.0",
            "speed_max_kmh": "93.0",
        },
    }


@pytest.mark.parametrize("content", [None, "{}"])
def test_missing_or_invalid_model_only_disables_predictions(
    tmp_path: Path, content: str | None
) -> None:
    path = tmp_path / "route-model-v1.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append  # type: ignore[method-assign, assignment]
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    logger.addHandler(handler)
    try:
        client = client_for(path)
    finally:
        logger.removeHandler(handler)
    (record,) = records
    assert record.levelno == logging.WARNING
    assert json.loads(record.getMessage())["event"] == "route_model_unavailable"
    assert post(client, body()).json()["reason"] == "model_not_available"
    assert client.get("/health").status_code == 200


def test_model_path_setting(tmp_path: Path) -> None:
    assert load_settings({"CARPOOL_ENV": "test"}).route_model_path == DEFAULT_ROUTE_MODEL_PATH
    env = {"CARPOOL_ENV": "test", "CARPOOL_ROUTE_MODEL_PATH": str(tmp_path / "absent.json")}
    with pytest.raises(ConfigurationError, match="CARPOOL_ROUTE_MODEL_PATH"):
        load_settings(env)


def _with(path: str, value: object) -> dict[str, Any]:
    payload = body()
    *parents, name = path.split(".")
    target = payload
    for parent in parents:
        target = target.setdefault(parent, {})
    target[name] = value
    return payload


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({}, [("/route", "required"), ("/vehicle", "required")]),
        (_with("vehicle", None), [("/vehicle", "invalid_type")]),
        (_with("route", []), [("/route", "invalid_type")]),
        (_with("extra", 1), [("/extra", "unknown_field")]),
        (_with("vehicle.name", 1), [("/vehicle/name", "unknown_field")]),
        (_with("vehicle.powertrain", "steam"), [("/vehicle/powertrain", "unsupported_value")]),
        (_with("vehicle.rating_cycle", 1), [("/vehicle/rating_cycle", "invalid_type")]),
        (_with("vehicle.consumption", {}), [("/vehicle/consumption/unit", "required"), ("/vehicle/consumption/value", "required")]),
        (_with("vehicle.consumption", "8"), [("/vehicle/consumption", "invalid_type")]),
        (_with("vehicle.consumption.value", 8), [("/vehicle/consumption/value", "invalid_type")]),
        (_with("vehicle.consumption.value", "-1"), [("/vehicle/consumption/value", "invalid_decimal")]),
        (_with("vehicle.consumption.value", "0"), [("/vehicle/consumption/value", "value_out_of_range")]),
        (_with("vehicle.consumption.value", "100.1"), [("/vehicle/consumption/value", "value_out_of_range")]),
        (_with("vehicle.consumption.value", "0.4"), [("/vehicle/consumption/value", "value_out_of_range")]),
        (_with("vehicle.consumption.unit", "kwh_per_100km"), [("/vehicle/consumption/unit", "unit_incompatible_with_energy_type")]),
        (_with("vehicle.consumption.unit", "gal"), [("/vehicle/consumption/unit", "unsupported_value")]),
        (_with("route.distance_km", "0"), [("/route/distance_km", "value_out_of_range")]),
        (_with("route.distance_km", "20000.1"), [("/route/distance_km", "value_out_of_range")]),
        (_with("route.duration_seconds", 0), [("/route/duration_seconds", "value_out_of_range")]),
        (_with("route.duration_seconds", 10_000_001), [("/route/duration_seconds", "value_out_of_range")]),
        (_with("route.duration_seconds", 60.0), [("/route/duration_seconds", "invalid_type")]),
        (_with("route.duration_seconds", True), [("/route/duration_seconds", "invalid_type")]),
        (_with("route.ascent_m", "10"), [("/route/descent_m", "required")]),
        (_with("route.descent_m", "100001"), [("/route/ascent_m", "required"), ("/route/descent_m", "value_out_of_range")]),
        (_with("conditions", None), [("/conditions", "invalid_type")]),
        (_with("conditions.wind", "1"), [("/conditions/wind", "unknown_field")]),
        (_with("conditions.outside_temperature_c", 20), [("/conditions/outside_temperature_c", "invalid_type")]),
        (_with("conditions.outside_temperature_c", "20.55"), [("/conditions/outside_temperature_c", "invalid_decimal")]),
        (_with("conditions.outside_temperature_c", "-50.1"), [("/conditions/outside_temperature_c", "value_out_of_range")]),
        (_with("conditions.outside_temperature_c", "60.1"), [("/conditions/outside_temperature_c", "value_out_of_range")]),
        (_with("occupant_count", 0), [("/occupant_count", "value_out_of_range")]),
        (_with("occupant_count", 9), [("/occupant_count", "value_out_of_range")]),
        (_with("occupant_count", None), [("/occupant_count", "invalid_type")]),
    ],
)  # fmt: skip
def test_strict_validation(client: TestClient, payload: object, expected: list[Any]) -> None:
    response = post(client, payload)
    assert (response.status_code, response.json()["code"]) == (422, "validation_failed")
    assert [(e["pointer"], e["code"]) for e in response.json()["errors"]] == expected


@pytest.mark.parametrize(
    ("content", "content_type", "status"),
    [
        (b"{}", "text/plain", 415),
        (b"{", "application/json", 400),
        (b" " * 17_000, "application/json", 413),
    ],
)
def test_generic_problems(
    client: TestClient, content: bytes, content_type: str, status: int
) -> None:
    response = client.post(URL, content=content, headers={"content-type": content_type})
    assert response.status_code == status
    assert_conforms(response)
    assert client.get(URL).status_code == 405


def test_log_holds_no_client_text(client: TestClient) -> None:
    records: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: records.append(record.getMessage())  # type: ignore[method-assign]
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    logger.addHandler(handler)
    try:
        post(client, body() | {"SecretPlace": "SecretValue"})  # pragma: allowlist secret
    finally:
        logger.removeHandler(handler)
    (line,) = records
    assert "Secret" not in line
    assert json.loads(line)["errors"] == ["/?:unknown_field"]
