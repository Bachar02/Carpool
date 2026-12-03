# ADR-0006 — Cost-sharing, comparison and presentation semantics

**Status:** Proposed. All pricing-semantics decisions below were made by the product owner on 2026-12-03. Acceptance awaits only the numerical limits (calculation-spec §5.6) and the occupancy definition (calculation-spec §13.2).

## Context

User-facing pricing semantics belong to the product owner (CLAUDE.md §10). The product must explain without accusing (CLAUDE.md §6, PRODUCT_BRIEF §8).

## Decision (product owner, 2026-12-03)

1. **Default sharing:** equal split among all occupants **including the driver** (`equal_including_driver`). `equal_passengers_only` is available as an explicit alternative. The method is a required API field; the API never applies it implicitly.
2. **Comparison target:** the advertised **per-passenger** price is compared with the **suggested per-passenger contribution**.
3. **Tolls and other expenses** are included only when supplied with a stated source (user-entered in M1; provider data from M2 only where reliable). They are never estimated or invented. When no toll is supplied, the result says so.
4. **No currency conversion** in the MVP. Mismatched currencies yield `not_comparable` (advertised) or a validation error (summed expenses).
5. **Ranges, not exact figures:** headline values are ranges rounded outward to a step of one tenth of the leading power of ten (about two significant figures; calculation-spec §9.2). Detail values are available for transparency.
6. **Distinct concepts:** energy cost, additional trip expenses, trip expenses and suggested contribution are separate fields. Vehicle operating cost is not computed and is always disclosed as excluded.
7. **Neutral language:** positions are `below_range` / `within_range` / `above_range`. No client may present a higher advertised price as evidence of dishonest or unfair behaviour (calculation-spec §10.3).

## Further decisions (product owner, 2026-12-03; calculation-spec §13.1)

8. **Uncertainty bands:** measured ±10 %, official rating −10 %/+20 %, rough estimate ±20 %.
9. **Stale price:** more than 31 days old.
10. **Comparison against the displayed, rounded range**, so the label always matches the numbers shown. The magnitude-dependent tolerance is accepted (review Q-07, risk R-13).
11. **`difference_from_point` is detail-only**, never the headline.
12. **`advertised_total_all_passengers` is removed permanently.**
13. **A missing price date** is disclosed (`energy_price_date_unknown`) and does not reduce confidence.
14. **A contribution-by-occupancy table** is kept, with occupants explicitly including the driver.
15. **"Most influential factors"** is satisfied in the MVP by the cost breakdown plus confidence factors.

## Pending product-owner approval

- Numerical limits L1–L10 and L12–L15 (calculation-spec §5.6).
- Occupancy definition: maximum 8 occupants including the driver vs 8 passengers plus the driver (calculation-spec §13.2).

## Consequences

- Results are explainable and reproducible from the response alone.
- Range width depends on input quality. Users see a range widen when they only have a rough estimate, which is intended.
- The bands are not yet validated empirically. They must be revisited when real trip data exists (an M5/Phase 2 input).
