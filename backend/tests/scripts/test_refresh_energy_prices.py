"""Offline price refresh (backend/scripts/refresh_energy_prices.py), on small synthetic sources.

Every source file here is MOCK data built by this module: the amounts are invented and only
the layout follows the real files. No test touches the network.
"""

from __future__ import annotations

import importlib.util
import io
import json
import zipfile
from datetime import date
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
RETRIEVED_AT = "2026-12-09T20:15:58Z"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"scripts_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


refresh = _load("refresh_energy_prices")
build = refresh.load_build_lookups()

EU_MEMBERS: list[str] = sorted(build.EU_COUNTRIES)


# ------------------------------------------------------------------ MOCK source files


def _xlsx(rows: list[list[tuple[str, str, str]]]) -> bytes:
    """A minimal workbook: rows of (column, type "s" or "n", value)."""
    strings: list[str] = []
    sheet_rows = []
    for number, row in enumerate(rows, start=1):
        cells = []
        for column, kind, value in row:
            if kind == "s":
                strings.append(value)
                cells.append(f'<c r="{column}{number}" t="s"><v>{len(strings) - 1}</v></c>')
            else:
                cells.append(f'<c r="{column}{number}"><v>{value}</v></c>')
        sheet_rows.append(f'<row r="{number}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    shared = "".join(f"<si><t>{s}</t></si>" for s in strings)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("xl/sharedStrings.xml", f"<sst {ns}>{shared}</sst>")
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f"<worksheet {ns}><sheetData>{''.join(sheet_rows)}</sheetData></worksheet>",
        )
    return data.getvalue()


def wob_bytes(
    *, bulletin: date = date(2026, 12, 7), members: list[str] | None = None, header: str = "in EUR"
) -> bytes:
    serial = (bulletin - date(1899, 12, 30)).days
    rows = [
        [("A", "s", header), ("B", "s", "Euro-super 95"), ("C", "s", "Automotive gas oil"),
         ("G", "s", "LPG motor fuel")],
        [("A", "n", str(serial)), ("B", "s", "1000 l"), ("C", "s", "1000 l"), ("G", "s", "1000 l")],
    ]  # fmt: skip
    for position, name in enumerate(EU_MEMBERS if members is None else members):
        rows.append(
            [("A", "s", name), ("B", "n", f"{1500 + position}.5"), ("C", "n", "1600"),
             ("G", "n", "800.25")]
        )  # fmt: skip
    return _xlsx(rows)


def eia_bytes(*, newest: str = "12/07/26", caption: str = "U.S. Regular Gasoline Prices") -> bytes:
    def table(title: str, amounts: tuple[str, str, str]) -> str:
        return (
            f"<table><caption>{title}</caption>"
            f"<tr><th></th><th>11/24/26</th><th>11/30/26</th><th>{newest}</th></tr>"
            f"<tr><td>U.S.</td><td>{amounts[0]}</td><td>{amounts[1]}</td><td>{amounts[2]}</td></tr>"
            "<tr><td>East Coast</td><td>1</td><td>2</td><td>3</td></tr></table>"
        )

    page = (
        "<html><body>"
        + table(caption, ("3.501", "3.505", "3.464"))
        + table("U.S. On-Highway Diesel Fuel Prices", ("5.4", "5.474", "5.286"))
        + "</body></html>"
    )
    return page.encode()


TN_HEADER = (
    "<tr><th>Date du comité technique</th><th>Produits pétroliers</th><th>Montant</th>"
    "<th>Date d'entrée en vigueur</th><th>Prix de vente au public</th></tr>"
)


def tn_group(effective: str, prices: tuple[str, str, str]) -> str:
    return (
        f"<tr><td>---</td><td>Essence sans plomb</td><td>+1 millimes</td><td>{effective}</td>"
        f"<td>{prices[0]}</td></tr>"
        f"<tr><td>Gasoil sans soufre</td><td>+1 millimes</td><td>{prices[1]}</td></tr>"
        f"<tr><td>Gasoil Ordinaire</td><td>+1 millimes</td><td>{prices[2]}</td></tr>"
    )


def tn_bytes(*groups: str) -> bytes:
    if not groups:
        groups = (
            tn_group("18 septembre 2022", ("2400", "2080", "1860")),
            tn_group("24 novembre 2022", ("2525", "2205", "1985")),
        )
    return f"<html><table>{TN_HEADER}{''.join(groups)}</table></html>".encode()


def sources(**override: bytes) -> dict[str, bytes]:
    return {"wob.xlsx": wob_bytes(), "eia.html": eia_bytes(), "tn.html": tn_bytes()} | override


def write_sources(directory: Path, files: dict[str, bytes]) -> Path:
    directory.mkdir()
    for name, data in files.items():
        (directory / name).write_bytes(data)
    return directory


def run(*args: str | Path) -> int:
    result = refresh.main([str(a) for a in args])
    assert isinstance(result, int)
    return result


def read(path: Path) -> list[dict[str, Any]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, list)
    return value


# ------------------------------------------------------------------------------ tests


def test_rebuild_from_downloaded_files(tmp_path: Path) -> None:
    directory = write_sources(tmp_path / "dl", sources())
    out = tmp_path / "energy-prices.json"
    assert run("--from-dir", directory, "--retrieved-at", RETRIEVED_AT, "--out", out) == 0

    records = read(out)
    assert len(records) == 27 * 3 + 2 + 3
    assert {r["retrieved_at"] for r in records} == {RETRIEVED_AT}
    tn = [(r["energy_type"], r["grade"], r["amount"], r["observed_on"]) for r in records if r["country"] == "TN"]  # fmt: skip
    assert tn == [
        ("diesel", "gasoil sans soufre", "2.205", "2022-11-24"),
        ("diesel", "gasoil ordinaire", "1.985", "2022-11-24"),
        ("gasoline", "essence sans plomb", "2.525", "2022-11-24"),
    ]
    us = {r["energy_type"]: (r["amount"], r["per_unit"], r["observed_on"]) for r in records if r["country"] == "US"}  # fmt: skip
    assert us == {"diesel": ("5.286", "gal_us", "2026-12-07"), "gasoline": ("3.464", "gal_us", "2026-12-07")}  # fmt: skip
    austria = {r["energy_type"]: r["amount"] for r in records if r["country"] == "AT"}
    assert austria == {"diesel": "1.6", "gasoline": "1.5005", "lpg": "0.80025"}
    assert {r["observed_on"] for r in records if r["provider_id"] == "eu_oil_bulletin"} == {"2026-12-07"}  # fmt: skip

    # Same bytes as build_lookups.py writes for prices: one record per line, LF only.
    expected = build.json_lines(
        build.build_prices(
            directory / "wob.xlsx", directory / "eia.html", directory / "tn.html",
            RETRIEVED_AT, build.Counter(),
        )
    )  # fmt: skip
    assert out.read_bytes() == expected
    assert b"\r" not in expected
    assert not (tmp_path / "energy-prices.json.tmp").exists()


def test_new_tunisian_date_needs_explicit_acceptance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    newer = tn_bytes(
        tn_group("24 novembre 2022", ("2525", "2205", "1985")),
        tn_group("1 décembre 2026", ("2600", "2300", "2100")),
    )
    directory = write_sources(tmp_path / "dl", sources(**{"tn.html": newer}))
    out = tmp_path / "energy-prices.json"
    out.write_text("[]\n", encoding="utf-8")

    assert run("--from-dir", directory, "--retrieved-at", RETRIEVED_AT, "--out", out) == 1
    assert "Tunisian table changed" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "[]\n"

    accepted = ("--tn-effective-date", "2026-12-01")
    assert run("--from-dir", directory, "--retrieved-at", RETRIEVED_AT, "--out", out, *accepted) == 0  # fmt: skip
    tn = {r["grade"]: (r["amount"], r["observed_on"]) for r in read(out) if r["country"] == "TN"}
    assert tn == {
        "essence sans plomb": ("2.600", "2026-12-01"),
        "gasoil sans soufre": ("2.300", "2026-12-01"),
        "gasoil ordinaire": ("2.100", "2026-12-01"),
    }


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("wob.xlsx", wob_bytes(header="in USD"), "currency header"),
        ("wob.xlsx", wob_bytes(members=EU_MEMBERS[1:]), "all 27 member states"),
        ("wob.xlsx", b"not a zip", "BadZipFile"),
        ("eia.html", eia_bytes(caption="Regular Gasoline"), "substring not found"),
        ("eia.html", eia_bytes(newest="2026-12-07"), "does not match format"),
        (
            "tn.html",
            tn_bytes(
                tn_group("24 novembre 2022", ("2525", "2205", "x")).replace(
                    "Gasoil Ordinaire", "GPL"
                )
            ),
            "lacks",
        ),
        (
            "tn.html",
            tn_bytes(
                tn_group("24 novembre 2022", ("2525", "2205", "1985")),
                tn_group("18 septembre 2022", ("2400", "2080", "1860")),
            ),
            "not in date order",
        ),
        ("tn.html", tn_bytes(tn_group("24 novembre 2022", ("2525", "2205.5", "1985"))), "lacks"),
    ],
)
def test_unexpected_source_format_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, data: bytes, message: str
) -> None:
    directory = write_sources(tmp_path / "dl", sources(**{name: data}))
    out = tmp_path / "energy-prices.json"
    out.write_text("[]\n", encoding="utf-8")
    assert run("--from-dir", directory, "--retrieved-at", RETRIEVED_AT, "--out", out) == 1
    error = capsys.readouterr().err
    assert message in error
    assert "was not changed" in error
    assert out.read_text(encoding="utf-8") == "[]\n"


def test_missing_source_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = sources()
    del files["eia.html"]
    directory = write_sources(tmp_path / "dl", files)
    out = tmp_path / "energy-prices.json"
    assert run("--from-dir", directory, "--retrieved-at", RETRIEVED_AT, "--out", out) == 1
    assert "missing source file" in capsys.readouterr().err
    assert not out.exists()


def test_older_source_than_the_committed_file_needs_a_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "energy-prices.json"
    newer = write_sources(tmp_path / "new", sources())
    assert run("--from-dir", newer, "--retrieved-at", RETRIEVED_AT, "--out", out) == 0
    committed = out.read_bytes()

    older = write_sources(tmp_path / "old", sources(**{"wob.xlsx": wob_bytes(bulletin=date(2026, 11, 30))}))  # fmt: skip
    assert run("--from-dir", older, "--retrieved-at", RETRIEVED_AT, "--out", out) == 1
    assert "older than the committed file" in capsys.readouterr().err
    assert out.read_bytes() == committed
    assert run("--from-dir", older, "--retrieved-at", RETRIEVED_AT, "--out", out, "--allow-older-dates") == 0  # fmt: skip
    assert {r["observed_on"] for r in read(out) if r["country"] == "AT"} == {"2026-11-30"}


def test_download_into_a_new_directory(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = sources()
    by_url = {url: files[name] for name, url in refresh.SOURCES.items()}
    requested: list[str] = []

    def fake_fetch(url: str) -> bytes:
        requested.append(url)
        return by_url[url]

    directory = tmp_path / "dl"
    out = tmp_path / "energy-prices.json"
    assert refresh.main(["--download-dir", str(directory), "--out", str(out)], fake_fetch) == 0
    assert requested == list(refresh.SOURCES.values())
    printed = capsys.readouterr().out
    for name, data in files.items():
        assert (directory / name).read_bytes() == data
        digest = build.hashlib.sha256(data).hexdigest()
        assert f"input  {digest}  {name}  {len(data)} bytes" in printed
    assert len(read(out)) == 86

    # The directory now holds files: a second download into it is refused before any request.
    requested.clear()
    assert refresh.main(["--download-dir", str(directory), "--out", str(out)], fake_fetch) == 1
    assert requested == []
    assert "must be a new or empty directory" in capsys.readouterr().err


def test_failed_download_leaves_the_output_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def failing_fetch(url: str) -> bytes:
        raise TimeoutError(f"timed out: {url}")

    out = tmp_path / "energy-prices.json"
    out.write_text("[]\n", encoding="utf-8")
    assert refresh.main(["--download-dir", str(tmp_path / "dl"), "--out", str(out)], failing_fetch) == 1  # fmt: skip
    assert "timed out" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "[]\n"


@pytest.mark.parametrize("value", ["2026-12-09T20:15:58", "yesterday", "2999-01-01T00:00:00Z"])
def test_retrieval_time_is_checked(tmp_path: Path, value: str) -> None:
    directory = write_sources(tmp_path / "dl", sources())
    out = tmp_path / "energy-prices.json"
    assert run("--from-dir", directory, "--retrieved-at", value, "--out", out) == 1
    assert not out.exists()


@pytest.mark.parametrize(
    "args",
    [
        ["--from-dir", "x"],
        ["--download-dir", "x", "--retrieved-at", RETRIEVED_AT],
        ["--download-dir", "x", "--from-dir", "y"],
        [],
    ],
)
def test_argument_combinations(args: list[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        refresh.main(args)
    assert excinfo.value.code == 2


def test_only_https_is_fetched() -> None:
    with pytest.raises(refresh.RefreshError, match="non-HTTPS"):
        refresh.fetch("http://example.test/prices")


def test_committed_tunisian_review_date() -> None:
    """Changing this date is a deliberate review step (docs/data/lookup-snapshots.md)."""
    assert date(2022, 11, 24) == build.TN_EFFECTIVE
