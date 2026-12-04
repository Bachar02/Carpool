"""Money value object (ADR-0003 §7): an exact amount with an explicit ISO 4217 currency.

Arithmetic between different currencies raises ``CurrencyMismatchError``;
there is no currency conversion in v1.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from carpool_eval.domain.errors import CurrencyMismatchError


@dataclass(frozen=True, slots=True)
class Money:
    amount: Fraction
    currency: str

    @classmethod
    def zero(cls, currency: str) -> Money:
        return cls(Fraction(0), currency)

    def _require_same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise CurrencyMismatchError(
                f"cannot combine {self.currency} with {other.currency} (no currency conversion)"
            )

    def __add__(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(self.amount - other.amount, self.currency)

    def times(self, factor: Fraction | int) -> Money:
        return Money(self.amount * factor, self.currency)

    def divided_by(self, divisor: Fraction | int) -> Money:
        if divisor == 0:
            raise ZeroDivisionError("money divided by zero")
        return Money(self.amount / divisor, self.currency)


def sum_money(items: list[Money], currency: str) -> Money:
    """Sum in ``currency``; every item must share it. An empty list sums to zero."""
    total = Money.zero(currency)
    for item in items:
        total = total + item
    return total
