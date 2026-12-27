"""Offline electricity price build, on a small MOCK Eurostat reply. No network."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.scripts.test_refresh_energy_prices import RETRIEVED_AT, _load

script = _load("refresh_electricity_prices")
# 30 invented euro countries are needed to pass the coverage check.
EURO = [f"{a}{b}" for a in "XQ" for b in "ABCDEFGHIJKLMNO"]


def reply(
    geos: list[str] | None = None, *, band: str = "KWH2500-4999", **changed: str
) -> dict[str, Any]:
    """A two-currency, two-period file; ``changed`` overrides NAC amounts per country."""
    geos = ["EA", "EU27_2020", "EL", "SE", *EURO] if geos is None else geos
    order = {
        "nrg_cons": [band],
        "tax": ["I_TAX"],
        "unit": ["KWH"],
        "currency": ["EUR", "NAC"],
        "geo": geos,
        "time": ["2025-S2", "2026-S1"],
    }
    values: dict[str, float] = {}
    position = 0
    for currency in order["currency"]:
        for geo in geos:
            for period in order["time"]:
                amount = 0.25 if period == "2026-S1" else 0.99
                if currency == "NAC":
                    amount = float(changed.get(geo, 2.75 if geo == "SE" else amount))
                values[str(position)] = amount
                position += 1
    return {
        "id": list(order),
        "size": [len(codes) for codes in order.values()],
        "dimension": {
            name: {"category": {"index": {code: i for i, code in enumerate(codes)}}}
            for name, codes in order.items()
        },
        "value": values,
    }


def test_newest_half_year_in_national_currency() -> None:
    records = script.build(json.dumps(reply()), RETRIEVED_AT)
    by_country = {record["country"]: record for record in records}
    assert set(by_country) == {"GR", "SE", *EURO}  # aggregates skipped, EL is GR
    assert (by_country["SE"]["amount"], by_country["SE"]["currency"]) == ("2.75", "SEK")
    greece = by_country["GR"]
    assert (greece["amount"], greece["currency"]) == ("0.25", "EUR")
    assert (greece["observed_on"], greece["per_unit"]) == ("2026-06-30", "kwh")
    assert [r["country"] for r in records] == sorted(by_country)


def test_country_without_a_figure_is_left_out() -> None:
    document = reply()
    # Position of the first country's (EL) 2026-S1 national-currency figure.
    geos = 4 + len(EURO)
    del document["value"][str(geos * 2 + 2 * 2 + 1)]
    records = script.build(json.dumps(document), RETRIEVED_AT)
    assert "GR" not in {record["country"] for record in records}


@pytest.mark.parametrize(
    ("document", "message"),
    [
        (reply(["SE", "EL"]), "only 2 countries"),
        (reply(band="KWH_GE15000"), "unexpected consumption band"),
        (reply(XA="3.0"), "unexpected national currency for XA"),
        (reply(SE="0.25"), "unexpected national currency for SE"),
        (reply(SE="-1"), "unexpected amount for SE"),
    ],
)
def test_unexpected_source_stops_the_build(document: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        script.build(json.dumps(document), RETRIEVED_AT)


def test_half_year_end() -> None:
    assert script.half_year_end("2025-S2") == "2025-12-31"
    with pytest.raises(ValueError, match="unexpected period"):
        script.half_year_end("2025")


def test_command_writes_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source, out = tmp_path / "elec.json", tmp_path / "out.json"
    source.write_text(json.dumps(reply()), encoding="utf-8")
    arguments = ["x", "--json", str(source), "--retrieved-at", RETRIEVED_AT, "--out", str(out)]
    monkeypatch.setattr(sys, "argv", arguments)
    script.main()
    assert len(json.loads(out.read_text(encoding="utf-8"))) == 2 + len(EURO)
