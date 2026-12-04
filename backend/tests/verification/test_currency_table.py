"""Cross-check of Agent 4's ISO 4217 table against the spec and the test currency data.

Reads ``backend/data/iso4217.csv`` directly (no application code). The served table is
compared with this independent derivation in ``test_differential_api``.
"""

from __future__ import annotations

from collections import Counter

from tests.verification.fixture_data import (
    EXCLUDED_CURRENCIES,
    FIXTURE_MINOR_UNITS,
    iso4217_rows,
    reference_fixture,
    supported_minor_units,
)


def test_raw_table_shape_matches_its_provenance_record() -> None:
    # docs/data/currency-source.md: 178 distinct codes in the raw List One extract.
    codes = [code for code, _ in iso4217_rows()]
    assert len(codes) == 178
    assert len(set(codes)) == len(codes)
    assert all(len(code) == 3 and code.isascii() and code.isupper() for code in codes)


def test_every_spec_exclusion_exists_in_the_source() -> None:
    # A typo in the §5.5 list would silently exclude nothing.
    codes = {code for code, _ in iso4217_rows()}
    assert codes >= EXCLUDED_CURRENCIES


def test_rows_without_numeric_minor_units_are_all_excluded() -> None:
    non_numeric = {code for code, minor in iso4217_rows() if not minor.isdigit()}
    assert non_numeric
    assert non_numeric <= EXCLUDED_CURRENCIES


def test_supported_table_counts_match_provenance_record() -> None:
    table = supported_minor_units()
    assert len(table) == 156
    assert Counter(table.values()) == {0: 16, 2: 133, 3: 7}
    assert not set(table) & EXCLUDED_CURRENCIES


def test_fixture_minor_units_agree_with_iso_table() -> None:
    table = supported_minor_units()
    for code, minor in FIXTURE_MINOR_UNITS.items():
        assert table.get(code) == minor, code


def test_reference_fixture_subset_is_in_the_supported_table() -> None:
    table = supported_minor_units()
    for entry in reference_fixture()["expected_currencies_subset"]:
        assert table.get(entry["code"]) == entry["minor_units"], entry["code"]


def test_xad_fund_unit_is_currently_supported() -> None:
    # Pins the state described in finding Q-58: XAD (Arab Accounting Dinar, IsFund) is not in
    # the §5.5 exclusion list, so it is accepted. Update together with the spec decision.
    assert supported_minor_units().get("XAD") == 2
