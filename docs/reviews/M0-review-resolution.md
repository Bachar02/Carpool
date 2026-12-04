# M0 Review Resolution

**Author:** Agent 1 (Technical Lead) · **Date:** 2026-12-03 · **Responds to:** [M0-quality-review.md](M0-quality-review.md) (Agent 5)

Status per finding: **Fixed** (changed in the M0 documents), **PO decision** (options and a recommendation in calculation-spec §13), **Rejected** (with reason), or **Deferred** (with milestone).

| ID | Sev. | Status | Resolution |
|---|---|---|---|
| Q-01 | Critical | **Fixed** | Normative arithmetic is now exact rationals (`fractions.Fraction`), with rounding only at output (calculation-spec §3, ADR-0003, risk R-12). Boundary fixtures E17 (energy low exactly 8), E18 (high exactly 10 → step 1) and E19 (high exactly 7.5 → advertised 7.55 `above_range`) added. |
| Q-02 | High | **Fixed** | String formats defined: presented values use exactly `max(0, −log10(step))` dp; detail money uses minor units; quantities 2 dp; canonical price 6 dp; integers plain; half away from zero; no `-0` (spec §3.6, §9). |
| Q-03 | High | **Fixed** | The contract now types every assumption, limitation and warning code with its params (`oneOf`); unknown codes and missing params are rejected. The nine `formula_id`s are defined, with params and fixed order (spec §6), and typed in the contract (`prefixItems`). The typical-range warning reports bounds in the user's input unit. Fixtures carry full responses, including steps and params. |
| Q-04 | Medium | **Fixed** | Upper bounds added: energy price ≤ 10 000 000, each expense and the advertised price ≤ 1 000 000 000 (spec §5.1, `ReferenceData.bounds`). Fixture E20 (all maxima) validates against the output pattern. |
| Q-05 | Medium | **Fixed** | Half away from zero; a zero magnitude is written unsigned. `SignedDecimalString` forbids `-0`. Fixture E21. |
| Q-06 | Medium | **Fixed** / **PO decision** | `evaluation_date` = UTC date of `evaluated_at`; `age_days` in whole days; stale iff > 31; future iff > +1 day. A missing date discloses `energy_price_date_unknown` (whether to also cap confidence is §13 item 5). `retrieved_at` freshness is deferred to M2. Fixtures E10, E11, E12, X14. |
| Q-07 | Medium | **PO decision** | Trade-off documented (spec §9.2, §13 item 2; risk R-13). Recommendation: keep comparing against the presented range so the label always matches the displayed numbers. |
| Q-08 | Medium | **Fixed** (PO to confirm) | `difference_from_point` is classified as detail-only; it must not be the headline (spec §10.2; §13 item 3). |
| Q-09 | Medium | **Fixed** (PO to confirm) | `advertised_total_all_passengers` and its assumption code were removed (spec §10.2; §13 item 4). |
| Q-10 | Medium | **Fixed** / **PO decision** | Added `estimate.contribution_by_passenger_count` (1–8, backend-computed) for PRODUCT_BRIEF §15.3. "Most influential factors" is left to §13 item 7. *Superseded by D12: now `contribution_by_occupant_count`, 2–8 including the driver.* |
| Q-11 | Medium | **Fixed** | The property is restated as exact in `Fraction`. Added oracle-vs-domain comparison on boundary inputs (testing doc §2). |
| Q-12 | Medium | **Fixed** | Three validation phases, one error per pointer, all errors reported, order not significant; cross-field checks only run when phases 1–2 are clean. Unit-mismatch pointer defined (spec §5.4). Fixtures X01–X16 cover every error code. |
| Q-13 | Medium | **Fixed** | Strict mode and full-string matching are required (ADR-0004 §8). Fixtures X02 (`"350\n"`) and X12 (`2.0`, a number for a decimal). The contract also rejects booleans and whitespace. |
| Q-14 | Medium | **Fixed** | Added fixtures for below_range, stale/not-stale/tomorrow, outside typical range, zero price, KWD, gal_imp, km_per_kwh, mi_per_kwh, LPG, provider source (mock), multiple expenses, advertised on a bound, boundaries, maximum inputs, negative zero and trailing zeros. Factor order is defined (base first, then caps). Total: 21 × 200, 17 × 422. |
| Q-15 | Medium | **Fixed** | New ADR-0007 security baseline: same-origin with no CORS, Vite dev proxy, HTTPS/HSTS, security headers, streaming body limit, timeouts, rate limiting before any public deployment, pip-audit/npm audit/secret scan in gates. |
| Q-16 | Medium | **Fixed** | ADR-0005: default access log disabled (with a test), POST for any lookup carrying place names, local storage limited to preferences, form state in session storage, place names never persisted. |
| Q-17 | Medium | **Rejected (no change needed)** | The reviewer worked from the session-start snapshot. On 2026-12-03 the product owner explicitly instructed: "Claude may execute Git operations and create commits… pushing requires my approval… resolve the contradictory Git rules in all project documents." Before the review, the appendix was merged into CLAUDE.md §20, which is now the single authoritative Git section, and AGENT_TEAM §14.10 refers to it. The `AGENT_TEAM.md` edit was made under that instruction. |
| Q-18 | Low | **Fixed** | `ReferenceData` now exposes consumption hard/typical bounds per input unit, bands per basis, the stale threshold and monetary bounds. |
| Q-19 | Low | **Fixed** | The currency table is loaded by the composition root and injected. The exclusion list is defined (spec §5.5; X07 for `XXX`). |
| Q-20 | Low | **Fixed** | Single accountable owner per path. The calculation spec belongs to Agent 3 from M1 (matching AGENT_TEAM §5), `docs/engineering/` to Agent 5, and `e2e/` to Agent 5; collaborators are listed separately. |
| Q-21 | Low | **Fixed** | `calculation.distance` is `{value, unit: km}`. The 6-dp canonical price rule is in spec §9.1. |
| Q-22 | Low | **Fixed** (partly) | `Comparison` uses exclusive `oneOf` branches; `factors` has `minItems: 1` and is unique; `Source` forbids provider fields for user input; 404/405 codes added; `/v1/reference` has 429; version is `1.0.0`. The rule "PresentedRange.currency equals the result currency" can't be expressed in JSON Schema, so it is stated in the description and checked by contract tests. |
| Q-23 | Low | **Fixed** | Trailing zeros beyond minor units are accepted ("significant decimal places", fixture E22). Distance detail stays at 2 dp, labelled as a calculation detail. |
| Q-24 | Low | **Fixed** / **Deferred** | UI guidance to keep fuel out of expenses (spec §10.3). Toll de-duplication is assigned to M2 (overview §6). The PHEV notice is frontend copy (M3, Agent 2). |
| Q-25 | Low | **Fixed** | Request ids are generated server-side (ADR-0005, ADR-0007). No public deployment before rate limiting (risk R-07). |
| Q-26 | Info | **Fixed** | Copy rule for zero estimates added (spec §10.3). |
| Q-27 | Info | **Fixed** | ADR statuses changed to *Proposed* pending final M0 approval. Product-owner decisions are recorded separately from engineering sub-decisions (ADR-0006). |

## Verification performed by Agent 1 after the changes

Run locally with Python 3.9 scratch scripts. No network, no installs.

- Fixtures regenerated with exact `Fraction` arithmetic: 21 successful and 17 validation fixtures.
- Contract: 52 distinct `$ref`s, all resolved; 46 component schemas are valid Draft 2020-12.
- All 21 full expected responses validate against `EvaluationResult`, and all 17 validation fixtures against `Problem`. The 9 validation fixtures meant to fail the schema do fail it, and the 8 that rely on server-side rules pass it.
- 16 negative checks are rejected by the contract: `-0.00`, conflicting comparison fields, unknown codes, missing params, empty factors, wrong step order, bare distance, exponent notation, the removed field, 7 scenarios, trailing newline, leading space, provider fields on a user source, boolean `passenger_count`. The checks use ECMA-262 `$` semantics.
- Not run:
  - OpenAPI document-level validation (no validator installed; an npm download was not permitted).
  - Pydantic v2 strict-mode behaviour (to be verified in M1).

Agent 5's round-2 re-verification is appended to [M0-quality-review.md](M0-quality-review.md): 21/21 and 17/17 fixtures reproduced, and no Critical or High findings remain.

## Round 2 findings

| ID | Sev. | Status | Resolution |
|---|---|---|---|
| Q-28 | Medium | **Fixed** | Bounds shown in input units (warning params, `ReferenceData`) are rounded **inward** (min up, max down) (spec §5.2, contract). The generator was updated; no fixture changed, because none has an inverse-unit warning. |
| Q-29 | Medium | **Fixed** | Precedence rules added (spec §5.4): dependent checks are skipped when their dependency has an error; `passenger_count` (now `occupant_count`, D12) type is phase 1 and its range phase 2; invalid dates and `null` give `invalid_type`; provider fields on a user source give `unknown_field`; items aren't validated after `too_many_items`. Agent 1, who owns `contracts/fixtures/`, adds fixtures for these cases as an M1 entry criterion, and Agent 5 verifies them (corrected per Q-38). |
| Q-30 | Medium | **Fixed** | `evaluated_at` is RFC 3339 UTC with `Z` and whole seconds (spec §11.1), enforced by a contract pattern. |
| Q-31 | Low | **Fixed** | The §8 band formula is written out line by line; ADR-0006 wording aligned with spec §9.2. |
| Q-32 | Low | **Fixed (documented)** | Spec §8: scenario bounds can be non-monotone because each is rounded independently; points are monotone. |
| Q-33 | Low | **Fixed** | `IntegerString` is non-negative. Rules the schema can't express are listed as mandatory contract-test assertions (testing doc §2). |
| Q-34 | Low | **Deferred (M1)** | Remaining fixture gaps (two caps together, omitted `additional_expenses`, a UTC-midnight timestamp, a successful ferry/other expense) will be added at the start of M1 through the contract-change process. |
| Q-35 | Info | **Accepted** | Already documented as a server-only strict-mode rule (fixture X12). |
| Q-36 | Info | **Fixed** | ADR-0005: place names are excluded from saved form state, including session storage. |

Post-fix check by Agent 1: fixtures regenerated byte-identical (md5); contract re-validated (52 refs, 46 schemas, 38 fixtures, 16 negative checks, 0 failures).

## Round 3 findings

| ID | Sev. | Status | Resolution |
|---|---|---|---|
| Q-37 | Medium | **Fixed** (round 4) | Fixtures E23 (inward-rounded mpg_us warning) and R01 (`GET /v1/reference`) added and verified by Agent 5. |
| Q-38 | Low | **Fixed** | The resolution doc now matches the plan: Agent 1 adds the Q-29 fixtures before M1. |
| Q-39 | Low | **Fixed** | M1 plan §6 includes `npm audit`, the secret scan, the OpenAPI validator and `coverage.py` (with an ADR-0002 addendum due at M1 start). "Byte for byte" changed to "exact JSON equality". |
| Q-40 | Low | **Fixed** | `numbers.py`, `limits.py` and `validation.py` added to the overview. One limits module; L13 and L15 enforced at the API layer (M1 plan §4 step 8). |
| Q-41 | Low | **Fixed** | Bounds expressed in input units use exactly 2 dp (spec §5.6, contract description). |
| Q-42 | Info | **Accepted** | The 16 KiB body cap is the effective bound on `retrieved_at`. |
| §13.2 | — | **Decided** | The product owner chose option C on 2026-12-03 (spec D12). |

## Product-owner decisions and round 4 (2026-12-03)

The product owner approved L1–L15 with two refinements and chose occupancy option C. These became spec decisions D10 (zero distance rejected), D11 (low official rating: warning, no cap) and D12 (`occupant_count` 2–8 including the driver). Agent 1 updated the contract, spec, ADR-0006, fixtures and docs; Agent 5 re-verified them independently (round 4 in the quality review).

| ID | Sev. | Status | Resolution |
|---|---|---|---|
| Q-43 | Medium | **Fixed** | Cause: the generator shared one source object between distance, consumption and energy price, so X22's mutation reached all three. X22 now adds `provider_id` to the distance source only. The other 53 fixture files were regenerated byte-identical (md5). Agent 5 re-checked X22. |
| Q-44 | Medium | **Open: PO confirmation** (non-blocking) | Recorded in spec §13.2 item 2. L2 stays at 0.5 L/100 km until the product owner decides. |
| Q-45 | Medium | **Open: PO confirmation** (non-blocking) | Recorded in spec §13.2 item 3. D11 is applied as instructed: warning, no cap. |
| Q-46 | Low | **Fixed** | Spec §13.2 now lists the D11 scope as a non-blocking confirmation, consistent with the §5.2 note. |
| Q-47 | Low | **Fixed** | Added E30 (exactly 2 L/100 km official: no warning) and E31 (50.01 km/L official with a stale price: both warnings, level medium). Agent 5 verified them. |
| Q-48 | Low | **Fixed** | This document: Q-37 closed, Q-10/Q-29 marked as superseded by D12, §13.2 decided. |
| Q-49 | Info | **Accepted** | The fixture-replaying mock server (Agent 2, M1) treats X12's `3.0` as a server-only rule. |
| Q-50 | Info | **Accepted** | Rows-in-order and other non-schema rules are contract-test assertions (testing doc §2). The pre-1.0-release changes stay within contract and methodology 1.0.0, because nothing has been released or consumed; from the first M1 release, every change bumps the version. |

