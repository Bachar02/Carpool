# ADR-0006 — Cost-sharing, comparison and presentation semantics

**Status:** Proposed. Product-owner decisions of 2026-12-03 are recorded below; the engineering decisions listed in calculation-spec §13 await product-owner decision.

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

## Engineering decisions under this ADR (pending product-owner decision, calculation-spec §13)

- Uncertainty bands by consumption basis: measured ±10 %, official rating −10 %/+20 %, estimate ±20 %.
- Typical-consumption plausibility bounds, passenger cap of 8, stale-price threshold of 31 days, monetary upper bounds.
- The comparison uses the **presented** (rounded) range, so the label always matches the displayed numbers (review Q-07 trade-off).
- `difference_from_point` is **detail-only** and never the headline (review Q-08).
- `advertised_total_all_passengers` was **removed** because it invited a "profit" reading (review Q-09).
- `contribution_by_passenger_count` (1–8) shows how occupancy affects the contribution without client recomputation (PRODUCT_BRIEF §15.3, review Q-10).
- A missing price date is disclosed (`energy_price_date_unknown`) without a confidence cap.

## Consequences

- Results are explainable and reproducible from the response alone.
- Range width depends on input quality. Users see a range widen when they only have a rough estimate, which is intended.
- The bands are not yet validated empirically. They must be revisited when real trip data exists (an M5/Phase 2 input).
