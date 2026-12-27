"""Vehicle and energy-price lookups: synthetic snapshots (MOCK) and the committed files."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from carpool_eval.adapters import snapshots
from carpool_eval.config import DEFAULT_LOOKUP_DATA_DIR, ConfigurationError, load_settings
from tests.api.lookup_support import assert_conforms, make_client

MARKET = {"id": "us", "dataset_name": "MOCK", "dataset_url": "https://example.test/", "retrieved_on": "2026-12-04"}  # fmt: skip
VEHICLE: dict[str, Any] = {
    "id": "us-1",
    "make": "Mock",
    "model": "One",
    "model_year": 2020,
    "label": "A",
    "powertrain": "petrol",
    "energy_type": "gasoline",
    "consumption": {"value": "34", "unit": "mpg_us", "basis": "official_rating"},
}
PRICE = {
    "country": "TN",
    "energy_type": "diesel",
    "amount": "2.205",
    "currency": "TND",
    "per_unit": "l",
    "observed_on": "2022-11-24",
    "kind": "regulated",
    "grade": "first",
    "source_name": "MOCK",
    "source_url": "https://example.test/",
    "provider_id": "mock",
    "retrieved_at": "2026-12-04T15:32:09Z",
}


def write(directory: Path, markets: Any, vehicles: Any, prices: Any) -> dict[str, str]:
    (directory / "markets.json").write_text(json.dumps(markets), encoding="utf-8")
    with gzip.open(directory / "vehicles-us.json.gz", "wt", encoding="utf-8") as handle:
        json.dump(vehicles, handle)
    (directory / "energy-prices.json").write_text(json.dumps(prices), encoding="utf-8")
    return {"CARPOOL_LOOKUP_DATA_DIR": str(directory)}


def get(env: dict[str, str] | None, url: str) -> Any:
    response = make_client(env=env).get(url)
    path = url.split("?", maxsplit=1)[0]
    assert_conforms(path, "get", response)
    return response


def test_progressive_vehicle_selection(tmp_path: Path) -> None:
    older = {
        k: v for k, v in VEHICLE.items() if k not in ("model_year", "energy_type", "consumption")
    }
    older.update({"id": "us-2", "label": "B", "powertrain": "electric"})
    other = VEHICLE | {"id": "us-3", "make": "alpha"}
    env = write(tmp_path, [MARKET, MARKET | {"id": "zz"}], [older, VEHICLE, other], [])
    assert get(env, "/v1/vehicles").json() == {"markets": [MARKET]}  # zz has no vehicle file
    assert get(env, "/v1/vehicles?market=us").json() == {"makes": ["alpha", "Mock"]}
    assert get(env, "/v1/vehicles?market=us&make=Mock").json() == {"models": ["One"]}
    variants = get(env, "/v1/vehicles?market=us&make=Mock&model=One").json()["variants"]
    assert [v["id"] for v in variants] == ["us-1", "us-2"]
    assert variants[0]["provenance"] == {"provider_id": "us_epa", "retrieved_at": "2026-12-04T15:32:09Z"}  # fmt: skip
    assert variants[0]["consumption"] == {**VEHICLE["consumption"], "cycle": "epa_label"}
    assert set(variants[1]) == {"id", "label", "powertrain", "provenance"}
    assert get(env, "/v1/vehicles?market=de").json() == {"makes": []}
    assert get(env, "/v1/vehicles?market=us&make=x&model=y").json() == {"variants": []}


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({}, "2026-11-01T00:00:00Z"),
        ({"retrieved_at": "2026-11-01T09:00:00+01:00"}, "2026-11-01T08:00:00Z"),
    ],
)
def test_retrieval_time_follows_the_market(
    tmp_path: Path, extra: dict[str, str], expected: str
) -> None:
    env = write(tmp_path, [MARKET | {"retrieved_on": "2026-11-01"} | extra], [VEHICLE], [])
    body = get(env, "/v1/vehicles?market=us&make=Mock&model=One").json()
    assert body["variants"][0]["provenance"]["retrieved_at"] == expected


def test_prices_keep_file_order_and_drop_filter_fields(tmp_path: Path) -> None:
    env = write(tmp_path, [], [], [PRICE, PRICE | {"grade": "second", "amount": "1.985"}])
    prices = get(env, "/v1/energy-prices?country=TN&energy_type=diesel").json()["prices"]
    assert [p["grade"] for p in prices] == ["first", "second"]
    assert "country" not in prices[0]
    assert "energy_type" not in prices[0]
    assert get(env, "/v1/energy-prices?country=XX&energy_type=diesel").json() == {"prices": []}


def test_missing_files_mean_no_coverage(tmp_path: Path) -> None:
    env = {"CARPOOL_LOOKUP_DATA_DIR": str(tmp_path)}
    assert get(env, "/v1/vehicles").json() == {"markets": []}
    assert get(env, "/v1/energy-prices?country=TN&energy_type=diesel").json() == {"prices": []}


@pytest.mark.parametrize(
    ("markets", "vehicles", "prices"),
    [
        ({}, [], []),
        ([MARKET | {"id": "../x"}], [], []),
        ([MARKET | {"retrieved_at": "2026-12-04T00:00:00"}], [VEHICLE], []),
        ([MARKET], [VEHICLE | {"powertrain": "steam"}], []),
        ([MARKET], [VEHICLE | {"model_year": "2020"}], []),
        ([MARKET], [VEHICLE | {"energy_type": "electricity"}], []),
        ([MARKET], [VEHICLE | {"consumption": {"value": "1", "unit": "mpg_us"}}], []),
        ([MARKET], [VEHICLE | {"consumption": VEHICLE["consumption"] | {"value": 3}}], []),
        ([], [], [PRICE | {"amount": "1,5"}]),
        ([], [], [PRICE | {"amount": "-1"}]),
        ([], [], [PRICE | {"per_unit": "kwh"}]),
        ([], [], [PRICE | {"retrieved_at": "2026-12-04T00:00:00"}]),
    ],
)
def test_invalid_snapshot_stops_startup(
    tmp_path: Path, markets: Any, vehicles: Any, prices: Any
) -> None:
    env = write(tmp_path, markets, vehicles, prices)
    with pytest.raises(ConfigurationError, match="Invalid lookup snapshot"):
        make_client(env=env)


def test_corrupt_or_oversized_snapshot_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = write(tmp_path, [MARKET], [VEHICLE], [])
    (tmp_path / "vehicles-us.json.gz").write_bytes(b"not gzip")
    with pytest.raises(ConfigurationError):
        make_client(env=env)
    write(tmp_path, [MARKET], [VEHICLE] * 100, [])
    monkeypatch.setattr(snapshots, "MAX_SNAPSHOT_BYTES", 1000)
    with pytest.raises(ConfigurationError, match="larger than"):
        make_client(env=env)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("/v1/vehicles?make=a", [("/market", "required")]),
        ("/v1/vehicles?model=a", [("/make", "required"), ("/market", "required")]),
        ("/v1/vehicles?market=us&model=a", [("/make", "required")]),
        ("/v1/vehicles?market=123456789", [("/market", "value_out_of_range")]),
        ("/v1/vehicles?market=us&market=fr", [("/market", "invalid_type")]),
        ("/v1/vehicles?year=1", [("/year", "unknown_field")]),
        ("/v1/energy-prices", [("/country", "required"), ("/energy_type", "required")]),
        (
            "/v1/energy-prices?country=tn&energy_type=coal",
            [("/country", "unsupported_value"), ("/energy_type", "unsupported_value")],
        ),
    ],
)
def test_query_validation(url: str, expected: list[tuple[str, str]]) -> None:
    response = get(None, url)
    assert response.status_code == 422
    assert [(e["pointer"], e["code"]) for e in response.json()["errors"]] == expected


def test_every_committed_record_loads_and_conforms() -> None:
    """The real snapshot files (docs/data/lookup-snapshots.md)."""
    client = make_client()

    def read(url: str, params: dict[str, str]) -> Any:
        response = client.get(url, params=params)
        assert response.status_code == 200, url
        return response

    markets = read("/v1/vehicles", {})
    assert_conforms("/v1/vehicles", "get", markets)
    assert [m["id"] for m in markets.json()["markets"]] == ["us", "fr"]
    for market, provider in (("us", "us_epa"), ("fr", "fr_ademe")):
        with gzip.open(DEFAULT_LOOKUP_DATA_DIR / f"vehicles-{market}.json.gz", "rt", encoding="utf-8") as handle:  # fmt: skip
            records = json.load(handle)
        catalog = snapshots.SnapshotVehicleCatalog(DEFAULT_LOOKUP_DATA_DIR)
        loaded = [
            variant
            for make in catalog.makes(market)
            for model in catalog.models(market, make)
            for variant in catalog.variants(market, make, model)
        ]
        assert len(loaded) == len(records)
        assert {v.provenance.provider_id for v in loaded} == {provider}
        # Every make and model name is accepted by the query limits.
        assert max(len(make) for make in catalog.makes(market)) <= 60
        assert max(len(r["model"]) for r in records) <= 100
        first = records[0]
        response = read("/v1/vehicles", {"market": market, "make": first["make"], "model": first["model"]})  # fmt: skip
        assert_conforms("/v1/vehicles", "get", response)
    raw = json.loads((DEFAULT_LOOKUP_DATA_DIR / "energy-prices.json").read_text(encoding="utf-8"))
    served = 0
    for country, energy in dict.fromkeys((r["country"], r["energy_type"]) for r in raw):
        response = read("/v1/energy-prices", {"country": country, "energy_type": energy})
        assert_conforms("/v1/energy-prices", "get", response)
        served += len(response.json()["prices"])
    assert served == len(raw)


# ---------------------------------------------------------------- provider configuration


def test_provider_settings_defaults_and_overrides() -> None:
    settings = load_settings({})
    assert settings.photon.base_url == "https://photon.komoot.io"
    assert (settings.photon.timeout_seconds, settings.valhalla.timeout_seconds) == (3, 10)
    assert settings.photon.enabled
    for url in ("http://localhost:8002", "http://[::1]:1/x", "https://valhalla.internal/v"):
        assert load_settings({"CARPOOL_VALHALLA_URL": url}).valhalla.base_url == url


@pytest.mark.parametrize(
    "url",
    [
        "http://example.test",
        "ftp://example.test",
        "https://",
        "https://user:SECRET@example.test",  # pragma: allowlist secret
        "https://example.test/?key=SECRET",
        "https://example.test/#x",
        "https://example.test:SECRET",
        "https://exa mple.test",
        "http://127.0.0.1.example.test",
    ],
)
def test_provider_url_must_be_https_or_loopback(url: str) -> None:
    with pytest.raises(ConfigurationError) as excinfo:
        load_settings({"CARPOOL_PHOTON_URL": url})
    assert "CARPOOL_PHOTON_URL" in str(excinfo.value)
    assert "SECRET" not in str(excinfo.value)


def test_provider_settings_report_all_problems() -> None:
    with pytest.raises(ConfigurationError) as excinfo:
        load_settings(
            {
                "CARPOOL_PHOTON_ENABLED": "yes",
                "CARPOOL_VALHALLA_TIMEOUT_SECONDS": "0",
                "CARPOOL_LOOKUP_DATA_DIR": "does/not/exist",
            }
        )
    for name in ("PHOTON_ENABLED", "VALHALLA_TIMEOUT_SECONDS", "LOOKUP_DATA_DIR"):
        assert name in str(excinfo.value)
