"""French catalogue build on MOCK rows with the ADEME column names. No network."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any

from tests.scripts.test_refresh_energy_prices import _load

build = _load("build_lookups")

ROW = {
    "Marque": "MOCK",
    "Libellé modèle": "ONE",
    "Description Commerciale": "ONE 1.0",
    "Cylindrée": "999",
    "Type de boite": "MECANIQUE",
    "Carrosserie": "BERLINE",
    "Nombre rapports": "6",
    "Energie": "ESSENCE",
    "Conso vitesse mixte Min": "5,0",
    "Conso vitesse mixte Max": "5,5",
    "Conso elec Min": "",
    "Conso elec Max": "",
    "Conso basse vitesse Min": "6,0",
    "Conso basse vitesse Max": "7,0",
    "Conso moyenne vitesse Min": "5,1",
    "Conso moyenne vitesse Max": "5,2",
    "Conso haute vitesse Min": "4,4",
    "Conso haute vitesse Max": "4,6",
    "Conso T-haute vitesse Min": "6,1",
    "Conso T-haute vitesse Max": "",
}


def records(tmp_path: Path, *rows: dict[str, str]) -> tuple[list[dict[str, Any]], Counter[str]]:
    path = tmp_path / "ademe.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(ROW), delimiter=";")
        writer.writeheader()
        writer.writerows([ROW | row for row in rows])
    stats: Counter[str] = Counter()
    return build.build_ademe(path, stats), stats


def test_middle_of_the_published_range_and_its_phases(tmp_path: Path) -> None:
    (record,), stats = records(tmp_path, {})
    assert record["label"] == "ONE 1.0, 999 cm3, manual, petrol, saloon or hatchback"
    assert record["consumption"] == {
        "value": "5.25",
        "unit": "l_per_100km",
        "basis": "official_rating",
        "phases": {"low": "6.5", "medium": "5.15", "high": "4.5", "extra_high": "6.1"},
    }
    assert stats["with speed phases"] == 1


def test_a_missing_phase_leaves_all_phases_out(tmp_path: Path) -> None:
    missing = {"Conso basse vitesse Min": "", "Conso basse vitesse Max": "0"}
    (record,), _ = records(tmp_path, missing)
    assert "phases" not in record["consumption"]


def test_electric_and_unusable_ratings(tmp_path: Path) -> None:
    electric = {"Energie": "ELECTRIC", "Conso elec Min": "150", "Conso elec Max": "161"}
    plug_in = {"Energie": "ELEC+ESSENC HR"}
    first, second = records(tmp_path, electric, plug_in)[0]
    assert first["consumption"] == {
        "value": "155.5",
        "unit": "wh_per_km",
        "basis": "official_rating",
    }
    assert "consumption" not in second


def test_labels_tell_versions_apart(tmp_path: Path) -> None:
    heavier = {"Conso vitesse mixte Min": "6,0", "Conso vitesse mixte Max": "6,5"}
    same_shown_rating = {"Conso vitesse mixte Max": "5,51"}
    found, stats = records(tmp_path, {}, heavier, {}, same_shown_rating)
    labels = [record["label"].split(", ", 5)[5] for record in found]
    assert labels[0].startswith("5.2 L/100 km")
    assert labels[1].startswith("6.2 L/100 km")
    assert len({record["label"] for record in found}) == len(found)
    assert stats["collapsed: indistinguishable duplicate"] == 1
