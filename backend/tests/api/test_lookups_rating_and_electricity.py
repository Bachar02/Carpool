"""Test cycle and speed phases on vehicle lookups; electricity prices (docs/data)."""

from __future__ import annotations

import gzip
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from carpool_eval.config import DEFAULT_LOOKUP_DATA_DIR, ConfigurationError
from tests.api.lookup_support import make_client
from tests.api.test_lookups_snapshots import MARKET, PRICE, VEHICLE, get, write

PHASES = {"low": "7.1", "medium": "5.4", "high": "4.9", "extra_high": "6.3"}
RATING = {"value": "5.6", "unit": "l_per_100km", "basis": "official_rating"}


def french(directory: Path, consumption: dict[str, Any]) -> dict[str, str]:
    env = write(directory, [MARKET | {"id": "fr"}], [], [])
    vehicle = VEHICLE | {"id": "fr-1", "consumption": consumption}
    with gzip.open(directory / "vehicles-fr.json.gz", "wt", encoding="utf-8") as handle:
        json.dump([vehicle], handle)
    return env


def test_wltp_market_reports_its_cycle_and_phases(tmp_path: Path) -> None:
    env = french(tmp_path, RATING | {"phases": PHASES})
    body = get(env, "/v1/vehicles?market=fr&make=Mock&model=One").json()
    assert body["variants"][0]["consumption"] == RATING | {"cycle": "wltp", "phases": PHASES}


@pytest.mark.parametrize(
    "phases", [{"low": "7"}, PHASES | {"high": 4.9}, PHASES | {"high": "-1"}, "x"]
)
def test_malformed_phases_stop_startup(tmp_path: Path, phases: Any) -> None:
    with pytest.raises(ConfigurationError, match="Invalid lookup snapshot"):
        make_client(env=french(tmp_path, RATING | {"phases": phases}))


def test_electricity_prices_come_from_their_own_file(tmp_path: Path) -> None:
    env = write(tmp_path, [], [], [PRICE])
    electricity = PRICE | {"energy_type": "electricity", "per_unit": "kwh", "amount": "0.25"}
    (tmp_path / "electricity-prices.json").write_text(json.dumps([electricity]), encoding="utf-8")
    prices = get(env, "/v1/energy-prices?country=TN&energy_type=electricity").json()["prices"]
    assert [(p["amount"], p["per_unit"]) for p in prices] == [("0.25", "kwh")]
    assert get(env, "/v1/energy-prices?country=TN&energy_type=diesel").json()["prices"]


def test_committed_electricity_prices_are_served() -> None:
    client = make_client()
    path = DEFAULT_LOOKUP_DATA_DIR / "electricity-prices.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    assert len(records) == len({r["country"] for r in records}) >= 30
    for record in records:
        response = client.get(
            "/v1/energy-prices",
            params={"country": record["country"], "energy_type": "electricity"},
        )
        assert [p["amount"] for p in response.json()["prices"]] == [record["amount"]]


def test_committed_french_ratings_lie_within_their_phases() -> None:
    """A WLTP combined value is a distance-weighted mean of its phases, so it is between them."""
    with gzip.open(DEFAULT_LOOKUP_DATA_DIR / "vehicles-fr.json.gz", "rt", encoding="utf-8") as handle:  # fmt: skip
        records = json.load(handle)
    with_phases = [r["consumption"] for r in records if "phases" in r.get("consumption", {})]
    assert len(with_phases) > 400
    for consumption in with_phases:
        figures = [Decimal(value) for value in consumption["phases"].values()]
        # Both sides are midpoints of published ranges, so allow the source's own rounding.
        assert min(figures) - Decimal("0.1") <= Decimal(consumption["value"])
        assert Decimal(consumption["value"]) <= max(figures) + Decimal("0.1")
