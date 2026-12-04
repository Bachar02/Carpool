"""Supported-currency table (calculation-spec §5.5).

The raw ISO 4217 List One data is versioned in ``backend/data/iso4217.csv`` (provenance:
``docs/data/currency-source.md``, Agent 4). The composition root reads the file and passes its
text to ``parse_currency_table``; the domain performs no I/O. The methodology's exclusion list
is applied here, so the data file stays a faithful copy of the source.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Final

from carpool_eval.domain.errors import CurrencyTableError, UnknownCurrencyError

# §5.5 exclusions: precious metals, SDR and similar units, bond-market units, testing and
# no-currency codes, and fund codes. Real currencies such as XAF, XOF, XPF and XCD remain.
EXCLUDED_CURRENCY_CODES: Final = frozenset(
    {
        "XAU", "XAG", "XPD", "XPT",  # precious metals
        "XDR", "XSU", "XUA",  # SDR, SUCRE, ADB unit of account
        "XBA", "XBB", "XBC", "XBD",  # bond-market units
        "XTS", "XXX",  # testing, no currency
        "BOV", "CHE", "CHW", "CLF", "COU", "MXV", "USN", "UYI", "UYW",  # fund codes
    }
)  # fmt: skip

MAX_MINOR_UNITS: Final = 3  # contract ReferenceData.currencies.minor_units maximum
_CODE_PATTERN: Final = re.compile(r"[A-Z]{3}")
_MINOR_UNITS_PATTERN: Final = re.compile(r"[0-9]")
_REQUIRED_COLUMNS: Final = ("code", "minor_units")


@dataclass(frozen=True, slots=True)
class CurrencyTable:
    """Supported currencies and their minor units (number of decimal places)."""

    _minor_units: Mapping[str, int]

    def __contains__(self, code: object) -> bool:
        return code in self._minor_units

    def __iter__(self) -> Iterator[str]:
        return iter(sorted(self._minor_units))

    def __len__(self) -> int:
        return len(self._minor_units)

    def minor_units(self, code: str) -> int:
        try:
            return self._minor_units[code]
        except KeyError:
            raise UnknownCurrencyError(code) from None

    @classmethod
    def from_mapping(cls, minor_units: Mapping[str, int]) -> CurrencyTable:
        """Build a table from code → minor units, applying the §5.5 exclusions."""
        supported: dict[str, int] = {}
        for code, units in minor_units.items():
            if code in EXCLUDED_CURRENCY_CODES:
                continue
            if _CODE_PATTERN.fullmatch(code) is None:
                raise CurrencyTableError(f"invalid currency code {code!r}")
            if not 0 <= units <= MAX_MINOR_UNITS:
                raise CurrencyTableError(f"{code}: minor units {units} outside 0–{MAX_MINOR_UNITS}")
            supported[code] = units
        if not supported:
            raise CurrencyTableError("the currency table is empty")
        return cls(supported)


def parse_currency_table(csv_text: str) -> CurrencyTable:
    """Parse the ISO 4217 CSV (columns ``code,minor_units,…``) and apply the exclusions.

    ``minor_units`` may be ``N.A.`` only for excluded codes. Duplicate codes are rejected.
    """
    reader = csv.DictReader(csv_text.splitlines())
    if reader.fieldnames is None or not all(c in reader.fieldnames for c in _REQUIRED_COLUMNS):
        raise CurrencyTableError("currency table must have 'code' and 'minor_units' columns")
    minor_units: dict[str, int] = {}
    seen: set[str] = set()
    for line_number, row in enumerate(reader, start=2):
        code = (row.get("code") or "").strip()
        raw_units = (row.get("minor_units") or "").strip()
        if code in seen:
            raise CurrencyTableError(f"line {line_number}: duplicate code {code!r}")
        seen.add(code)
        if code in EXCLUDED_CURRENCY_CODES:
            continue
        if _MINOR_UNITS_PATTERN.fullmatch(raw_units) is None:
            raise CurrencyTableError(
                f"line {line_number}: {code!r} needs integer minor units, got {raw_units!r}"
            )
        minor_units[code] = int(raw_units)
    return CurrencyTable.from_mapping(minor_units)
