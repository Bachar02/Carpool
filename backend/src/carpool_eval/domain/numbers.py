"""Exact decimal parsing and output formatting (calculation-spec §3, §9).

Every input decimal string converts to an exact ``Fraction``. Every output string is produced
from an exact value with integer arithmetic only: no ``float`` and no ``Decimal`` operation
that could round before the final step. Rounding modes:

* half away from zero (``round_half_away``), used for detail values and presented points;
* floor and ceiling to a power-of-ten step, used for presented range bounds.

A value whose magnitude rounds to zero is always written without a sign (never ``-0``).
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Final

from carpool_eval.domain.errors import InvalidDecimalError

# calculation-spec §3.5: ≤ 12 integer digits, ≤ 6 decimals, no sign, no exponent, "." only.
# Matched with ``fullmatch`` so no trailing newline or whitespace is accepted.
DECIMAL_PATTERN: Final = re.compile(r"(0|[1-9][0-9]{0,11})(?:\.([0-9]{1,6}))?")


def is_decimal_string(text: str) -> bool:
    """True when ``text`` fully matches the contract decimal pattern."""
    return DECIMAL_PATTERN.fullmatch(text) is not None


def parse_decimal(text: str) -> Fraction:
    """Convert a contract decimal string to an exact rational.

    Raises ``InvalidDecimalError`` when the whole string does not match §3.5.
    """
    match = DECIMAL_PATTERN.fullmatch(text)
    if match is None:
        raise InvalidDecimalError("value is not a contract decimal string")
    integer_digits, fraction_digits = match.group(1), match.group(2) or ""
    return Fraction(int(integer_digits + fraction_digits), 10 ** len(fraction_digits))


def significant_decimal_places(text: str) -> int:
    """Number of decimal places after removing trailing zeros (calculation-spec §5.1).

    ``"1000.00"`` has 0 significant decimal places; ``"15.005"`` has 3.
    """
    match = DECIMAL_PATTERN.fullmatch(text)
    if match is None:
        raise InvalidDecimalError("value is not a contract decimal string")
    return len((match.group(2) or "").rstrip("0"))


# ---------------------------------------------------------------- exact integer rounding


def floor_fraction(value: Fraction) -> int:
    """Largest integer ≤ value (exact)."""
    return value.numerator // value.denominator


def ceil_fraction(value: Fraction) -> int:
    """Smallest integer ≥ value (exact)."""
    return -((-value.numerator) // value.denominator)


def round_half_away(value: Fraction) -> int:
    """Nearest integer; ties go away from zero (calculation-spec §9)."""
    magnitude = floor_fraction(abs(value) + Fraction(1, 2))
    return -magnitude if value < 0 else magnitude


def scale(value: Fraction, places: int) -> Fraction:
    """``value × 10^places`` for any integer ``places`` (exact)."""
    return value * Fraction(10) ** places


# ---------------------------------------------------------------- formatting


def format_scaled_integer(units: int, places: int) -> str:
    """Write ``units × 10^(−places)`` with exactly ``places`` decimals (``places ≥ 0``).

    Zero is written unsigned. Plain notation only: no exponent, no leading ``+``.
    """
    if places < 0:
        raise ValueError("places must be non-negative")
    sign = "-" if units < 0 else ""
    digits = str(abs(units))
    if places == 0:
        return sign + digits
    digits = digits.rjust(places + 1, "0")
    return f"{sign}{digits[:-places]}.{digits[-places:]}"


def format_fixed(value: Fraction, places: int) -> str:
    """Round ``value`` half away from zero to ``places`` decimals and format it exactly."""
    return format_scaled_integer(round_half_away(scale(value, places)), places)


def format_floor(value: Fraction, places: int) -> str:
    """Round ``value`` down (toward −∞) to ``places`` decimals and format it exactly."""
    return format_scaled_integer(floor_fraction(scale(value, places)), places)


def format_ceil(value: Fraction, places: int) -> str:
    """Round ``value`` up (toward +∞) to ``places`` decimals and format it exactly."""
    return format_scaled_integer(ceil_fraction(scale(value, places)), places)


def format_integer(value: int) -> str:
    """Plain integer string, e.g. counts, divisors and percentages."""
    return str(value)


def decade_exponent(value: Fraction) -> int:
    """The integer ``e`` with ``10^e ≤ value < 10^(e+1)`` for ``value > 0`` (exact; no log10)."""
    if value <= 0:
        raise ValueError("decade_exponent requires a positive value")
    exponent = len(str(floor_fraction(value))) - 1 if value >= 1 else -1
    # For value < 1 walk down; for value ≥ 1 the digit count is already exact.
    while scale(Fraction(1), exponent) > value:
        exponent -= 1
    return exponent
