"""Hypothesis strategies for domain unit tests (Agent 3). Agent 5 keeps separate, independent
strategies in ``tests/verification``."""

from __future__ import annotations

from fractions import Fraction

from hypothesis import strategies as st

from carpool_eval.domain.numbers import format_scaled_integer


@st.composite
def decimal_strings(draw: st.DrawFn, max_integer_digits: int = 12) -> str:
    """Contract decimal strings (§3.5), including trailing zeros."""
    integer = draw(st.integers(min_value=0, max_value=10**max_integer_digits - 1))
    places = draw(st.integers(min_value=0, max_value=6))
    if places == 0:
        return str(integer)
    fraction = draw(st.integers(min_value=0, max_value=10**places - 1))
    return f"{integer}.{str(fraction).rjust(places, '0')}"


positive_fractions = st.fractions(min_value=Fraction(1, 10**6), max_value=Fraction(10**12)).filter(
    lambda f: f > 0
)
non_negative_fractions = st.fractions(min_value=0, max_value=Fraction(10**12))
signed_fractions = st.fractions(min_value=Fraction(-(10**12)), max_value=Fraction(10**12))
money_strings = st.integers(min_value=0, max_value=10**15).map(
    lambda n: format_scaled_integer(n, 2)
)
