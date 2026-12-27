"""Rebuild backend/data/lookups/electricity-prices.json from Eurostat (table nrg_pc_204).

Offline maintenance only: the application never runs this. From the repository root:

    curl -o <dir>/elec.json "<URL below>"
    python -I backend/scripts/refresh_electricity_prices.py --json <dir>/elec.json \
        --retrieved-at <RFC 3339 time>

One price per country: household consumers using 2 500 to 4 999 kWh a year, all taxes and
levies included, in the national currency, for the newest half-year in the file. A country
without a figure for that half-year is left out. Nothing is converted or estimated.
The input is untrusted data: it is parsed, never executed. Run with ``python -I``.
"""

# Command-line tool: it prints its report.
# ruff: noqa: T201

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Final

URL: Final = (
    "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_pc_204"
    "?format=JSON&lang=EN&nrg_cons=KWH2500-4999&tax=I_TAX&unit=KWH&lastTimePeriod=1"
)
PAGE: Final = "https://ec.europa.eu/eurostat/databrowser/view/nrg_pc_204/default/table"
OUT: Final = Path(__file__).resolve().parent.parent / "data" / "lookups" / "electricity-prices.json"
GRADE: Final = "household tariff, 2500 to 4999 kWh a year"

# Eurostat code -> ISO 3166-1, where they differ. Aggregates (EA, EU27_2020) are skipped.
ISO_COUNTRY: Final = {"EL": "GR", "UK": "GB"}
# National currencies other than the euro. For every other country the file's national-currency
# and euro figures must be equal, so a change of currency stops the build.
CURRENCIES: Final = {
    "AL": "ALL", "BA": "BAM", "CZ": "CZK", "DK": "DKK", "GB": "GBP", "GE": "GEL", "HU": "HUF",
    "IS": "ISK", "LI": "CHF", "MD": "MDL", "MK": "MKD", "NO": "NOK", "PL": "PLN", "RO": "RON",
    "RS": "RSD", "SE": "SEK", "TR": "TRY", "UA": "UAH",
}  # fmt: skip

type Record = dict[str, Any]


def half_year_end(period: str) -> str:
    match = re.fullmatch(r"(\d{4})-S([12])", period)
    if match is None:
        raise ValueError(f"unexpected period {period!r}")
    return f"{match[1]}-{'06-30' if match[2] == '1' else '12-31'}"


def build(text: str, retrieved_at: str) -> list[Record]:
    # Decimals stay exactly as written in the file.
    document = json.loads(text, parse_float=str, parse_int=int)
    index = {name: document["dimension"][name]["category"]["index"] for name in document["id"]}
    if list(index["nrg_cons"]) != ["KWH2500-4999"] or list(index["tax"]) != ["I_TAX"]:
        raise ValueError("unexpected consumption band or tax level")
    if list(index["unit"]) != ["KWH"]:
        raise ValueError("unexpected unit")
    period = max(index["time"])
    observed_on = half_year_end(period)

    def value(currency: str, geo: str) -> str | None:
        chosen = {"currency": currency, "geo": geo, "time": period}
        position = 0
        for name, size in zip(document["id"], document["size"], strict=True):
            position = position * size + (index[name][chosen[name]] if name in chosen else 0)
        found = document["value"].get(str(position))
        return None if found is None else str(found)

    records = []
    for geo in index["geo"]:
        if re.fullmatch(r"[A-Z]{2}", geo) is None or geo == "EA":
            continue
        amount, euros = value("NAC", geo), value("EUR", geo)
        if amount is None:
            continue
        country = ISO_COUNTRY.get(geo, geo)
        currency = CURRENCIES.get(country, "EUR")
        if (currency == "EUR") != (amount == euros):
            raise ValueError(f"unexpected national currency for {country}")
        if re.fullmatch(r"(0|[1-9]\d{0,5})(\.\d{1,6})?", amount) is None:
            raise ValueError(f"unexpected amount for {country}: {amount!r}")
        records.append(
            {
                "country": country,
                "energy_type": "electricity",
                "amount": amount,
                "currency": currency,
                "per_unit": "kwh",
                "observed_on": observed_on,
                "kind": "national_average",
                "grade": GRADE,
                "source_name": "Eurostat, electricity prices for household consumers",
                "source_url": PAGE,
                "provider_id": "eurostat",
                "retrieved_at": retrieved_at,
            }
        )
    if len(records) < 30:
        raise ValueError(f"only {len(records)} countries have a figure for {period}")
    return sorted(records, key=lambda record: record["country"])


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--json", type=Path, required=True, help=f"the reply of {URL}")
    parser.add_argument("--retrieved-at", required=True, help="RFC 3339 download time, UTC")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if datetime.fromisoformat(args.retrieved_at).tzinfo is None:
        parser.error("--retrieved-at needs a time zone")
    raw = args.json.read_bytes()
    print(f"input  {hashlib.sha256(raw).hexdigest()}  {len(raw)} bytes")
    records = build(raw.decode("utf-8"), args.retrieved_at)
    lines = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records)
    data = f"[\n{lines}\n]\n".encode()
    args.out.write_bytes(data)
    print(f"output {hashlib.sha256(data).hexdigest()}  {args.out.name}  {len(data)} bytes")
    print(f"countries={len(records)} observed_on={records[0]['observed_on']}")


if __name__ == "__main__":
    main()
