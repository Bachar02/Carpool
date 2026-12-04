"""Loading of the normative contract fixtures, plus test-only currency data.

The fixtures (``contracts/fixtures/evaluations/``) are owned by Agent 1 and are read here,
never modified.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

REPOSITORY_ROOT: Final = Path(__file__).resolve().parents[3]
FIXTURES_DIR: Final = REPOSITORY_ROOT / "contracts" / "fixtures" / "evaluations"
OPENAPI_PATH: Final = REPOSITORY_ROOT / "contracts" / "openapi.yaml"
ISO4217_PATH: Final = REPOSITORY_ROOT / "backend" / "data" / "iso4217.csv"  # Agent 4

# Expected inventory (fixtures README): E01-E31 and X01-X23 are evaluation fixtures; R01 is the
# reference-data fixture. A deleted or renamed fixture must fail the suite.
EXPECTED_EVALUATION_FIXTURE_COUNT: Final = 54
EXPECTED_EVALUATION_FIXTURE_IDS: Final = frozenset(
    {f"E{number}" for number in range(1, 32)} | {f"X{number:02d}" for number in range(1, 24)}
)
REFERENCE_FIXTURE_ID: Final = "R01"

# TEST DATA, not the supported-currency table. ISO 4217 minor units for the codes the fixtures
# and generators use. The real table (backend/data/iso4217.csv) is owned by Agent 4.
FIXTURE_MINOR_UNITS: Final = MappingProxyType(
    {
        "EUR": 2,
        "GBP": 2,
        "JPY": 0,
        "KWD": 3,
        "USD": 2,
        "XAF": 0,
        "XOF": 0,
    }
)

# Spec §5.5 exclusions; none of them may appear in a supported-currency table.
EXCLUDED_CURRENCIES: Final = frozenset(
    {
        "XAU", "XAG", "XPD", "XPT", "XDR", "XSU", "XUA", "XBA", "XBB", "XBC", "XBD", "XTS", "XXX",
        "BOV", "CHE", "CHW", "CLF", "COU", "MXV", "USN", "UYI", "UYW",
    }
)  # fmt: skip


@dataclass(frozen=True)
class EvaluationFixture:
    fixture_id: str
    file_name: str
    evaluated_at: dt.datetime
    request: Any  # decoded JSON exactly as written, including intentionally invalid shapes
    expected_status: int
    expected: dict[str, Any]


def parse_fixture_instant(text: str) -> dt.datetime:
    """Fixture ``evaluated_at`` strings are RFC 3339 UTC with a ``Z`` suffix."""
    if not text.endswith("Z"):
        raise ValueError(f"fixture evaluated_at {text!r} is not in Z form")
    return dt.datetime.fromisoformat(text[:-1]).replace(tzinfo=dt.UTC)


def _read(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        document: dict[str, Any] = json.load(handle)
    return document


@cache
def evaluation_fixtures() -> tuple[EvaluationFixture, ...]:
    fixtures: list[EvaluationFixture] = []
    for path in sorted(FIXTURES_DIR.glob("*.json")):
        document = _read(path)
        if "request" not in document:
            continue
        fixtures.append(
            EvaluationFixture(
                fixture_id=document["id"],
                file_name=path.name,
                evaluated_at=parse_fixture_instant(document["evaluated_at"]),
                request=document["request"],
                expected_status=document["expected_status"],
                expected=document["expected"],
            )
        )
    return tuple(fixtures)


@cache
def reference_fixture() -> dict[str, Any]:
    matches = [
        _read(path)
        for path in sorted(FIXTURES_DIR.glob("*.json"))
        if _read(path).get("id") == REFERENCE_FIXTURE_ID
    ]
    if len(matches) != 1:
        raise AssertionError(
            f"expected exactly one {REFERENCE_FIXTURE_ID} fixture, found {len(matches)}"
        )
    return matches[0]


def all_fixture_files() -> tuple[Path, ...]:
    return tuple(sorted(FIXTURES_DIR.glob("*.json")))


@cache
def iso4217_rows() -> tuple[tuple[str, str], ...]:
    """``(code, minor_units text)`` for every data row of Agent 4's raw ISO 4217 table."""
    with ISO4217_PATH.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return tuple((row["code"], row["minor_units"]) for row in rows)


@cache
def supported_minor_units() -> MappingProxyType[str, int]:
    """The supported-currency table per spec §5.5, derived independently of the backend:
    the raw ISO table minus the spec's exclusion list. Rows without numeric minor units are
    expected to be excluded already (checked in tests)."""
    return MappingProxyType(
        {
            code: int(minor)
            for code, minor in iso4217_rows()
            if code not in EXCLUDED_CURRENCIES and minor.isdigit()
        }
    )
