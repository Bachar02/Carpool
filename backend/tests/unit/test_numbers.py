from __future__ import annotations

from fractions import Fraction

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from carpool_eval.domain.errors import InvalidDecimalError
from carpool_eval.domain.numbers import (
    ceil_fraction,
    decade_exponent,
    floor_fraction,
    format_ceil,
    format_fixed,
    format_floor,
    format_integer,
    format_scaled_integer,
    is_decimal_string,
    parse_decimal,
    round_half_away,
    scale,
    significant_decimal_places,
)
from tests.unit.strategies import decimal_strings, non_negative_fractions, signed_fractions


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("0", Fraction(0)),
        ("350", Fraction(350)),
        ("6.5", Fraction(13, 2)),
        ("1.899", Fraction(1899, 1000)),
        ("0.000001", Fraction(1, 10**6)),
        ("999999999999.999999", Fraction(999999999999999999, 10**6)),
        ("1000.00", Fraction(1000)),
    ],
)
def test_parse_decimal_is_exact(text: str, value: Fraction) -> None:
    assert parse_decimal(text) == value
    assert is_decimal_string(text)


@pytest.mark.parametrize(
    "text",
    ["", "350\n", " 350", "-5", "+5", "1e3", "01", "1.", ".1", "1.1234567", "1234567890123", "١"],
)
def test_parse_decimal_rejects_non_contract_strings(text: str) -> None:
    assert not is_decimal_string(text)
    with pytest.raises(InvalidDecimalError):
        parse_decimal(text)
    with pytest.raises(InvalidDecimalError):
        significant_decimal_places(text)


@pytest.mark.parametrize(
    ("text", "places"), [("1000", 0), ("1000.00", 0), ("15.005", 3), ("15.50", 1), ("0.000100", 4)]
)
def test_significant_decimal_places_ignores_trailing_zeros(text: str, places: int) -> None:
    assert significant_decimal_places(text) == places


@given(decimal_strings())
def test_parse_round_trips_through_formatting(text: str) -> None:
    value = parse_decimal(text)
    places = len(text.split(".")[1]) if "." in text else 0
    assert format_fixed(value, places) == text


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Fraction(5, 2), 3),
        (Fraction(-5, 2), -3),
        (Fraction(3, 2), 2),
        (Fraction(-3, 2), -2),
        (Fraction(49, 100), 0),
        (Fraction(-49, 100), 0),
        (Fraction(0), 0),
    ],
)
def test_round_half_away_from_zero(value: Fraction, expected: int) -> None:
    assert round_half_away(value) == expected


@given(signed_fractions)
def test_floor_and_ceil_bracket_the_value(value: Fraction) -> None:
    assert floor_fraction(value) <= value <= ceil_fraction(value)
    assert ceil_fraction(value) - floor_fraction(value) in {0, 1}
    assert abs(round_half_away(value) - value) <= Fraction(1, 2)


@pytest.mark.parametrize(
    ("value", "places", "text"),
    [
        (Fraction(-1, 1000), 2, "0.00"),  # never -0
        (Fraction(-5, 1000), 2, "-0.01"),  # half away from zero
        (Fraction(5, 1000), 2, "0.01"),
        (Fraction(4095, 100), 2, "40.95"),
        (Fraction(630), 0, "630"),
        (Fraction(1781, 1000), 3, "1.781"),
        (Fraction(410000000000), 2, "410000000000.00"),
        (Fraction(1, 3), 6, "0.333333"),
        (Fraction(2, 3), 6, "0.666667"),
    ],
)
def test_format_fixed(value: Fraction, places: int, text: str) -> None:
    assert format_fixed(value, places) == text


@given(signed_fractions, st.integers(min_value=0, max_value=6))
def test_formatted_strings_are_plain_and_never_negative_zero(value: Fraction, places: int) -> None:
    for text in (
        format_fixed(value, places),
        format_floor(value, places),
        format_ceil(value, places),
    ):
        assert "e" not in text.lower()
        assert not text.startswith("+")
        if Fraction(text) == 0:
            assert not text.startswith("-")
        decimals = text.split(".")[1] if "." in text else ""
        assert len(decimals) == places


@given(non_negative_fractions, st.integers(min_value=0, max_value=6))
def test_floor_and_ceil_formatting_bracket_value(value: Fraction, places: int) -> None:
    # Fraction(), not parse_decimal: results may exceed the 12-digit *input* syntax.
    assert Fraction(format_floor(value, places)) <= value <= Fraction(format_ceil(value, places))


def test_format_scaled_integer_rejects_negative_places() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        format_scaled_integer(1, -1)
    assert format_scaled_integer(-7, 3) == "-0.007"
    assert format_scaled_integer(0, 2) == "0.00"
    assert format_integer(42) == "42"


@pytest.mark.parametrize(
    ("value", "exponent"),
    [
        (Fraction(1), 0),
        (Fraction(9), 0),
        (Fraction(10), 1),
        (Fraction(99999, 10000), 0),
        (Fraction(1, 10), -1),
        (Fraction(99, 1000), -2),
        (Fraction(1, 10**6), -6),
        (Fraction(490000000000), 11),
    ],
)
def test_decade_exponent_exact_at_edges(value: Fraction, exponent: int) -> None:
    assert decade_exponent(value) == exponent


@given(
    st.fractions(min_value=Fraction(1, 10**9), max_value=Fraction(10**13)).filter(lambda v: v > 0)
)
@example(Fraction(10))
@example(Fraction(1, 10))
def test_decade_exponent_property(value: Fraction) -> None:
    e = decade_exponent(value)
    assert scale(Fraction(1), e) <= value < scale(Fraction(1), e + 1)


def test_decade_exponent_rejects_non_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        decade_exponent(Fraction(0))
