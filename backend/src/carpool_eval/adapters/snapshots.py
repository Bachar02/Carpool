"""Committed vehicle and energy-price snapshots, read once at startup (ADR-0010 §1).

A missing file means "no coverage" (an empty result). A file that exists but is invalid stops
startup: committed data must not be silently dropped or repaired.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
import zlib
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final

from carpool_eval.domain.numbers import is_decimal_string
from carpool_eval.domain.prediction import Powertrain
from carpool_eval.domain.real_world import OfficialCycle, RatingPhase
from carpool_eval.domain.units import ConsumptionUnit, EnergyType, EnergyUnit
from carpool_eval.ports.providers import (
    Market,
    PriceKind,
    PriceReference,
    Provenance,
    RatedConsumption,
    VehicleMatch,
    VehicleVariant,
)

MAX_SNAPSHOT_BYTES: Final = 32 * 1024 * 1024  # decompressed
_PROVIDERS: Final = {"us": "us_epa", "fr": "fr_ademe"}
# Download time of the committed snapshot (docs/data/lookup-snapshots.md). It applies only while
# a market's ``retrieved_on`` is that day and its entry gives no ``retrieved_at`` of its own.
_SNAPSHOT_RETRIEVED_AT: Final = datetime(2026, 12, 4, 15, 32, 9, tzinfo=UTC)
# Test procedure behind each dataset's ratings.
_CYCLES: Final = {"us": OfficialCycle.EPA_LABEL, "fr": OfficialCycle.WLTP}
_PRICE_FILES: Final = ("energy-prices.json", "electricity-prices.json")
_MARKET_ID: Final = re.compile(r"[a-z]{2,8}")
_PROVIDER_ID: Final = re.compile(r"[a-z0-9_.-]+")
_CURRENCY: Final = re.compile(r"[A-Z]{3}")
_COUNTRY: Final = re.compile(r"[A-Z]{2}")
MAX_SEARCH_MATCHES: Final = 20


class SnapshotError(Exception):
    """A committed snapshot is unreadable or does not have the documented format."""


def _read_json(path: Path) -> list[dict[str, Any]]:
    try:
        with gzip.open(path, "rb") if path.suffix == ".gz" else path.open("rb") as handle:
            data = handle.read(MAX_SNAPSHOT_BYTES + 1)
        if len(data) > MAX_SNAPSHOT_BYTES:
            raise SnapshotError(f"{path.name} is larger than {MAX_SNAPSHOT_BYTES} bytes.")
        value = json.loads(data.decode("utf-8"))
    except (OSError, EOFError, zlib.error, ValueError, RecursionError) as exc:
        raise SnapshotError(f"{path.name} cannot be read ({type(exc).__name__}).") from None
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise SnapshotError(f"{path.name} must be an array of objects.")
    return value


def _text(item: Mapping[str, Any], name: str, pattern: re.Pattern[str] | None = None) -> str:
    value = item.get(name)
    if not isinstance(value, str) or not value or (pattern and not pattern.fullmatch(value)):
        raise ValueError(name)
    return value


def _decimal(item: Mapping[str, Any], name: str) -> str:
    value = _text(item, name)
    if not is_decimal_string(value):
        raise ValueError(name)
    return value


def _market(item: Mapping[str, Any]) -> Market:
    return Market(
        id=_text(item, "id", _MARKET_ID),
        dataset_name=_text(item, "dataset_name"),
        dataset_url=_text(item, "dataset_url"),
        retrieved_on=date.fromisoformat(_text(item, "retrieved_on")),
    )


def _retrieved_at(item: Mapping[str, Any], retrieved_on: date) -> datetime:
    """The entry's own time, the documented download time, or else the start of the day."""
    if "retrieved_at" in item:
        moment = datetime.fromisoformat(_text(item, "retrieved_at"))
        if moment.tzinfo is None:
            raise ValueError("retrieved_at")
        return moment.astimezone(UTC)
    if retrieved_on == _SNAPSHOT_RETRIEVED_AT.date():
        return _SNAPSHOT_RETRIEVED_AT
    return datetime.combine(retrieved_on, datetime.min.time(), tzinfo=UTC)


def _phases(rating: Mapping[str, Any]) -> dict[RatingPhase, str] | None:
    phases = rating.get("phases")
    if phases is None:
        return None
    if not isinstance(phases, dict) or set(phases) != {phase.value for phase in RatingPhase}:
        raise ValueError("phases")
    return {phase: _decimal(phases, phase.value) for phase in RatingPhase}


def _variant(
    item: Mapping[str, Any], provenance: Provenance, cycle: OfficialCycle | None
) -> VehicleVariant:
    year = item.get("model_year")
    if year is not None and type(year) is not int:
        raise ValueError("model_year")
    energy = item.get("energy_type")
    energy_type = None if energy is None else EnergyType(energy)
    consumption = None
    rating = item.get("consumption")
    if rating is not None:
        if not isinstance(rating, dict) or rating.get("basis") != "official_rating":
            raise ValueError("consumption")
        unit = ConsumptionUnit(_text(rating, "unit"))
        if energy_type is not None and unit.carrier is not energy_type.carrier:
            raise ValueError("consumption unit")
        phases = _phases(rating)
        if phases is not None and cycle is not OfficialCycle.WLTP:
            raise ValueError("phases")
        consumption = RatedConsumption(_decimal(rating, "value"), unit, cycle, phases)
    return VehicleVariant(
        id=_text(item, "id"),
        label=_text(item, "label"),
        powertrain=Powertrain(_text(item, "powertrain")),
        provenance=provenance,
        model_year=year,
        energy_type=energy_type,
        consumption=consumption,
    )


type _Index = dict[str, dict[str, list[VehicleVariant]]]  # make -> model -> variants


def _load_vehicles(path: Path, market: Market, retrieved_at: datetime) -> _Index:
    provenance = Provenance(_PROVIDERS.get(market.id, market.id), retrieved_at)
    index: _Index = {}
    for position, item in enumerate(_read_json(path)):
        try:
            make, model = _text(item, "make"), _text(item, "model")
            variant = _variant(item, provenance, _CYCLES.get(market.id))
        except ValueError as exc:
            raise SnapshotError(f"{path.name} entry {position}: invalid ({exc}).") from None
        index.setdefault(make, {}).setdefault(model, []).append(variant)
    for models in index.values():
        for variants in models.values():
            variants.sort(key=lambda v: (-(v.model_year or 0), v.label, v.id))
    return index


def _fold(text: str) -> str:
    """Case- and accent-insensitive form, for matching."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


# (folded make, folded "make model", the pair), in alphabetical order
type _SearchEntries = list[tuple[str, str, VehicleMatch]]


def _search_entries(index: _Index) -> _SearchEntries:
    entries = [
        (_fold(make), _fold(f"{make} {model}"), VehicleMatch(make, model))
        for make, models in index.items()
        for model in models
    ]
    return sorted(entries, key=lambda e: (e[0], e[1], e[2].make, e[2].model))


class SnapshotVehicleCatalog:
    def __init__(self, directory: Path) -> None:
        self._markets: dict[str, Market] = {}
        self._index: dict[str, _Index] = {}
        self._search: dict[str, _SearchEntries] = {}
        listing = directory / "markets.json"
        if not listing.is_file():
            return
        for position, item in enumerate(_read_json(listing)):
            try:
                market = _market(item)
                retrieved_at = _retrieved_at(item, market.retrieved_on)
            except ValueError as exc:
                raise SnapshotError(f"markets.json entry {position}: invalid ({exc}).") from None
            path = directory / f"vehicles-{market.id}.json.gz"
            if path.is_file():  # a market without its file is not offered
                self._markets[market.id] = market
                self._index[market.id] = _load_vehicles(path, market, retrieved_at)
                self._search[market.id] = _search_entries(self._index[market.id])

    def markets(self) -> tuple[Market, ...]:
        return tuple(self._markets.values())

    def makes(self, market: str) -> tuple[str, ...]:
        return tuple(sorted(self._index.get(market, {}), key=str.casefold))

    def models(self, market: str, make: str) -> tuple[str, ...]:
        return tuple(sorted(self._index.get(market, {}).get(make, {}), key=str.casefold))

    def variants(self, market: str, make: str, model: str) -> tuple[VehicleVariant, ...]:
        return tuple(self._index.get(market, {}).get(make, {}).get(model, ()))

    def search(self, market: str, query: str) -> tuple[VehicleMatch, ...]:
        tokens = [token for token in _fold(query).split() if token]
        if not tokens:
            return ()
        found = [
            (make, match)
            for make, name, match in self._search.get(market, [])
            if all(token in name for token in tokens)
        ]
        found.sort(key=lambda item: not item[0].startswith(tokens[0]))  # stable
        return tuple(match for _, match in found[:MAX_SEARCH_MATCHES])


def _price(item: Mapping[str, Any]) -> tuple[tuple[str, EnergyType], PriceReference]:
    retrieved_at = datetime.fromisoformat(_text(item, "retrieved_at"))
    if retrieved_at.tzinfo is None:
        raise ValueError("retrieved_at")
    grade = item.get("grade")
    reference = PriceReference(
        amount=_decimal(item, "amount"),
        currency=_text(item, "currency", _CURRENCY),
        per_unit=EnergyUnit(_text(item, "per_unit")),
        observed_on=date.fromisoformat(_text(item, "observed_on")),
        kind=PriceKind(_text(item, "kind")),
        source_name=_text(item, "source_name"),
        source_url=_text(item, "source_url"),
        provenance=Provenance(
            _text(item, "provider_id", _PROVIDER_ID), retrieved_at.astimezone(UTC)
        ),
        grade=None if grade is None else _text(item, "grade"),
    )
    energy_type = EnergyType(_text(item, "energy_type"))
    if reference.per_unit.carrier is not energy_type.carrier:
        raise ValueError("per_unit")
    return (_text(item, "country", _COUNTRY), energy_type), reference


class SnapshotEnergyPrices:
    def __init__(self, directory: Path) -> None:
        self._prices: dict[tuple[str, EnergyType], list[PriceReference]] = {}
        for name in _PRICE_FILES:
            if (directory / name).is_file():
                self._load(directory / name)

    def _load(self, path: Path) -> None:
        for position, item in enumerate(_read_json(path)):
            try:
                key, reference = _price(item)
            except ValueError as exc:
                raise SnapshotError(f"{path.name} entry {position}: invalid ({exc}).") from None
            self._prices.setdefault(key, []).append(reference)

    def prices(self, country: str, energy_type: EnergyType) -> tuple[PriceReference, ...]:
        return tuple(self._prices.get((country, energy_type), ()))
