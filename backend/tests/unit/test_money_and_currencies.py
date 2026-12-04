from __future__ import annotations

from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from carpool_eval.domain.currency_table import (
    EXCLUDED_CURRENCY_CODES,
    CurrencyTable,
    parse_currency_table,
)
from carpool_eval.domain.errors import (
    CurrencyMismatchError,
    CurrencyTableError,
    UnknownCurrencyError,
)
from carpool_eval.domain.money import Money, sum_money
from tests.unit.strategies import non_negative_fractions

currencies = st.sampled_from(["EUR", "USD", "JPY", "KWD"])


@given(non_negative_fractions, non_negative_fractions, currencies, currencies)
def test_mixed_currency_arithmetic_always_raises(
    a: Fraction, b: Fraction, c1: str, c2: str
) -> None:
    left, right = Money(a, c1), Money(b, c2)
    if c1 == c2:
        assert (left + right).amount == a + b
        assert (left - right).amount == a - b
    else:
        with pytest.raises(CurrencyMismatchError):
            _ = left + right
        with pytest.raises(CurrencyMismatchError):
            _ = left - right
        with pytest.raises(CurrencyMismatchError):
            sum_money([left, right], c1)


def test_money_scalars_and_zero() -> None:
    m = Money(Fraction(10), "EUR")
    assert m.times(Fraction(1, 2)) == Money(Fraction(5), "EUR")
    assert m.divided_by(3).amount == Fraction(10, 3)
    assert sum_money([], "JPY") == Money.zero("JPY")
    with pytest.raises(ZeroDivisionError):
        m.divided_by(0)


SAMPLE = """code,minor_units,numeric_code,name
EUR,2,978,Euro
JPY,0,392,Yen
KWD,3,414,Kuwaiti Dinar
XAU,N.A.,959,Gold
CLF,4,990,Unidad de Fomento
XXX,N.A.,999,No currency
"""


def test_parse_currency_table_applies_exclusions() -> None:
    table = parse_currency_table(SAMPLE)
    assert list(table) == ["EUR", "JPY", "KWD"]
    assert len(table) == 3
    assert table.minor_units("KWD") == 3
    assert "XAU" not in table
    assert "CLF" not in table
    with pytest.raises(UnknownCurrencyError):
        table.minor_units("XXX")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("code,name\nEUR,Euro\n", "columns"),
        ("", "columns"),
        ("code,minor_units\nEUR,2\nEUR,2\n", "duplicate"),
        ("code,minor_units\nXAU,N.A.\nXAU,N.A.\n", "duplicate"),
        ("code,minor_units\nEUR,N.A.\n", "integer minor units"),
        ("code,minor_units\nEUR,²\n", "integer minor units"),
        ("code,minor_units\nEUR,4\n", "outside"),
        ("code,minor_units\neur,2\n", "invalid currency code"),
        ("code,minor_units\nXAU,N.A.\n", "empty"),
    ],
)
def test_parse_currency_table_rejects_bad_data(text: str, message: str) -> None:
    with pytest.raises(CurrencyTableError, match=message):
        parse_currency_table(text)


def test_from_mapping_skips_excluded_codes() -> None:
    table = CurrencyTable.from_mapping({"USD": 2, "XTS": 2})
    assert list(table) == ["USD"]
    assert len(EXCLUDED_CURRENCY_CODES) == 22
