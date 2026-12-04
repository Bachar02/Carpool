"""Domain exceptions.

These signal violated invariants. User-facing validation problems are reported as
``ValidationIssue`` values (``domain/validation.py``), never as exceptions; an exception
escaping the domain during an evaluation is a programming error and becomes HTTP 500.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base class for domain invariant violations."""


class InvalidDecimalError(DomainError, ValueError):
    """A string is not a contract decimal (calculation-spec §3.5)."""


class CurrencyMismatchError(DomainError):
    """Arithmetic or comparison was attempted on money in different currencies."""


class UnitIncompatibleError(DomainError):
    """A unit does not belong to the energy carrier it was used with (§4.4)."""


class UnknownCurrencyError(DomainError, KeyError):
    """A currency code is not in the injected supported-currency table (§5.5)."""


class CurrencyTableError(DomainError):
    """The currency table data is malformed (raised at startup)."""


class InvalidInputError(DomainError):
    """An evaluation input violates a domain invariant that validation should have caught."""
