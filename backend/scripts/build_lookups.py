"""Build the committed lookup snapshots from already-downloaded source files.

Standard library only; no network access. Sources, checksums, licences and the
mapping rules are documented in docs/data/lookup-snapshots.md.

The inputs are untrusted data: archives are read in memory, never extracted, and
nothing from them is executed. Run with ``python -I``.
"""

# Command-line tool: it prints its report. The two XML parts come from the
# checksummed Commission workbook; expat limits entity expansion itself.
# ruff: noqa: T201, S314, PLR0911, PLR0917

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import html
import io
import json
import re
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

Record = dict[str, Any]

FIRST_MODEL_YEAR = 2012
DECIMAL_STRING = re.compile(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,6})?")

EPA_URL = "https://www.fueleconomy.gov/feg/download.shtml"
ADEME_URL = "https://data.ademe.fr/datasets/ademe-car-labelling"
WOB_URL = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"
EIA_URL = "https://www.eia.gov/petroleum/gasdiesel/"
TN_URL = (
    "https://www.energiemines.gov.tn/fr/themes/energie/hydrocarbures/"
    "prix-et-marges-des-produits-petroliers/"
)
# Effective date of the newest group in the ministry's table at the last review. A table with
# another newest date stops the build until a person has read it and passes the new date.
TN_EFFECTIVE = date(2022, 11, 24)

EU_COUNTRIES = {
    "Austria": "AT", "Belgium": "BE", "Bulgaria": "BG", "Croatia": "HR", "Cyprus": "CY",
    "Czechia": "CZ", "Denmark": "DK", "Estonia": "EE", "Finland": "FI", "France": "FR",
    "Germany": "DE", "Greece": "GR", "Hungary": "HU", "Ireland": "IE", "Italy": "IT",
    "Latvia": "LV", "Lithuania": "LT", "Luxembourg": "LU", "Malta": "MT",
    "Netherlands": "NL", "Poland": "PL", "Portugal": "PT", "Romania": "RO",
    "Slovakia": "SK", "Slovenia": "SI", "Spain": "ES", "Sweden": "SE",
}  # fmt: skip


def check_decimal(value: str) -> str:
    if not DECIMAL_STRING.fullmatch(value):
        raise ValueError(f"not an openapi DecimalString: {value!r}")
    return value


def rating(value: str, unit: str) -> Record:
    return {"value": check_decimal(value), "unit": unit, "basis": "official_rating"}


def clean(text: str) -> str:
    return " ".join(text.split())


def vehicle(
    ident: str,
    make: str,
    model: str,
    year: int | None,
    label: str,
    powertrain: str,
    energy_type: str | None,
    consumption: Record | None,
) -> Record:
    if not 0 < len(make) <= 60 or not 0 < len(model) <= 100:
        raise ValueError(f"make/model outside the contract limits: {make!r} {model!r}")
    record: Record = {"id": ident, "make": make, "model": model}
    if year is not None:
        record["model_year"] = year
    record["label"] = label
    record["powertrain"] = powertrain
    if energy_type is not None:
        record["energy_type"] = energy_type
    if consumption is not None:
        record["consumption"] = consumption
    return record


# --------------------------------------------------------------------------- EPA


def epa_classify(row: dict[str, str]) -> tuple[str, str | None, bool] | None:
    """Return (powertrain, energy_type, use_comb08), or None to leave the row out."""
    kind, primary = row["atvType"], row["fuelType1"]
    if kind in ("FCV", "eFCV"):  # hydrogen: electric drive, energy not representable
        return "electric", None, False
    if primary == "Natural Gas":  # no contract powertrain describes a CNG-only car
        return None
    if kind == "EV":  # EPA gives MPGe and kWh/100 mi only: neither fits ConsumptionUnit
        return "electric", "electricity", False
    if primary == "Diesel":
        energy = "diesel"
    elif primary.endswith("Gasoline"):
        energy = "gasoline"
    else:
        raise ValueError(f"unmapped EPA fuelType1 {primary!r} (id {row['id']})")
    if kind == "Bifuel (CNG)":
        return "petrol", None, False
    if kind == "Plug-in Hybrid":  # comb08 = charge-sustaining, fuel only
        return "plug_in_hybrid", energy, True
    if kind == "Hybrid":
        return "hybrid", energy, True
    if kind in ("", "FFV", "Diesel"):  # FFV: comb08 is the gasoline rating
        return ("diesel" if energy == "diesel" else "petrol"), energy, True
    raise ValueError(f"unmapped EPA atvType {kind!r} (id {row['id']})")


def epa_label(row: dict[str, str]) -> str:
    parts = []
    if row["displ"] not in ("", "0", "NA"):
        parts.append(f"{row['displ']} L")
    if row["cylinders"] not in ("", "0", "NA"):
        parts.append(f"{row['cylinders']} cyl")
    if row["tCharger"] == "T":
        parts.append("turbo")
    if row["sCharger"] == "S":
        parts.append("supercharged")
    if row["evMotor"] and row["atvType"] in ("EV", "FCV", "eFCV"):
        parts.append(row["evMotor"])
    parts += [row["trany"], row["drive"], row["fuelType"], row["year"]]
    return ", ".join(clean(p) for p in parts if p)


def build_epa(path: Path, stats: Counter[str]) -> list[Record]:
    with zipfile.ZipFile(path) as archive:
        text = archive.read("vehicles.csv").decode("utf-8-sig")
    entries: list[tuple[int, Record, str]] = []
    for row in csv.DictReader(io.StringIO(text)):
        year = int(row["year"])
        if year < FIRST_MODEL_YEAR:
            continue
        stats["source rows in range"] += 1
        classified = epa_classify(row)
        if classified is None:
            stats["excluded: natural-gas only"] += 1
            continue
        powertrain, energy, use_rating = classified
        consumption = None
        if use_rating and row["comb08"] not in ("", "0"):
            consumption = rating(row["comb08"], "mpg_us")
        record = vehicle(
            f"us-{int(row['id'])}",
            clean(row["make"]),
            clean(row["model"]),
            year,
            epa_label(row),
            powertrain,
            energy,
            consumption,
        )
        detail = "; ".join(clean(row[k]) for k in ("eng_dscr", "trans_dscr") if row[k])
        entries.append((int(row["id"]), record, detail))

    def shown(r: Record) -> tuple[str, str, str]:
        return r["make"], r["model"], r["label"]

    # Rows the label cannot tell apart get EPA's engine/transmission description,
    # then, if still ambiguous, the EPA record number.
    seen = Counter(shown(r) for _, r, _ in entries)
    for _, record, detail in entries:
        if seen[shown(record)] > 1 and detail:
            record["label"] += f" [{detail}]"
    unique: dict[str, Record] = {}
    for _, record, _ in sorted(entries, key=lambda e: e[0]):
        content = json.dumps({k: v for k, v in record.items() if k != "id"}, sort_keys=True)
        if content in unique:
            stats["collapsed: indistinguishable duplicate"] += 1
        else:
            unique[content] = record
    records = list(unique.values())
    seen = Counter(shown(r) for r in records)
    for record in records:
        if seen[shown(record)] > 1:
            record["label"] += f" (EPA record {record['id'].removeprefix('us-')})"
    return records


# ------------------------------------------------------------------------- ADEME

# Energie code -> (powertrain, energy_type, consumption rule, label text)
ADEME_ENERGY: dict[str, tuple[str, str | None, str | None, str]] = {
    "ESSENCE": ("petrol", "gasoline", "fuel", "petrol"),
    "GAZOLE": ("diesel", "diesel", "fuel", "diesel"),
    "ESS+ELEC HNR": ("hybrid", "gasoline", "fuel", "petrol hybrid, not plug-in"),
    "GAZ+ELEC HNR": ("hybrid", "diesel", "fuel", "diesel hybrid, not plug-in"),
    # Published figures are weighted (charge-depleting + sustaining): not usable.
    "ELEC+ESSENC HR": ("plug_in_hybrid", "gasoline", None, "petrol plug-in hybrid"),
    "ELEC+GAZOLE HR": ("plug_in_hybrid", "diesel", None, "diesel plug-in hybrid"),
    "ELECTRIC": ("electric", "electricity", "elec", "electric"),
    # Published figures are on E85, not gasoline.
    "SUPERETHANOL": ("petrol", "gasoline", None, "flex-fuel E85"),
    # Rows mix petrol-mode and LPG-mode figures with no field saying which.
    "ESS+G.P.L.": ("lpg", None, None, "petrol/LPG bi-fuel"),
}
ADEME_COLUMNS = {
    "fuel": ("Conso vitesse mixte Min", "Conso vitesse mixte Max", "l_per_100km", "L/100 km"),
    "elec": ("Conso elec Min", "Conso elec Max", "wh_per_km", "Wh/km"),
}
# WLTP speed phases, in the order the contract names them. Combustion cars only.
ADEME_PHASES = {
    "low": "Conso basse vitesse",
    "medium": "Conso moyenne vitesse",
    "high": "Conso haute vitesse",
    "extra_high": "Conso T-haute vitesse",
}
ADEME_BODY = {
    "BERLINE": "saloon or hatchback",
    "BREAK": "estate",
    "CABRIOLET": "convertible",
    "COMBISPACE": "van-based people carrier",
    "COUPE": "coupe",
    "MINIBUS": "minibus",
    "MINISPACE": "small people carrier",
    "MONOSPACE": "people carrier",
    "MONOSPACE COMPACT": "compact people carrier",
    "TS TERRAINS/CHEMINS": "SUV",
}
ADEME_GEARBOX = {
    "AUTOMATIQUE": "automatic",
    "MECANIQUE": "manual",
    "VARIATION CONTINUE": "CVT",
    "VARIATION ELECTRIQUE": "electric drive",
}


def ademe_midpoint(row: dict[str, str], low_column: str, high_column: str) -> Decimal | None:
    """The middle of a published minimum-maximum range, or the only figure given.

    A car's own WLTP value lies inside the range and depends on its options, which nobody
    evaluating an offer knows. The middle is the least biased single figure; the gap to real
    use is corrected by the evaluator, not here.
    """
    figures = [
        Decimal(row[column].replace(",", "."))
        for column in (low_column, high_column)
        if row[column]
    ]
    figures = [figure for figure in figures if figure > 0]
    return sum(figures, Decimal(0)) / len(figures) if figures else None


def plain(value: Decimal) -> str:
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def ademe_distinct(entries: list[tuple[Record, str, str]], stats: Counter[str]) -> list[Record]:
    """Labels a person can tell apart, one record for each."""
    # Versions with the same description differ in their rating (wheels, trim): show it.
    seen = Counter((r["make"], r["model"], r["label"]) for r, _, _ in entries)
    for record, _, figure in entries:
        if seen[(record["make"], record["model"], record["label"])] > 1 and figure:
            record["label"] += f", {figure}"
    seen = Counter((r["make"], r["model"], r["label"]) for r, _, _ in entries)
    records: dict[tuple[str, str, str], Record] = {}
    for record, gears, _ in entries:
        if seen[(record["make"], record["model"], record["label"])] > 1 and gears not in ("", "0"):
            record["label"] += f", {gears} gears"
        # Same description, gearbox and rating to 0.1 L/100 km (or Wh/km): one choice is enough.
        shown = (record["make"], record["model"], record["label"])
        if shown in records:
            stats["collapsed: same description and rating to one decimal"] += 1
        else:
            records[shown] = record
    return list(records.values())


def build_ademe(path: Path, stats: Counter[str]) -> list[Record]:
    text = path.read_text(encoding="utf-8-sig")
    unique: dict[str, tuple[Record, str, str]] = {}
    for row in csv.DictReader(io.StringIO(text), delimiter=";"):
        stats["source rows"] += 1
        powertrain, energy, rule, energy_label = ADEME_ENERGY[row["Energie"]]
        consumption = None
        figure = ""
        if rule is not None:
            low_column, high_column, unit, unit_label = ADEME_COLUMNS[rule]
            middle = ademe_midpoint(row, low_column, high_column)
            if middle is not None:
                # Two decimals: the published range is wider than anything finer (it is displayed).
                consumption = rating(plain(round(middle, 2)), unit)
                figure = f"{plain(round(middle, 1))} {unit_label}"
                phases = {
                    phase: ademe_midpoint(row, f"{column} Min", f"{column} Max")
                    for phase, column in ADEME_PHASES.items()
                }
                if rule == "fuel" and all(phases.values()):
                    consumption["phases"] = {
                        phase: check_decimal(plain(value))
                        for phase, value in phases.items()
                        if value is not None
                    }
                    stats["with speed phases"] += 1
        parts = [clean(row["Description Commerciale"])]
        if row["Cylindrée"] not in ("", "0"):
            parts.append(f"{row['Cylindrée']} cm3")
        parts += [
            ADEME_GEARBOX[row["Type de boite"].strip()],
            energy_label,
            ADEME_BODY[row["Carrosserie"].strip()],
        ]
        record = vehicle(
            "",
            clean(row["Marque"]),
            clean(row["Libellé modèle"]),
            None,
            ", ".join(p for p in parts if p),
            powertrain,
            energy,
            consumption,
        )
        content = json.dumps(record, sort_keys=True, ensure_ascii=False)
        if content in unique:
            stats["collapsed: indistinguishable duplicate"] += 1
        else:
            digest = hashlib.sha256(content.encode()).hexdigest()[:16]
            record["id"] = f"fr-{digest}"
            # Rating, then gearbox ratio count, only to tell otherwise identical labels apart.
            unique[content] = (record, row["Nombre rapports"], figure)
    return ademe_distinct(list(unique.values()), stats)


# ------------------------------------------------------------------------ prices


def price(
    country: str,
    energy_type: str,
    amount: str,
    currency: str,
    per_unit: str,
    observed_on: str,
    kind: str,
    grade: str,
    source: tuple[str, str, str],
    retrieved_at: str,
) -> Record:
    date.fromisoformat(observed_on)
    name, url, provider_id = source
    return {
        "country": country,
        "energy_type": energy_type,
        "amount": check_decimal(amount),
        "currency": currency,
        "per_unit": per_unit,
        "observed_on": observed_on,
        "kind": kind,
        "grade": grade,
        "source_name": name,
        "source_url": url,
        "provider_id": provider_id,
        "retrieved_at": retrieved_at,
    }


def xlsx_cells(path: Path) -> list[dict[str, tuple[str, str]]]:
    """First worksheet as rows of {column letter: (cell type, raw value)}."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        shared = [
            "".join(t.text or "" for t in item.iterfind(".//m:t", ns))
            for item in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        ]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iterfind(".//m:sheetData/m:row", ns):
        cells: dict[str, tuple[str, str]] = {}
        for cell in row.iterfind("m:c", ns):
            raw = cell.findtext("m:v", default="", namespaces=ns)
            if not raw:
                continue
            kind = cell.get("t", "n")
            column = cell.get("r", "").rstrip("0123456789")
            cells[column] = (kind, shared[int(raw)] if kind == "s" else raw)
        rows.append(cells)
    return rows


def per_litre(raw: str, stats: Counter[str], country: str) -> str:
    """EUR per 1000 L -> EUR per L by moving the decimal point.

    The stored cell is a binary double; 15 significant digits is what the
    spreadsheet itself shows. Converted (non-euro) cells carry more decimals than
    DecimalString allows and are rounded half-even to 6 places.
    """
    amount = Decimal(format(float(raw), ".15g")).scaleb(-3)
    exponent = amount.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -6:
        amount = amount.quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN)
        stats[f"rounded to 6 decimals: {country}"] += 1
    text = format(amount, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def build_eu(path: Path, retrieved_at: str, stats: Counter[str]) -> list[Record]:
    rows = xlsx_cells(path)
    header, units = rows[0], rows[1]
    columns = {
        "B": ("gasoline", "Euro-super 95", "Euro-super 95"),
        "C": ("diesel", "Automotive gas oil", "Automotive gas oil"),
        "G": ("lpg", "LPG motor fuel", "LPG motor fuel"),
    }
    if header["A"][1] != "in EUR":
        raise ValueError("unexpected bulletin currency header")
    for column, (_, expected, _) in columns.items():
        if expected not in clean(header[column][1]) or units[column][1] != "1000 l":
            raise ValueError(f"unexpected bulletin column {column}")
    observed = (date(1899, 12, 30) + timedelta(days=int(units["A"][1]))).isoformat()
    source = ("European Commission, Weekly Oil Bulletin (with taxes)", WOB_URL, "eu_oil_bulletin")
    prices = []
    found = set()
    for row in rows[2:]:
        country = EU_COUNTRIES.get(clean(row.get("A", ("", ""))[1]))
        if country is None:
            continue
        found.add(country)
        for column, (energy, _, grade) in columns.items():
            if column in row:
                amount = per_litre(row[column][1], stats, country)
                prices.append(
                    price(country, energy, amount, "EUR", "l", observed,
                          "national_average", grade, source, retrieved_at)
                )  # fmt: skip
    if found != set(EU_COUNTRIES.values()):
        raise ValueError("bulletin does not list all 27 member states")
    return prices


def table_rows(markup: str) -> list[list[str]]:
    rows = []
    for row in re.findall(r"(?is)<tr\b.*?</tr>", markup):
        cells = re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", row)
        rows.append([clean(html.unescape(re.sub(r"<[^>]+>", " ", c))) for c in cells])
    return rows


def build_eia(path: Path, retrieved_at: str) -> list[Record]:
    page = path.read_text(encoding="utf-8")
    source = ("U.S. Energy Information Administration, Gasoline and Diesel Fuel Update",
              EIA_URL, "us_eia")  # fmt: skip
    prices = []
    for energy, caption, grade in (
        ("gasoline", "U.S. Regular Gasoline Prices", "regular"),
        ("diesel", "U.S. On-Highway Diesel Fuel Prices", "on-highway diesel"),
    ):
        table = page[page.index(caption) :]
        rows = table_rows(table[: table.index("</table>")])
        dates = next(r for r in rows if any(re.fullmatch(r"\d\d/\d\d/\d\d", c) for c in r))
        national = next(r for r in rows if r and r[0] == "U.S.")
        # Cells 1 to 3 are the three latest weeks; cell 3 is the newest.
        observed = datetime.strptime(dates[3], "%m/%d/%y").date().isoformat()  # noqa: DTZ007
        prices.append(
            price("US", energy, national[3], "USD", "gal_us", observed,
                  "national_average", grade, source, retrieved_at)
        )  # fmt: skip
    return prices


def build_tn(path: Path, retrieved_at: str, expected: date = TN_EFFECTIVE) -> list[Record]:
    months = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
              "septembre", "octobre", "novembre", "décembre"]  # fmt: skip
    pattern = re.compile(rf"(\d{{1,2}})(?:er)? ({'|'.join(months)}) (\d{{4}})", re.IGNORECASE)
    products = {
        "essence sans plomb": "gasoline",
        "gasoil sans soufre": "diesel",
        "gasoil ordinaire": "diesel",
    }
    current: date | None = None
    seen: set[date] = set()
    latest: dict[str, tuple[date, str]] = {}
    for row in table_rows(path.read_text(encoding="utf-8")):
        product = next((c.lower() for c in row if c.lower() in products), None)
        if product is None:
            continue
        # The effective date is the last full date on the first row of a group.
        for cell in row:
            for day, month, year in pattern.findall(cell):
                current = date(int(year), months.index(month.lower()) + 1, int(day))
                seen.add(current)
        if current is not None and re.fullmatch(r"\d{4}", row[-1]):
            latest[product] = (current, row[-1])
    source = ("Ministry of Industry, Mines and Energy of Tunisia", TN_URL, "tn_ministry_energy")
    prices = []
    if set(latest) != set(products):
        raise ValueError(f"Tunisian table lacks {sorted(set(products) - set(latest))}")
    for product, energy in products.items():  # recommended grade first
        effective, millimes = latest[product]
        if effective != max(seen):
            raise ValueError(f"Tunisian table is not in date order ({product}: {effective})")
        if effective != expected:
            raise ValueError(
                f"Tunisian table changed ({product}: {effective}, expected {expected}); "
                "review it by hand, then pass the new effective date"
            )
        amount = format(Decimal(millimes).scaleb(-3), "f")
        prices.append(
            price("TN", energy, amount, "TND", "l", effective.isoformat(),
                  "regulated", product, source, retrieved_at)
        )  # fmt: skip
    return prices


def build_prices(
    wob_xlsx: Path,
    eia_html: Path,
    tn_html: Path,
    retrieved_at: str,
    stats: Counter[str],
    tn_effective: date = TN_EFFECTIVE,
) -> list[Record]:
    prices = (
        build_eu(wob_xlsx, retrieved_at, stats)
        + build_eia(eia_html, retrieved_at)
        + build_tn(tn_html, retrieved_at, tn_effective)
    )
    # Stable sort: the recommended grade stays first within country and energy type.
    prices.sort(key=lambda p: (p["country"], p["energy_type"]))
    return prices


# ------------------------------------------------------------------------ output


def json_lines(records: list[Record]) -> bytes:
    body = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records)
    return f"[\n{body}\n]\n".encode()


def vehicle_order(record: Record) -> tuple[str, str, int, str, str]:
    return (
        record["make"].casefold(),
        record["model"].casefold(),
        -record.get("model_year", 0),
        record["label"],
        record["id"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("epa-zip", "ademe-csv", "wob-xlsx", "eia-html", "tn-html"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--retrieved-at", required=True, help="RFC 3339 download time, UTC")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument(
        "--tn-effective-date",
        type=date.fromisoformat,
        default=TN_EFFECTIVE,
        help=f"newest effective date expected in the Tunisian table (default {TN_EFFECTIVE})",
    )
    args = parser.parse_args()

    retrieved = datetime.fromisoformat(args.retrieved_at)
    if retrieved.tzinfo is None:
        parser.error("--retrieved-at needs a time zone")
    for path in (args.epa_zip, args.ademe_csv, args.wob_xlsx, args.eia_html, args.tn_html):
        print(f"input  {hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")

    epa_stats: Counter[str] = Counter()
    ademe_stats: Counter[str] = Counter()
    price_stats: Counter[str] = Counter()
    vehicles = {
        "us": sorted(build_epa(args.epa_zip, epa_stats), key=vehicle_order),
        "fr": sorted(build_ademe(args.ademe_csv, ademe_stats), key=vehicle_order),
    }
    prices = build_prices(
        args.wob_xlsx,
        args.eia_html,
        args.tn_html,
        args.retrieved_at,
        price_stats,
        args.tn_effective_date,
    )

    markets = [
        {"id": "us", "dataset_name": "US EPA / DOE fueleconomy.gov vehicle data",
         "dataset_url": EPA_URL, "retrieved_on": retrieved.date().isoformat()},
        {"id": "fr", "dataset_name": "ADEME Car Labelling (Licence Ouverte)",
         "dataset_url": ADEME_URL, "retrieved_on": retrieved.date().isoformat()},
    ]  # fmt: skip

    outputs = {
        "markets.json": json_lines(markets),
        "energy-prices.json": json_lines(prices),
    }
    for market, records in vehicles.items():
        if len({r["id"] for r in records}) != len(records):
            raise ValueError(f"duplicate ids in market {market}")
        shown = {(r["make"], r["model"], r["label"]) for r in records}
        if len(shown) != len(records):
            raise ValueError(f"indistinguishable labels in market {market}")
        # mtime=0 and no file name keep the gzip header reproducible.
        outputs[f"vehicles-{market}.json.gz"] = gzip.compress(
            json_lines(records), compresslevel=9, mtime=0
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in sorted(outputs.items()):
        (args.out_dir / name).write_bytes(data)
        print(f"output {hashlib.sha256(data).hexdigest()}  {name}  {len(data)} bytes")

    for market, records in vehicles.items():
        stats = epa_stats if market == "us" else ademe_stats
        print(f"\n[{market}] records={len(records)} {dict(stats)}")
        print("  powertrain", dict(Counter(r["powertrain"] for r in records)))
        print(
            "  without consumption",
            dict(Counter(r["powertrain"] for r in records if "consumption" not in r)),
        )
        print("  without energy_type",
              sum("energy_type" not in r for r in records),
              "makes", len({r["make"] for r in records}))  # fmt: skip
    print(f"\n[prices] records={len(prices)} countries={len({p['country'] for p in prices})}")
    print(" ", dict(Counter(p["energy_type"] for p in prices)))
    print(" ", dict(price_stats))


if __name__ == "__main__":
    main()
