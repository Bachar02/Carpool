# ADR-0003 — Explicit units, money and decimal precision

**Status:** Proposed. Direction approved by the product owner on 2026-12-03; this text awaits final M0 approval.

## Context

Users worldwide use different distance, consumption and price units, and different currencies with different decimal places. Silent conversion or float rounding would undermine trust (CLAUDE.md §4, §6).

## Decision

1. **Quantities are value objects** carrying their unit (`{value, unit}`). **Money is a value object** carrying an ISO 4217 code (`{amount, currency}`). There are no bare numbers in domain signatures.
2. **Exact rational arithmetic** in the domain (Python `fractions.Fraction`). Input decimal strings and conversion constants convert exactly, so no intermediate value is rounded. Rounding happens only when output strings are produced, using exact floor/ceil/half-away-from-zero (calculation-spec §3, §9). Binary floats are forbidden.
   - *Revised after Agent 5 review Q-01:* the first draft specified 28-digit `Decimal`. Divisions by 3 or by 1.609344 don't terminate, and the resulting last-digit errors changed headline ranges and comparison labels on ordinary inputs (fixtures E17–E19).
3. **JSON decimals are strings** in plain notation, matched against the full string. Floats are rejected at the boundary.
4. **One units module** owns all conversions, using exact constants (mile, US gallon, imperial gallon). No other module converts units.
5. **Canonical internal units:** km, L/100 km, kWh/100 km, L, kWh. Results are also reported in the user's own price unit so the client never converts.
6. **No ambiguous units:** `mpg_us` and `mpg_imp` are distinct, and plain "mpg" does not exist.
7. **Currency arithmetic requires equal currencies.** Mixing raises a domain error. No FX conversion in the MVP (product owner, 2026-12-03).
8. **The currency minor-unit table is versioned data** (ISO 4217 source, retrieval date recorded; exclusions in calculation-spec §5.5). It is loaded at startup by the composition root and injected into the domain, which does no I/O. The supported list is exposed via `GET /v1/reference`.
9. **Display preferences** (locale, number format, preferred unit system) are client concerns. The backend never formats for a locale.

## Consequences

- Every conversion is traceable and testable. Property tests cover round-trips and linearity.
- Some UI conveniences (showing km to a miles user) require a backend-provided value, not client conversion. The contract returns values in input units for this reason.
- The ISO 4217 table needs occasional updates. Agent 4 owns its data provenance.

## Alternatives considered

- *A units library (e.g. Pint):* broad, but float-centric by default and heavier than the dozen conversions needed. Rejected for v1.
- *Integer minor units for money:* works for totals, but energy prices have sub-minor precision (e.g. 1.899 EUR/L).
- *28-digit `Decimal` throughout:* rejected after review Q-01 (see Decision 2). `Fraction` is in the standard library, exact, and fast enough for a dozen operations per request.
