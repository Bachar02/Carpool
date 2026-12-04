# M0 Quality, Reliability and Security Review

**Reviewer:** Agent 5 (Quality, Reliability & Security Engineer)
**Date:** 2026-12-03
**Status of reviewed material:** M0 drafts by Agent 1. No application code exists.

## Scope

- `docs/domain/calculation-spec.md` (methodology v1.0.0). This was the primary target.
- `contracts/openapi.yaml` (1.0.0-draft), `contracts/fixtures/README.md`, `contracts/fixtures/evaluations/e1`–`e8`.
- `docs/adr/0001`–`0006`, `docs/architecture/overview.md`, `docs/architecture/risk-register.md`, `docs/engineering/testing-and-integration.md`, `README.md`.
- These were checked against `CLAUDE.md`, `PRODUCT_BRIEF.md`, `AGENT_TEAM.md` and the product-owner decisions of 2026-12-03.

## Method (what was actually run)

All scripts were written by Agent 5 from the spec text alone. They live in the session scratchpad's `qa` folder, which is not durable; they should be moved to `backend/tests/verification/` in M1. No other scratchpad file and no implementation code was read or reused. Local Python 3.9.0 was used for the scratch checks only, with PyYAML 6.0.2 and jsonschema 4.17.3. No packages were installed, no network was used and no git commands were run.

| Script | What it does |
|---|---|
| `oracle.py` | Independent oracle. Exact `fractions.Fraction` arithmetic; `decimal` is used only to format final rounded values. Covers §4 conversions, §6 core, §7 divisor, §8 band, §9.1/§9.2 rounding, §10 comparison, §11 confidence and codes. |
| `verify_fixtures.py` | Recomputes every `expected` value of every fixture with the subset and set semantics of `contracts/fixtures/README.md`. 362 leaf values. |
| `verify_spec_examples.py` | Checks every number quoted in spec §15, the §4 constants against first principles (1 in = 2.54 cm, US gal = 231 in³) and the derived constants. 60 checks. |
| `decimal_divergence.py` | Emulates a spec-literal backend: `Decimal`, precision 28, `ROUND_HALF_EVEN`, values "unrounded", formula order of §6/§8. Compares its presented ranges with the exact oracle on 156 ordinary requests (468 ranges). |
| `edge_probes.py` | Probes P1–P11: comparison-label flip, negative zero, maximum valid inputs vs the output pattern, Decimal round-trip claim, decade-boundary steps, monotonicity, sub-minor-unit and KWD ranges, a 20 000-case random property test of the §9.2 guarantee, consumption validation boundaries, all-zero trip, and advertised price exactly on the presented bounds. |
| `contract_checks.py` | Parses `openapi.yaml` and resolves all `$ref`s (96 refs, 30 distinct). Meta-validates every component schema (draft 2020-12). Validates each fixture request, and a full oracle-built `EvaluationResult` per fixture, against the contract. Runs 23 negative or boundary request cases and 13 response-side checks, and cross-checks spec enums and codes against the contract. |

**Not verified (tooling unavailable locally):** Pydantic v2 behaviour, because Pydantic 1.10.9 is installed. Hypothesis is not installed, so the property test used a seeded `random` loop instead. OpenAPI document-level validation was not run because `openapi-spec-validator` is not installed; only the JSON Schema parts were checked.

## Calculation verification

### Fixtures (`contracts/fixtures/evaluations/`)

| Fixture | Checked | Result |
|---|---|---|
| E1 metric gasoline, within range | 53 leaf values: calculation detail, occupancy, 3 presented ranges incl. step, range basis, comparison, confidence, 3 code sets | **Match** |
| E2 US units, toll, passengers-only, above range | 53 | **Match** |
| E3 electric, JPY (0 dp) | 53 | **Match** |
| E4 zero distance + parking | 53 (incl. step fallback 0.01 / 0.1) | **Match** |
| E5 advertised currency mismatch | 49 | **Match** |
| E6 expense currency mismatch → 422 | status + pointer + code | **Match** |
| E7 imperial mpg, no advertised | 46 | **Match** |
| E8 km/L, four passengers | 53 | **Match** |

All 8 fixture requests are valid against `EvaluationRequest`. For E1–E5, E7 and E8, a full response assembled from oracle output validates against `EvaluationResult`. The E6 expected problem document validates against `Problem`.

Caveat: the oracle had to *infer* the string format of presented values. It uses decimal places equal to the step's exponent, giving "5.0", "0.00", "36". The spec does not define this (see Q-02).

### Spec §15 worked examples and constants

| Item | Result |
|---|---|
| 1 mi = 1.609344 km; 1 US gal = 3.785411784 L (= 231 in³, checked from 2.54 cm/in) | **Match (exact)** |
| 1 imp gal = 4.54609 L | Used as given; it is the legal definition and could not be derived from first principles here |
| `100 × 3.785411784 ÷ 1.609344` ≈ 235.2145833 (exact: 235.214583333…) | **Match** |
| `100 × 4.54609 ÷ 1.609344` ≈ 282.4809363 (exact: 282.480936331822…) | **Match** |
| E1 (7 quoted values + presented 12–17, point 14) | **Match** |
| E2 (15 quoted values incl. 354.05568 km, 7.8405 L/100 km, 27.7597 L, 7.3333 gal; presented 11–14, point 13) | **Match** |
| E3 (7 values; step 10; presented 280–380, point 320) | **Match** |
| E4 (5 values; steps 0.1 and 0.01; presented 2.5–2.5) | **Match** |
| E5 / E6 (narrative only) | **Match** (via fixtures) |
| E7 (6 values; presented 4.7–5.9, point 5.3) | **Match** |
| E8 (7 values; presented 1.2–1.9, point 1.6) | **Match** |

Total: 60 checks, 0 mismatches. Every arithmetic value in the spec and the fixtures is correct **under exact rational arithmetic**.

### Property and boundary checks

| Check | Result |
|---|---|
| §9.2 guarantee `low ≤ point ≤ high` and presented range ⊇ unrounded range (20 000 random ranges, minor units 0/2/3, all three bands, with or without expenses; seed 7) | **0 violations** (exact arithmetic) |
| Advertised exactly on presented bounds (E1: 11.99 / 12 / 12.00 / 17.00 / 17.01) | below / within / within / within / above, as specified |
| All-zero trip (0 km, price 0, no expenses) | Range 0.00–0.00, step 0.01; advertised 0 → `within_range`; 0.01 → `above_range` |
| High below one minor unit (EUR 0.004, KWD 0.0004, JPY 0.4) | Step falls back to the minor unit; no exception |
| **Spec-literal Decimal-28 implementation vs exact arithmetic** | **76 of 468 presented ranges differ** on ordinary inputs; a comparison label flips (see Q-01). The 8 current fixtures do *not* expose this. |
| Decimal round-trip `mpg_us → L/100 km → mpg_us` (testing doc §2 property) | **Not exact**: 29 → 29.00000000000000000000000001 (see Q-11) |
| Largest valid inputs vs the contract's output pattern | **Response would be schema-invalid** (see Q-04) |

## Findings

Severity: **Critical** = wrong calculation or unsafe/misleading outcome. **High** = a contract/spec contradiction or gap that would cause divergent implementations. **Medium** = ambiguity or test gap. **Low/Info** = polish.
"Verified" means a script in the Method section demonstrated it. Everything else is reviewer judgement.

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-01 | **Critical** | spec | **The numeric model is internally contradictory, and the contradiction changes headline results.** §3.1 requires `Decimal` (precision ≥ 28) with values "kept unrounded", but divisions by 3, 7, 9, 1.609344·c and 3.785411784 do not terminate, so a `Decimal` value *is* rounded at every division. §15 and the fixtures were computed with exact rationals. Floor/ceil/half-up at grid points and `adjusted()` at powers of ten are discontinuous, so a 1-ulp error moves the headline. **Verified:** 76 of 468 presented ranges differ on round inputs. Examples: 90 km, 9 km/L, 1.00 EUR/L gives energy-cost low **7** (Decimal) vs **8** (exact). 100 km, 9 km/L, 1.50 EUR/L gives step **0.1** ("6.6–10.0") vs step **1** ("6–10"). 100 mi, 20 mpg_us, 2.50 USD/gal gives contribution high **7.6** vs **7.5**, so an advertised 7.55 is `within_range` under Decimal and `above_range` under exact arithmetic. The 8 fixtures do not exercise these boundaries, so a spec-literal backend passes them all. | calculation-spec §3.1, §6, §9.2, §15 preamble; ADR-0003 §2; testing doc §2 ("Independent oracle … `Fraction`"); `decimal_divergence.py`, `edge_probes.py` P1 | Pick one normative model before M1. **Preferred:** the domain computes in exact rationals (`fractions.Fraction` is stdlib and allowed by the overview's domain import rule) and converts to `Decimal` only when rounding for output. Alternative: define an exact formula order with a single final division (e.g. `energy_cost = d·num/den` built from integer-scaled constants). Either way, add fixtures on these boundaries (the three examples above). A precision tolerance is **not** recommended, because floor/ceil have no safe tolerance. |
| Q-02 | **High** | spec / contract | **The string format of presented values and `step` is undefined**, yet the fixtures compare strings exactly ("5.0", "2.5", "0.00", "36", "560", step "10"). One implementer could emit "5", "5.0" or "5.00"; another could emit "1E+1" for a step if `scaleb` is used without plain formatting. §3.3 forbids exponent notation but says nothing about decimal places. | calculation-spec §9.2; fixtures README "including trailing zeros"; E4 `trip_expenses` "5.0" | State: "presented low/point/high/step are formatted with exactly `max(0, −log10(step))` decimal places, plain notation". Also state that calculation-detail money uses exactly minor-unit places and quantities exactly 2. |
| Q-03 | **High** | contract / spec | **The explanation payloads are not contract-defined, so frontend and backend will diverge.** (a) `CodedNote.code` is a free pattern; **verified**: an undefined code validates. (b) Parameter keys, value formats and units per code are not typed. For example, `consumption_outside_typical_range.typical_min/max/unit` is in canonical units; showing it to an mpg user requires client-side conversion, which ADR-0003 forbids. `age_days` and `divisor` formats are unspecified. A warning that omits its params validates (**verified**). (c) `calculation.steps[].formula_id` says "ids defined in the calculation spec", but the spec defines no formula ids and no `params` keys. (d) No fixture asserts steps or params. This undermines CLAUDE.md §6 "which formula was applied". | openapi `CodedNote`, `CalculationDetail.steps`; calculation-spec §11.2, §14 ("new codes require a contract minor-version bump" although the contract lists no codes) | Add enums for assumption, limitation and warning codes, with per-code `params` schemas (`oneOf` on `code`). Add a formula-id table with param keys to spec §6. Return plausibility bounds in the user's input unit as well. Extend fixtures to assert steps and params. |
| Q-04 | Medium | spec / contract | **Valid inputs can produce schema-invalid responses.** Monetary inputs have no upper bound beyond the 12-integer-digit pattern, but outputs multiply them. **Verified:** max inputs give `energy_cost` 19999999999999999.98, `trip_expenses.high` 23000000000000000, and `advertised_total_all_passengers` 7999999999992.00. Any advertised price ≥ 125 000 000 000 × 8 passengers already breaks the pattern. §12 claims "must not overflow". Decimal-28 precision itself was sufficient at the maximum (verified). | calculation-spec §5.1, §12; openapi `DecimalString` (used for outputs) | Add explicit upper bounds for energy price, each expense and advertised price. For example, derive them from 10^9 major units and keep products ≤ 12 digits; document them in `ReferenceData.bounds`. Or give output strings a wider pattern. Add a max-input fixture. |
| Q-05 | Medium | spec / contract | **Negative zero and sign rounding of `difference_from_point`.** Python `Decimal.quantize` yields "-0.00" for differences in (−0.005, 0). **Verified:** the contract accepts "-0.00". This case is common: any advertised price up to half a cent below the point. `ROUND_HALF_UP` on negatives is "away from zero" in Python but "towards +∞" in several JS libraries. The exact oracle produces "0.00", so implementations diverge. | calculation-spec §9.1, §10.2; openapi `SignedDecimalString`; `edge_probes.py` P2 | Specify half-away-from-zero for signed values and normalise −0 to "0.00". Tighten the pattern to forbid `-0(\.0+)?`. Add a fixture. |
| Q-06 | Medium | spec | **The stale-price rule is ambiguous and gives a perverse incentive.** (a) The time zone of the "evaluation date" is undefined (`evaluated_at` is UTC; `observed_on` is a local date). (b) "> 31 days" does not say how `age_days` is computed or whether exactly 31 days is stale. (c) Omitting `observed_on` produces no cap and no disclosure, so a price of unknown age gets *higher* confidence than a known 32-day-old one. (d) For `source.kind = provider`, `retrieved_at` is ignored. (e) No fixture covers stale or future dates. | calculation-spec §5.1 (`date_in_future`), §11.1, §11.2; openapi `energy_price.observed_on` | Define `evaluation_date = evaluated_at` in UTC, `age_days = evaluation_date − observed_on` in whole days, and stale iff `age_days > 31`. Add an assumption code `energy_price_date_unknown` (possibly with a cap, PO decision). Add fixtures for 31, 32 and +1 day (tolerance) and +2 days (422). |
| Q-07 | Medium | spec / fairness | **The tolerance of the "within range" label depends on magnitude and on the currency's denomination.** Because the step jumps at decades, a range whose high is just above 10^k is widened by up to ~10 %, and one just below by ~1 %. **Verified:** high 100.4 is presented as 110. The same economic trip priced in EUR or SEK can therefore get different labels. `presented_low` is also non-monotone. **Verified:** energy cost 82 → presented 65–99, but 83 → 66–100, so an advertised 66 moves from `below_range` to `within_range` as the estimate *rises*. Separately, "two significant figures" is not literally true at decade edges ("10.0", "100"). | calculation-spec §9.2, §10.2, §13 item 2; `edge_probes.py` P5, P6 | Give the product owner this evidence as part of §13 item 2. Options: compute the step from range width rather than `high`; or compare against the exact range and only *display* the rounded one, with the wording adjusted. Document the chosen trade-off and add property tests for the agreed monotonicity. |
| Q-08 | Medium | spec / fairness | **`difference_from_point` reintroduces false precision and contradicts the displayed point.** In E1 the headline shows "≈ €14" against an advertised €15, but the difference is +1.35 (from the unrounded 13.65). In E3: 1000 vs ≈ 320 shows +685. The PO decision says "reasonable ranges, not misleading exact figures". The spec does not say whether the difference is headline or detail. | calculation-spec §9.2, §10.2; ADR-0006 §5; fixtures E1, E3 | Classify `difference_from_point` as detail-only (spec + contract description), or add a presented difference based on the presented point with the same step. Have Agent 2 confirm the UX. |
| Q-09 | Medium | spec / fairness | **`advertised_total_all_passengers` vs `trip_expenses` invites a "profit" reading.** E2: "passengers together 60.00 vs trip expenses 38.40" implies a 21.60 surplus, even though operating costs are excluded. Under the default `equal_including_driver`, comparing passengers' total with expenses that *include the driver's share* is apples-to-oranges. §10.3 mandates showing exclusions only for `above_range`, not for this context line. | calculation-spec §10.2–§10.3; risk R-08; fixture E2 | Compare against the passengers' combined suggested share (`contribution × passenger_count`), or drop the field. If kept, require the operating-cost exclusion next to it. Product-owner decision (pricing semantics). |
| Q-10 | Medium | contract / product | **Product-brief items cannot be rendered without client recomputation.** PRODUCT_BRIEF §15.3 ("see how the number of occupants affects the suggested contribution") needs contributions for other passenger counts. The response gives one. The frontend may not divide `trip_expenses` itself (AGENT_TEAM §4), so it must make up to 8 calls, which also interacts with rate limiting. PRODUCT_BRIEF §8 "most influential factors" has no response field either. Passenger-count uncertainty, often the dominant uncertainty, is not reflected in the range. | PRODUCT_BRIEF §8, §15; openapi `EvaluationResult`; calculation-spec §8 | Either add an optional `contribution_by_passenger_count` table (backend-computed), or document the re-call pattern as the approved approach. Ask the PO whether "most influential factors" is in MVP scope. |
| Q-11 | Medium | process / test | **A required property test is false as written.** Testing doc §2 says "Unit round-trips … are exact in `Decimal`/`Fraction`". **Verified:** in Decimal-28, 29 mpg_us → L/100 km → mpg_us gives 29.00000000000000000000000001 (also 33.3). Implementers would either fail CI or weaken the test ad hoc. | testing-and-integration §2; `edge_probes.py` P4 | Restate as exact in `Fraction`. If Decimal is kept, state an explicit relative tolerance. This resolves with Q-01. |
| Q-12 | Medium | spec / contract | **Validation error-code precedence is undefined.** (a) A 7-dp energy price fails the pattern, so is it `invalid_decimal` or `too_many_decimal_places`? The spec lists the latter, but it is unreachable for energy price. (b) A 13-integer-digit distance: `invalid_decimal` or `value_out_of_range`? (c) An `electricity` + `l_per_100km` mismatch: which pointer (`/vehicle/energy_type`, `/vehicle/consumption/unit` or both)? (d) Multiple mismatching expenses: one error or all? (e) Is error ordering significant? Only one 422 fixture exists (E6). | calculation-spec §5.1, §4.4; openapi `Problem.errors`; testing doc §2 ("every 422 code … asserting the pointer and code") | Add a precedence rule: syntax (`invalid_decimal`) before range and dp, and all errors reported. Define the pointer for unit/energy mismatch. Add one 422 fixture per error code. |
| Q-13 | Medium | contract / security | **Python-side contract validation is laxer than the contract intends.** **Verified** with jsonschema 4.17: `"350\n"` matches the `DecimalString` pattern, because Python `re` lets `$` match before a trailing newline, and Python `Decimal("350\n")` parses. A backend using `re.match` plus `Decimal()` would silently accept it, and the Python contract tests could not detect this. **Verified:** `passenger_count: 2.0` is schema-valid (JSON Schema integer), although overview §2 says floats are rejected. Unverified locally (Pydantic 1.10 installed): Pydantic v2 lax mode may coerce `2.0` or `"2"` to int; Pydantic v2's default Rust regex engine treats `$` as end-of-text. | openapi `DecimalString`, `occupancy.passenger_count`; overview §2 step 1; `contract_checks.py` | Require Pydantic strict mode (or `StrictInt`) and full-string matching for decimals. Add negative API tests for `"350\n"`, `" 350"`, `2.0`, `"2"`, `true`. The contract-test harness must use full-match semantics. |
| Q-14 | Medium | test | **Fixture coverage gaps.** No fixture for: `below_range`; `energy_price_stale`; `consumption_outside_typical_range` (confidence cap to low); `energy_price_zero`; a 3-dp currency (KWD); `gal_imp`, `mi_per_kwh`, `km_per_kwh`, `lpg`; `source.kind = provider`; multiple expenses; advertised exactly on a bound; the Q-01 boundary cases; or any 422 code other than `currency_mismatch`. Fixtures do not assert `steps`, note `params`, `inputs_used` (except occupancy), `contract_version` or `methodology_version`. `confidence.factors` is compared "exactly" as an array, but the spec defines no factor order. | contracts/fixtures/README.md; fixtures E1–E8 | Add the fixtures above before M1 exit. Define the factor order (e.g. base first, then caps in §11.1 table order) or compare factors as a set. |
| Q-15 | Medium | security | **Baseline web/API security controls are not specified.** Nothing says: CORS policy (same-origin is assumed, but there is no "deny cross-origin" rule, and the Vite dev proxy is not described); security headers (CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy`); HTTPS enforcement; enforcing the 16 KiB limit on chunked bodies *before* parsing; or server read/idle timeouts (slow-body DoS). The quality gates have no dependency-vulnerability scanning (`pip-audit` / `npm audit`) and no secret scanning. | overview §1, §4, §5; ADR-0004 §8; testing doc §3; CLAUDE.md §15 ("review third-party dependencies") | Add a short security baseline (ADR or overview section) covering these. Add `pip-audit`, `npm audit --omit=dev` and a secret scanner to the gates. Add a test for oversize chunked bodies. |
| Q-16 | Medium | privacy | **Default server logging would violate ADR-0005.** Uvicorn's default access log records the client IP and the full request line, including any query string (reviewer knowledge; not run here). The reserved M2 lookups are `GET /v1/vehicles…` and `GET /v1/energy-prices…`, and a route lookup by GET would leak place names. ADR-0005 forbids logging these but does not require turning the default off. Also, ADR-0005 §6 allows persisting "unsubmitted form state" in local storage, which in M2 will include origin and destination (location data on the device) with no retention rule. | ADR-0005 §3, §6; overview §6 | Require disabling or replacing the default access log, with a test that asserts log lines contain no query string or IP. Require POST for any lookup carrying place names. Define a local-storage rule: exclude origin/destination, or set a short expiry and a clear control. |
| Q-17 | Medium | process | **An unresolved contradiction in CLAUDE.md was silently interpreted.** CLAUDE.md §20 says: do not execute Git commands (commit, push, …) without explicit authorization. The appended "Git Ownership" section says Claude MAY run `git add/commit/branch/merge/push` and push "when appropriate". AGENT_TEAM §14.10 and the testing doc §4 settle this as "local commits permitted; push needs approval". CLAUDE.md §2 requires conflicts to be raised, not resolved silently. Separately, the session's initial git-status snapshot (not re-checked; no git commands were run) shows `AGENT_TEAM.md` modified. The overview lists that file as product-owner-owned. | CLAUDE.md §2, §20 and appendix; AGENT_TEAM §14.10; testing doc §4 steps 2, 7; overview §3 | Ask the product owner to resolve the Git rule in CLAUDE.md itself, and to confirm the `AGENT_TEAM.md` edit was approved. |
| Q-18 | Low | contract | `ReferenceData` omits hard consumption bounds (per input unit), typical bounds, the band per basis, the stale threshold and energy-price bounds. The client cannot pre-validate or explain these without hard-coding domain constants or converting units. | openapi `ReferenceData.bounds`; calculation-spec §5.1–§5.3 | Expose them (in each input unit, computed by the backend). |
| Q-19 | Low | architecture | The domain is "no I/O", yet `domain/currency_table.py` consumes `backend/data/iso4217.csv` (Agent 4). The loading mechanism and owner boundary are unspecified. Non-currency codes (`XXX`, `XTS`, `XAU`) pass the contract pattern (**verified** for `XXX`) and must be excluded from the "active" table. | overview §2, §3; ADR-0001; ADR-0003 §8 | Load the table in `main`/adapters and inject it, or generate a Python module from the CSV. Define "active" and exclude X-codes. |
| Q-20 | Low | process | Ownership overlaps. The spec header names Agent 1 as spec owner, but AGENT_TEAM §5 lists "calculation specification" as an Agent 3 deliverable. `docs/engineering/` is "Agent 1 with Agent 5" and `e2e/` is "Agent 5 with Agent 2", while CLAUDE.md §11 says one agent owns each component. | calculation-spec header; AGENT_TEAM §5; overview §3 | Name a single accountable owner per path and list collaborators separately. |
| Q-21 | Low | contract / spec | `calculation.distance_km` is a bare decimal without a unit, against CLAUDE.md §4, ADR-0003 §1 and spec §3.4. The 6-dp rounding of `energy_price_canonical` is defined only in the contract, not in spec §9.1. | openapi `CalculationDetail`; calculation-spec §9.1 | Make it `{value, unit: km}`. Add the 6-dp rule to §9.1. |
| Q-22 | Low | contract | Conditional rules are incomplete. **Verified as accepted:** `not_requested` with a `position`; `compared` with a `reason`; a presented range in a currency other than `result.currency`; empty `confidence.factors` (the spec says the base factor always applies). There is no problem+json for 404/405, `/v1/reference` lacks 429, and `info.version` "1.0.0-draft" differs from the `contract_version` example "1.0.0". | openapi `Comparison`, `PresentedRange`, `Confidence`, paths; `contract_checks.py` | Add `if/then/else` exclusions and `minItems: 1` on factors. Add 404/405 responses. Define what `contract_version` returns during the draft. |
| Q-23 | Low | spec / UX | Strict decimal places for advertised price and expenses reject "1000.00" for JPY and "15.000" for EUR. This is correct but needs frontend normalisation guidance. The 2-dp `distance_km` "350.00" for an input of "350" is mild false precision. | calculation-spec §5.1, §9.1 | Document frontend normalisation (Agent 2). Consider echoing distance at input precision. |
| Q-24 | Low | spec | Double counting is not guarded. Nothing stops fuel being entered as an `other` expense, and in M2 provider tolls could duplicate user tolls. PHEV single-mode has no disclosure code, so the server cannot know the vehicle is a PHEV. | calculation-spec §2, §12; risk R-11 | Add UI guidance ("do not include fuel here") and an M2 rule for toll deduplication. Consider a frontend-only PHEV notice. |
| Q-25 | Low | security | `X-Request-Id` is "propagated", but it is unspecified whether a client-supplied value is trusted. If it is, it is a log-injection vector. Rate limiting is deferred to M5 (R-07), so nothing prevents public exposure before then. | overview §5; ADR-0005; risk R-07 | Always generate the id server-side, or accept only `^[A-Za-z0-9-]{1,64}$`. State that no public deployment happens before rate limiting exists. |
| Q-26 | Info | fairness / UX | When the estimate is zero (free charging, zero distance), any positive advertised price is `above_range`, possibly with `high` confidence (**verified**, P10). This is consistent with the spec but needs specific copy. | calculation-spec §12; `edge_probes.py` P10 | Agent 2 copy for zero estimates. Confidence is about inputs, not about the label. |
| Q-27 | Info | process | All ADRs read "Accepted (product owner, 2026-12-03)". This review cannot confirm that the PO accepted the detailed sub-decisions (e.g. ADR-0005 §6 local storage, ADR-0001 "evaluation never calls providers"), and spec §13 is still open. | docs/adr/*; calculation-spec §13 | Record PO acceptance explicitly in the M0 approval note. |

### Counts

| Severity | Count | IDs |
|---|---|---|
| Critical | 1 | Q-01 |
| High | 2 | Q-02, Q-03 |
| Medium | 14 | Q-04 – Q-17 |
| Low | 8 | Q-18 – Q-25 |
| Info | 2 | Q-26, Q-27 |

### Confirmed correct (no finding)

- All conversion constants and derived constants. All fixture and worked-example arithmetic, under exact rationals.
- Spec §11.2 code-applicability rules match all 7 successful fixtures. Confidence factor enum, `ConsumptionUnit`, `EnergyUnit` and the `DecimalString` pattern match the spec exactly. Every §5.1 error code exists in the contract, which adds `unknown_field` and `invalid_type`.
- The §9.2 guarantee and containment hold in exact arithmetic (20 000 random cases, 0 violations). Inclusive bounds behave as specified.
- Schema rejects: exponent notation, comma decimals, signs, leading zeros, trailing ".", JSON numbers, `true` as an integer, `mpg`, `category_typical`, lowercase currency, unknown fields, provider sources lacking `provider_id`/`retrieved_at`, invalid dates and 11 expenses.
- The layering, provider isolation (the evaluation endpoint never calls providers), the stateless design and the no-addresses evaluation request are sound and proportionate. No premature infrastructure was found.
- The required neutral-language rules (§10.3) align with the PO decisions.

## Verdict

**M0 is not yet ready for unconditional product-owner approval. It is ready for conditional approval** once the following are resolved in the spec, contract and fixtures (no code needed):

1. **Q-01 (Critical):** choose and specify the normative arithmetic (recommended: exact rationals internally, `Decimal` only for output rounding). Add the boundary fixtures from this review. This must be settled before Agent 3 starts M1, or the M1 backend and the independent oracle will disagree on ordinary inputs.
2. **Q-02 and Q-03 (High):** specify the output string formats for presented values. Enumerate the explanation codes with per-code params and define the `steps` formula ids, so that Agent 2 and Agent 3 can work in parallel without guessing.
3. **Product-owner decisions needed alongside spec §13:** Q-07 (label tolerance varies by magnitude and currency), Q-08 (precision of the displayed difference), Q-09 (framing of the "passengers together" figure), Q-10 (occupant-effect display / "most influential factors" in MVP) and Q-17 (the Git-rule contradiction in CLAUDE.md).

The remaining Medium findings (Q-04 – Q-06, Q-11 – Q-16) should be fixed or explicitly accepted before M1 exit. Low and Info findings can be handled during M1–M3.

The arithmetic is correct and the architecture is sound and proportionate. The risk is concentrated in under-specified numeric semantics and presentation semantics, which is exactly where two agents building in parallel would diverge.

Agent 5 will re-verify the revised spec, contract and fixtures with the same oracle once Agent 1 publishes them.

---

## Re-verification (round 2)

**Reviewer:** Agent 5 · **Date:** 2026-12-03 · **Scope:** the revised `docs/domain/calculation-spec.md`, `contracts/openapi.yaml`, `contracts/fixtures/` (38 files), ADR-0001–0007, `docs/architecture/overview.md`, `docs/architecture/risk-register.md`, `docs/engineering/testing-and-integration.md`, and the claims in `docs/reviews/M0-review-resolution.md`. The current `CLAUDE.md` and `AGENT_TEAM.md` on disk were also checked.

### Method (what was actually run)

Constraints were the same as round 1: no git, no network, no installs, and no other scratchpad files read (Agent 1's `gen*.py`, `calc.py` and `check*.py` were not opened). New scripts are in the session scratchpad qa folder. The round-1 scripts were kept unchanged for reproducibility.

| Script | What it does |
|---|---|
| `oracle2.py` | New oracle written from the revised spec text. Exact `Fraction` arithmetic. Output strings are built with integer arithmetic only (no `Decimal` at all). It produces the **full** `EvaluationResult`: inputs echo, detail, the nine steps with params, the three presented ranges, `contribution_by_passenger_count`, comparison, confidence and factor order, and ordered codes with typed params, applying the §11.1 date rules. It also implements an independent 3-phase validator per §5.4. |
| `verify_fixtures2.py` | 200 fixtures: exact JSON equality, with arrays compared in order. 422 fixtures: `status` and `code`, plus `errors` compared as a set of `{pointer, code}`. 3 992 leaf values in total. |
| `checks2.py` | Negative control (5 single mutations of E15 must be detected). Runs E17–E19 through the round-1 Decimal-28 emulation. Transcribes the §15 summary table (21 rows) and compares it with the oracle. |
| `contract_checks2.py` | Contract checks with **ECMA-262 pattern semantics**: a trailing `$` is translated to `\Z`, and the jsonschema 4.17 pattern keyword is replaced. Resolves `$ref`s and meta-validates every schema. Validates all fixture requests and responses and all problem documents. Runs 17 response mutations that must be rejected, 6 that the schema cannot catch, and 10 request mutations. Compares spec enums with the contract (codes, formula ids and order, step params, error codes) and checks error-code fixture coverage. Tests the ReferenceData bounds in input units against exact validation. |
| `property2.py` | Probes for the typical-range warning. A random sweep of 4 000 requests (seed 11; EUR/JPY/KWD; all units; 0–3 expenses; dated or undated prices) checks the full-response schema, `low ≤ point ≤ high`, containment and occupancy-table monotonicity. Also checks the worst-case output size at the new upper bounds and probes validation-precedence cases the spec does not define. |

**Not verified (tooling unavailable):** OpenAPI document-level validation, Pydantic v2 strict-mode behaviour, and Hypothesis.

### Results

| Check | Result |
|---|---|
| 21 × HTTP 200 fixtures (E1–E5, E7–E22), full-response JSON equality | **21/21 match** |
| 17 × HTTP 422 fixtures (E6, X01–X16), error sets vs the independent §5.4 validator | **17/17 match** |
| Negative control (mutated step string, scenario value, step order, assumption order, sign) | 5/5 detected; the unmodified fixture is equal |
| Spec §15 summary table (21 rows × up to 9 values) vs oracle | **0 mismatches** |
| E17, E18, E19 under the round-1 Decimal-28 emulation | All three **differ** from the fixtures (E17 low 7 vs 8; E18 step 0.1 vs 1; E19 high 7.6 vs 7.5). The boundary fixtures do pin Q-01. |
| Contract structure | 166 `$ref` uses (52 distinct), none unresolved; 46 component schemas meta-valid (draft 2020-12). This matches Agent 1's stated counts. |
| Fixture requests vs `EvaluationRequest` | All 21 success requests are valid. Of the 422 requests, 9 are schema-invalid (X01–X03, X09–X13, X16) and 8 rely on server rules (E6, X04–X08, X14, X15). This matches the resolution doc. |
| Fixture responses vs `EvaluationResult` / `Problem` | 21/21 and 17/17 valid |
| Response mutations that must be rejected | **17/17 rejected**: unknown code, missing params (×3), `-0` and `-0.000`, the comparison branch conflicts (×3), empty or duplicate factors, step order, 8 steps, 7 scenarios, the removed field, a bare `distance_km`, and a trailing newline |
| Request mutations | `"350\n"`, `" 350"`, number-for-decimal, `true`, `"2"`, provider fields on a user source, `2026-02-30` and `null` are rejected. `passenger_count: 2.0` is **accepted** by the schema (Q-35). |
| Spec ↔ contract enumerations | Assumption, limitation and warning codes, the 9 formula ids with their order, every step's param set, and the 12 error codes are all **identical**. Every error code has at least one fixture. |
| Random sweep (1 938 evaluated, 2 062 rejected by validation, mostly consumption out of range) | 0 schema failures; 0 violations of `low ≤ point ≤ high` or containment. Occupancy table: 2 cases where more passengers produce a **higher** presented low (Q-32). |
| Worst case at the new bounds (20 000 km, 200 kWh/100 km, 10 000 000 EUR/kWh, 10 × 10⁹ expenses, 1 passenger, passengers-only) | Contribution high `490000000000`; difference `-410000000000.00`. **Fits the 12-digit pattern; schema-valid.** The §5.1 claim holds. |
| Fixture-coverage claims of Q-14 | Verified present in the fixtures: below_range (E9); stale / not stale / tomorrow (E10–E12); outside typical (E13); zero price (E14); KWD, LPG, provider, multiple expenses (E15); `gal_imp` (E13); `km_per_kwh` (E14); `mi_per_kwh` and on-bound (E16); boundaries (E17–E19); maxima (E20); zero difference (E21); trailing zeros (E22) |

### Status of round-1 findings

Closed = verified in the files and, where applicable, by a run. Open = still needs action. "PO" = waiting on a product-owner decision in calculation-spec §13.

| ID | Status | Evidence / remark |
|---|---|---|
| Q-01 | **Closed** | Spec §3 makes exact rationals normative; ADR-0003 §2 and risk R-12 agree. E17–E19 pass under exact arithmetic and fail under Decimal-28 (run). |
| Q-02 | **Closed** | Formats are in §3.6 and §9. The oracle reproduced every string with integer-only arithmetic. The contract cannot enforce the decimal-place count itself (see Q-33). |
| Q-03 | **Closed** | Codes, params, steps and order are enumerated and identical to the spec; the mutations are rejected (run). |
| Q-04 | **Closed** | Bounds are in §5.1 and `ReferenceData.bounds`; the worst case fits (run, E20). |
| Q-05 | **Closed** | E21 gives `"0.00"`; the contract rejects `-0` and `-0.000` (run). |
| Q-06 | **Closed** (engineering) / PO §13.5 | UTC date, `age_days` and the boundaries are verified by E10, E11, E12 and X14. Whether to cap the confidence for an unknown price date is a PO decision. Residual gap: no fixture near UTC midnight (Q-34). |
| Q-07 | **Open: PO §13.2** | The trade-off is documented (spec §9.2, risk R-13). It now also affects the new occupancy table (Q-32). |
| Q-08 | **Closed**, PO to confirm (§13.3) | Spec §10.2 and the contract description make it detail-only. |
| Q-09 | **Closed**, PO to confirm (§13.4) | The field and its assumption code are gone from the contract and all fixtures; a grep finds only the documentation of the removal. |
| Q-10 | **Closed** / PO §13.6–13.7 | `contribution_by_passenger_count` is verified in all 21 fixtures. "Most influential factors" is deferred to a PO decision. |
| Q-11 | **Closed** | Testing doc §2 now says "exact in `Fraction`" and adds oracle-vs-domain tests on boundary inputs. |
| Q-12 | **Partly closed** | The specified precedence is verified (17/17). Residual undefined cases → Q-29. |
| Q-13 | **Closed** | ADR-0004 §8, the contract description, testing doc §2 and X02 cover it. JSON Schema cannot express the `2.0` rejection; it is a server-only rule (Q-35). |
| Q-14 | **Closed** | Coverage verified (table above). Small residual gaps → Q-34. |
| Q-15 | **Closed** | ADR-0007 covers no CORS, HTTPS/HSTS, headers, a streaming body limit, timeouts, rate limiting before any public deployment and supply-chain gates; the testing doc §3 gates include `pip-audit`, `npm audit` and a secret scan. |
| Q-16 | **Closed** | ADR-0005 §3 and §6 disable the default access log (with a test), require POST for place names, and restrict storage. Wording nit → Q-36. |
| Q-17 | **Closed** | `CLAUDE.md` §20 on disk is now the single, consistent Git section, and `AGENT_TEAM.md` §14.10 and the testing doc §4 match it. The finding was raised against the CLAUDE.md text supplied to Agent 5 at the start of the session. Agent 5 cannot independently verify the quoted product-owner instruction or the timing of the merge; neither affects the current state. |
| Q-18 | **Closed**, but the fix introduced Q-28 | `ReferenceData` now exposes the bounds; their 2-dp rounding is defective. |
| Q-19 | **Closed** | Spec §5.5 defines exclusions and injection; X07 rejects `XXX`; `minor_units` max 3 is consistent with the exclusions. |
| Q-20 | **Closed** | Spec header, overview §3 and the testing doc now name a single accountable owner. |
| Q-21 | **Closed** | `calculation.distance` is `{value, unit: km}`; the 6-dp rule is in §9.1. |
| Q-22 | **Closed** | `oneOf` branches, `minItems`/`uniqueItems`, the `Source` else-branch, 404/405 codes and 429 on `/v1/reference` were verified by mutation. Rules the schema cannot express → Q-33. |
| Q-23 | **Closed** | E22 accepts `"1000.00"` JPY. |
| Q-24 | **Closed / deferred** | UI guidance is in §10.3; toll de-duplication is assigned to M2 (overview §6); the PHEV notice to M3. Accepted. |
| Q-25 | **Closed** | Request ids are server-generated (ADR-0005 §3, ADR-0007 §8); no public deployment before rate limiting (R-07). |
| Q-26 | **Closed** | Zero-estimate copy rule is in §10.3. |
| Q-27 | **Closed** | All seven ADRs and the ADR index read *Proposed*. |

### New findings (round 2)

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-28 | Medium | spec / contract | **Input-unit bounds rounded 2 dp half-up can point outward and contradict the server.** (a) A warning can contradict itself. **Verified:** `117.61 mpg_us` (canonical 1.99995 L/100 km) gets `consumption_outside_typical_range` with `typical_min/max = 9.41–117.61`, which contains the value. The same happens with `7.77 mi_per_kwh` against 1.55–7.77. (b) Some `ReferenceData` hard bounds are **rejected by the server itself** if the user enters them. **Verified:** `mpg_us` 2.35 and 470.43, `mpg_imp` 2.82, `mi_per_kwh` 0.31 and 62.14. | spec §5.2 ("2 dp half-up"); openapi `WarningNote` params, `ReferenceData.consumption_units`; `property2.py` N1, `contract_checks2.py` | Round converted bounds **inward**: min upwards, max downwards, at 2 dp. A displayed bound is then always accepted, and a flagged value always lies outside the displayed typical range. State this in §5.2 and the contract. Add a fixture at a displayed bound. |
| Q-29 | Medium | spec | **Residual validation-precedence gaps** (the remainder of Q-12). The spec does not say: (a) whether a phase-2 rule that depends on a field that failed phase 1 runs, e.g. advertised `"15.005"` with currency `"XXX"`, or distance `"30000"` with unit `"nm"`; (b) which code an invalid calendar date gets (`"2026-02-30"`; phase 1 has no date code); (c) how JSON `null` for an optional object is treated; (d) which code a `provider_id` on a `user_entered` source gets (the contract forbids it); (e) whether items are still validated when `too_many_items` fires; (f) which phase the `passenger_count` range belongs to (the §5.4 phase-2 list omits it). The oracle had to guess each of these; its guesses are listed in `property2.py` N4. | spec §5.1, §5.4; openapi `Source`, `EnergyPriceInput.observed_on` | Add the rule "a phase-2 check whose inputs failed phase 1 is skipped". Assign codes: invalid date → `invalid_type` (or a new code); `null` → `invalid_type`; forbidden provider fields → `unknown_field`. State that items are still validated when `too_many_items` fires, and place `passenger_count` in phase 2. Add one fixture per case. |
| Q-30 | Medium | spec / contract | **The `evaluated_at` string format is unspecified, yet the fixtures require exact JSON equality.** The fixtures use `2026-12-03T12:00:00Z`. Python's standard `datetime.isoformat()` yields `2026-12-03T12:00:00+00:00`, and `...00.123456+00:00` for a real clock (**verified**). Precision (seconds vs microseconds) and offset style are undefined, as is whether the date rule uses the truncated or the full timestamp. | spec §11.1; openapi `evaluated_at` (`format: date-time` only); all 21 success fixtures | Specify `YYYY-MM-DDTHH:MM:SSZ` (UTC, truncated to whole seconds) in the spec and the contract `pattern`, and derive `evaluation_date` from that same value. |
| Q-31 | Low | spec / ADR | The §8 formula `energy_cost × (1 − lower_pct/100) / (1 + upper_pct/100)` reads as a **division**; the "low/high" pairing is implied only by the left-hand side. ADR-0006 §5 still says "two-significant-figure outward rounding", while spec §9.2 now correctly says "about two significant figures". | calculation-spec §8 line `energy_cost_low/high`; ADR-0006 §5 | Write `energy_cost_low = …` and `energy_cost_high = …` on separate lines. Align the ADR-0006 wording. |
| Q-32 | Low | spec / UX | **The new occupancy table is not monotone in its presented values** (the decade-edge effect of Q-07). **Verified:** JPY, estimate band: 7 passengers → `600–1100` (step 100), 8 passengers → `610–920` (step 10). More passengers shows a higher lower bound, which looks wrong to users even though the exact values are monotone. | spec §8, §9.2; `property2.py` N2 | Include this in the PO decision on §13 items 2 and 6. Options: use one step for the whole table (e.g. the step of the largest scenario) or accept it and document it. Have the testing doc state which monotonicity properties hold for presented values. |
| Q-33 | Low | contract / test | **Several normative rules cannot be expressed in the schema**, and the contract tests must assert them explicitly. **Verified as schema-valid:** wrong presented decimal places (`"1.20"` with step 0.1); a range currency differing from the result currency; shuffled assumption, factor or scenario order; and negative `IntegerString` values for `lower_pct`, `divisor`, `item_count` (the pattern allows `-`). | openapi `PresentedRange`, `IntegerString`, `contribution_by_passenger_count`, `Confidence` | Add a non-negative `IntegerString` variant for counts and percentages. List the remaining non-schema assertions in testing doc §2 under contract conformance (they are owned by Agent 5 and will go into `backend/tests/contract/`). |
| Q-34 | Low | test | Remaining fixture gaps: no fixture with **two confidence caps** (outside typical range *and* stale, to pin factor order and the min rule); none **omitting** `additional_expenses` (to pin the echoed default `[]` in `inputs_used`); none with `evaluated_at` **near UTC midnight** (to pin the UTC-date rule); no `ferry`/`other` expense in a success case. | fixtures E1–E22 | Add 2–3 fixtures. |
| Q-35 | Info | contract | JSON Schema treats `2.0` as an integer, and **verified:** the contract accepts `passenger_count: 2.0`. The rejection in X12 is therefore a server-only strict-mode rule; JavaScript clients cannot distinguish `2` from `2.0` after parsing. This is consistent with the resolution doc (it never claimed schema enforcement) and acceptable. | openapi `OccupancyInput.passenger_count`; X12 | The frontend mock server should treat X12's `passenger_count` error as a server rule. |
| Q-36 | Info | privacy | ADR-0005 §6 allows "unsubmitted form state" in session storage but also says place names are "never persisted on the device". Once M2 adds origin and destination, these two statements conflict unless form state excludes place names. | ADR-0005 §6 | Say explicitly that stored form state excludes origin, destination and other place names. |

New-finding counts: **Critical 0, High 0, Medium 3** (Q-28, Q-29, Q-30), **Low 4** (Q-31 – Q-34), **Info 2** (Q-35, Q-36).

### Updated verdict

- **No Critical or High findings remain open.** All 21 success and 17 validation fixtures were reproduced exactly by an independent oracle and validator. The round-1 Critical (Q-01) is closed and pinned by boundary fixtures. The contract matches the spec's code tables, step definitions and error codes exactly.
- **M0 is ready for product-owner approval**, conditional on:
  1. The product owner deciding calculation-spec §13 items 1–7. These include Q-07 (comparison tolerance, now also affecting the occupancy table, Q-32), confirmation of Q-08/Q-09/Q-10, and the confidence cap for an unknown price date.
  2. Agent 1 fixing **Q-28, Q-29 and Q-30** in the spec, contract and fixtures before Agent 3 begins M1 validation and serialization code. All three are small, document-level changes. If any is deferred, record it as an M1 entry item.
- Q-31 – Q-36 can be handled during M1.
- Agent 5 will re-run `oracle2.py`, `verify_fixtures2.py`, `contract_checks2.py` and `property2.py` against any further revision, and will move them to `backend/tests/verification/` and `backend/tests/contract/` in M1.

---

## Re-verification (round 3)

**Reviewer:** Agent 5 · **Date:** 2026-12-03 · **Scope:** the product-owner decisions D1–D9 (calculation-spec §13.1), the new limits register (§5.6), the rewritten §8, §10.2, §11.1 and §13, ADR-0006, `docs/adr/README.md`, risk-register R-03/R-13, `contracts/openapi.yaml`, `README.md`, the new `docs/plans/M1-execution-plan.md`, and the round-2 entries in `M0-review-resolution.md`.

### Method (what was actually run)

Constraints were the same as before: no git, no network, no installs, and only Agent 5's own `qa\` folder in the scratchpad. Agent 1's run of `openapi-spec-validator` via uvx could not be reproduced here, because it would need a download.

| Script | What it does |
|---|---|
| `verify_fixtures2.py`, `contract_checks2.py`, `property2.py` | Re-run unchanged against the current files |
| `oracle3.py` / `verify_fixtures3.py` | `oracle2.py` plus one change: the §5.2 warning params are now rounded **inward** (min up, max down), per the revised spec. All 38 fixtures re-run against it. |
| `checks3.py` | Negative control, the E17–E19 Decimal-28 check and the §15 table, run against `oracle3` |
| `limits3.py` | Recomputes every number in §5.6 from the §4 constants with exact fractions. Checks that each displayed bound lies inside the exact range. Evaluates the worst-case output at the maxima of L1/L4/L6/L7/L8 (estimate and official bands). Measures the largest compact valid request. |
| Inline checks | D5 residue grep over `contracts/`. D6: every undated-price fixture carries `energy_price_date_unknown` and keeps its base confidence. D7: all 21 success fixtures carry 8 occupancy rows. |

### Results

| Check | Result |
|---|---|
| All 38 fixtures, under `oracle2` and under `oracle3` | **21/21 success fixtures (full JSON equality) and 17/17 validation fixtures match.** 3 992 leaf values. No fixture contains an inverse-unit typical-range warning, so the change to inward rounding affects none of them (consistent with Agent 1's note). |
| Contract | 52 distinct `$ref`s, all resolved; 46 schemas meta-valid. All fixtures valid under ECMA full-match semantics, including the new `evaluated_at` pattern. Mutations: 18/18 rejected; a negative `IntegerString` is now rejected (the Q-33 fix is confirmed). |
| Property sweep (seed 11) | 0 schema failures and 0 range-guarantee violations. The occupancy table has 2 cases of a rising presented **low** and 0 of a rising presented **point**. This matches the new §8 statement: bounds may rise, points do not. |
| Typical-range warnings under inward rounding | `117.61 mpg_us` → `9.41–117.60`; `7.77 mi_per_kwh` → `1.56–7.76`. The value is no longer inside the displayed range, so **Q-28 is fixed in the rule.** |
| §15 summary table (21 rows) vs fixtures | **0 mismatches.** E17–E19 still differ under Decimal-28, so they still pin Q-01. |
| D5 residue | No occurrence of `advertised_total_all_passengers` or `all_passengers_pay…` under `contracts/` |
| D6 | 16 undated-price fixtures (excluding those capped by the typical-range rule) keep their base confidence, and all 21 carry the assumption iff `observed_on` is absent |

### §5.6 limits register: independent recomputation

| Limit | Spec value | Agent 5 (exact, inward to 2 dp) | Displayed bound accepted / not flagged | Rule, code, pointer vs §5.1–§5.4 and contract |
|---|---|---|---|---|
| L1 | 20 000 km = 12 427.42 mi | 12 427.4238… → **12427.42** | yes | Matches §5.1, X04, `ReferenceData.max_distance_km` |
| L2 | km/L 1–200; mpg_us 2.36–470.42; mpg_imp 2.83–564.96 | **1.00–200.00; 2.36–470.42; 2.83–564.96** | yes (all six) | Matches §5.1 and §5.4 phase 3 and X05 |
| L3 | km/L 4–50; mpg_us 9.41–117.6; mpg_imp 11.3–141.24 | **4.00–50.00; 9.41–117.60; 11.30–141.24** | yes | Matches §5.2 and §11.1 (cap at low) and E13 |
| L4 | Wh/km 10–2000; km/kWh 0.5–100; mi/kWh 0.32–62.13 | **10.00–2000.00; 0.50–100.00; 0.32–62.13** | yes | Matches §5.1 |
| L5 | Wh/km 80–400; km/kWh 2.5–12.5; mi/kWh 1.56–7.76 | **80.00–400.00; 2.50–12.50; 1.56–7.76** | yes | Matches §5.2 |
| L6–L9 | 10⁷ / 10⁹ / 10 / 10⁹ | as stated | — | Match §5.1, the contract descriptions and `ReferenceData.bounds`; the pointers are as in §5.4 |
| L10 | 1–8 passengers excluding the driver | as stated | — | Matches §5.1, §5.4 (type in phase 1, range in phase 2) and the contract `maximum: 8` (pending §13.2) |
| L11, L12 | > 31 days; ≤ evaluation date + 1 | as stated | — | Match §11.1 and E10–E12/X14 |
| L13, L14, L15 | pattern; minor units; 16 KiB → 413 | as stated | — | Match §3.5, X01–X03, X06/E22, ADR-0004/0007 and the `PayloadTooLarge` response |
| Derived max output | 490 000 000 000 | **490000000000** (trip-expenses high and the 1-passenger contribution under passengers-only; same for the estimate and official bands). Largest numeric string in the whole response. | — | Fits the 12-digit pattern (verified) |
| L15 "largest valid request ≈ 3 KiB" | — | **3 147 bytes (3.07 KiB)** compact JSON with 64-character provider ids on every source | — | Holds for compact JSON. Whitespace and `retrieved_at` fractional digits are unbounded except by the 16 KiB cap (Q-42). |

All numbers agree with the spec. Some register entries are written with fewer than two decimals ("117.6", "11.3", "0.5"); they are numerically identical (see Q-41).

### Decisions D1–D9 vs spec, ADR-0006, contract and fixtures

| Decision | Spec | ADR-0006 | Contract | Fixtures (verified by oracle) |
|---|---|---|---|---|
| D1 bands | §5.3 | 8 | `range_basis`, `BandParams` | all 21 |
| D2 31 days | §11.1, L11 | 9 | `stale_price_threshold_days` | E10/E11 |
| D3 displayed-range comparison | §10.2 | 10; R-13 *Accepted* | `position` description | E16 (on bound), E19 |
| D4 detail-only difference | §10.2 | 11 | `difference_from_point` description | — (UI rule) |
| D5 field removed | §10.2 | 12 | absent; mutation rejected | absent (grep) |
| D6 no cap for unknown date | §11.1 | 13 | — | 16 fixtures keep base confidence |
| D7 occupancy table incl. driver labelling | §8 | 14 | description updated (rows labelled by total occupants) | 8 rows in all 21 |
| D8 most influential factors | §1, §13.1 | 15 | — | — |
| D9 exact arithmetic, fixtures kept | §3, §15 | — | — | 38/38 unchanged and matching; E17–E19 pin Q-01 |

**Result:** consistent across all four artefacts. The ADR-0006 status line and the ADR index correctly leave only the limits and the occupancy definition pending.

### Occupancy conflict (§13.2): assessment

Agent 1's description is **accurate in substance**. The PO's wording ("max 8 occupants including the driver"; "table for 1–8 occupants") does conflict with the contract (`passenger_count` 1–8 excluding the driver = up to 9 occupants), and E20 uses 8 passengers. Three precision points and one missing option:

1. **Option A is a larger change than "regenerate E20 and the 8th row".** The 8th row is *removed*, not regenerated, so every success fixture file changes, although no existing value changes. The contract also changes:
   - `passenger_count` maximum 8 → 7, in the request and in `inputs_used`;
   - `cost_sharing_divisor` maximum 9 → 8;
   - `contribution_by_passenger_count` `minItems`/`maxItems` 8 → 7, and the row `passenger_count` maximum → 7;
   - `ReferenceData.bounds.passenger_count_max` → 7;
   - L10 in §5.6.

   E20's values do change, because 8 → 7 passengers changes the divisor. A fixture rejecting `passenger_count: 8` should be added. The contract is still pre-release, so no `/v2` is needed, but `methodology_version` should note the change.
2. **The literal "table for 1–8 occupants" fits neither option.** A 1-occupant row (driver alone) has no passenger. Under `equal_passengers_only` its divisor would be 0, so it is undefined, not merely uninformative. Both options drop it. The PO should be told explicitly that the table starts at 2 occupants.
3. **Option B** keeps the values, but it does not satisfy the PO's "8 including the driver" wording; it needs the PO to reverse that part of the instruction. The labelling half of B is already in the contract description and §8.
4. **Missing option C: make the API input the total occupant count.** Replace `passenger_count` with `occupant_count` (including the driver; 2–8 under A's cap, or 2–9 under B's). The rows are then keyed by `occupant_count`, and the divisor is `occupant_count` (including driver) or `occupant_count − 1` (passengers only). This matches the PO's mental model and the required UI labels, and removes the off-by-one translation that the frontend and every reader would otherwise carry. The cost is a breaking rename, which is cheapest now, before any code exists. The computed values are identical to A or B for the same group size.

**Recommendation:** present A, B and C to the PO in total-occupant terms. If the PO confirms "8 including the driver", prefer **C (with A's cap)** over A, because the API vocabulary then matches the decision text. Agent 5 will re-verify whichever fixtures are regenerated.

### M1 execution plan: review

The plan is consistent with ADR-0001–0007 on layering, strict validation, exact arithmetic, the security baseline, push approval and the no-calculation rule for the client. Gaps and conflicts are listed as Q-37 – Q-40. Points that are **not** findings: running Agent 2's scaffold and Agent 4's research in parallel during M1 is allowed by AGENT_TEAM §12 ("milestones may overlap after contracts are stable"), and the plan keeps both free of calculation and provider code.

### Status of round-2 findings

| ID | Status | Evidence |
|---|---|---|
| Q-07 | **Closed** | Decided D3; R-13 Accepted |
| Q-08, Q-09, Q-10 | **Closed** | D4, D5 (removal verified), D7/D8 |
| Q-06 (cap) | **Closed** | D6; verified in 16 fixtures |
| Q-28 | **Closed** (rule) | Spec §5.2, §5.6 and contract descriptions say inward; oracle3 confirms; all §5.6 bounds recomputed and accepted. No fixture exercises it → Q-37. |
| Q-29 | **Closed** (spec) | §5.4 rules added; fixtures deferred to the M1 entry criteria |
| Q-30 | **Closed** | §11.1 and the contract `pattern` on `evaluated_at`; all fixtures conform |
| Q-31 | **Closed** | §8 written line by line; ADR-0006 §5 aligned |
| Q-32 | **Closed** (documented) | §8; sweep: points never rise, bounds can |
| Q-33 | **Closed** | `IntegerString` non-negative (mutation rejected); non-schema assertions listed in testing doc §2 |
| Q-34 | **Deferred** to M1 entry (plan §2.3) | — |
| Q-35 | **Accepted** | — |
| Q-36 | **Closed** | ADR-0005 §6 excludes place names even from session storage |

### New findings (round 3)

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-37 | Medium | test | **The inward-rounding rule and `GET /v1/reference` have no normative fixture.** No fixture has a typical-range warning in an inverse unit, which is the only place the Q-28 rule shows, and there is no reference-data fixture, although the plan's goal is to reproduce fixtures "for `POST /v1/evaluations` and `GET /v1/reference`". The M1 entry criteria list only the Q-29 and Q-34 fixtures. | spec §5.2, §5.6; plan §1, §2.3; fixtures (none with an `mpg_*`/`mi_per_kwh`/`km_per_*` warning) | Add to entry criterion 3: (a) a warning fixture such as `117.61 mpg_us`, expecting `9.41`/`117.60`, plus one for `mi_per_kwh`; (b) a full `GET /v1/reference` fixture carrying the §5.6 derived values. Agent 5 has computed the expected values (`limits3.py`). |
| Q-38 | Low | process | **Conflicting ownership and timing for the Q-29 fixtures.** The resolution doc says they are "added in M1 by Agent 3". The plan §2.3 says Agent 1 adds them *before* M1 starts, through the contract-change process. `contracts/fixtures/` is owned by Agent 1 (overview §3). | M0-review-resolution.md Q-29; plan §2 | Align the resolution doc with the plan (Agent 1, before M1). |
| Q-39 | Low | plan | **Plan gates and dependencies don't match the testing doc and ADR-0002.** (a) Plan §6 omits `npm audit --omit=dev` and the secret scan, both required by testing doc §3 and ADR-0007, although M1 creates the frontend scaffold. (b) The 100 % branch-coverage gate needs a coverage tool, and the §9.3 gate uses `openapi-spec-validator` via uvx; neither is in ADR-0002, which requires a justification for additions. (c) Plan §1 says "byte for byte", but the fixtures README specifies exact **JSON** equality (key order and whitespace are not defined). | plan §1, §6, §9.3; testing doc §3; ADR-0002 | Add the missing gates. List coverage.py and openapi-spec-validator, with justification, in ADR-0002 or the M1 dependency note. Replace "byte for byte" with "exact JSON equality". |
| Q-40 | Low | architecture | The plan introduces `domain/numbers.py` and `domain/validation.py`, which are not in the overview §3 file list. Its `domain/validation.py` covers L1–L15, but L13 (decimal syntax) and L15 (body size) are API-boundary limits. Limits defined in both `api/validation.py` and `domain/validation.py` would duplicate the constants that `/v1/reference` must also expose. | plan §4.8, §5.2; overview §3; spec §5.6 | Keep one limits module in the domain as the single source of constants, used by both validators and `/v1/reference`. Assign L13 and L15 to `api`. Update the overview file list. |
| Q-41 | Low | spec / contract | The string format of the `ReferenceData` input-unit bounds is not fixed. The §5.6 text writes "117.6", "11.3", "0.5", while §5.2 says "2 dp" (and warning params use exactly 2 dp, e.g. `"117.60"`). | spec §5.2, §5.6; openapi `ReferenceData.consumption_units` | State "exactly 2 decimal places" for `ReferenceData` bounds, and pin it with the Q-37 reference fixture. |
| Q-42 | Info | security | The L15 rationale ("largest valid request ≈ 3 KiB") holds for compact JSON (3 147 bytes measured). `retrieved_at` has no `maxLength`, and JSON whitespace is unbounded, so the 16 KiB streaming cap, not the schema, is the real bound. This is acceptable. | spec §5.6 L15; openapi `Source.retrieved_at` | Optionally add `maxLength: 35` to `retrieved_at`. |

New-finding counts: **Critical 0, High 0, Medium 1** (Q-37), **Low 4** (Q-38 – Q-41), **Info 1** (Q-42).

### Verdict (round 3)

- **No Critical or High findings are open.** All 38 fixtures still match an independent oracle exactly. Every number in the limits register, including the derived and inward-rounded values and the 490 000 000 000 maximum, was recomputed and agrees. D1–D9 are applied consistently across the spec, ADR-0006, the contract and the fixtures.
- **M0 is ready for final product-owner approval** of the two remaining items: limits L1–L10/L12–L15, and the occupancy definition (§13.2). For the occupancy decision, Agent 1 should add option C and the precision notes above before the PO decides.
- **M1 entry**, in addition to plan §2: add the Q-37 fixtures, and resolve Q-38 and Q-39(a) in the plan. Q-40 – Q-42 can be handled during M1.

## Re-verification (round 4)

**Reviewer:** Agent 5 (Quality, Reliability & Security). **Date:** 2026-12-03. **Scope:** decisions D10 (zero distance rejected), D11 (low official liquid ratings), D12 (occupancy option C), the new fixtures E23–E29, X17–X23 and R01, and the documentation changes in calculation-spec §5.1, §5.2, §5.4, §5.6, §7, §8, §11.2, §12, §13, §15, ADR-0006, `contracts/openapi.yaml` and the fixtures README. Every check below was run in this round. Agent 1's generator was not read or used.

### Method (round 4)

All scripts are in the session scratchpad qa folder. They use Python 3.9, pyyaml and jsonschema 4.17 (no installs, no network, no git).

- `oracle4.py`: my round-3 oracle, changed only where the revised spec text changed. The changes are distance `0 < km ≤ 20 000`; `occupant_count` 2–8 including the driver; divisor `n` or `n − 1`; 7 table rows for occupants 2..8; §5.2 rule 1 and rule 2 in that order; the `zero_distance` warning removed; and no item validation after `too_many_items` (§5.4). Exact `Fraction` arithmetic throughout.
- `verify_fixtures4.py`: full-JSON equality for 200 fixtures, error-set equality for 422 fixtures.
- `contract_checks4.py`: ECMA-262 `$` semantics. It also rebuilds R01 independently from the spec and runs negative mutations.
- `probes4.py`: boundary probes.
- `mapping4.py`: Agent 1's claim 5. It runs my **round-3** oracle, which matched all v2/v3 fixtures in round 3, on the current requests translated back to `passenger_count = occupant_count − 1`.
- `random4.py`: 3 000 seeded random requests; oracle4 against oracle3 under the same translation, plus invariants.

### Results (round 4)

| Check | Result |
|---|---|
| Fixture reproduction, 200 | **27 / 27 match** (full JSON equality) |
| Fixture reproduction, 422 | **24 / 25 match.** **X22 does not match** (Q-43). |
| R01 (`GET /v1/reference`) | The non-currency fields are **identical** to my independent reconstruction from spec §4, §5.1–§5.3, §5.6, §7 and §11.1. That covers 8 units × 4 inward-rounded bounds, bands, bounds including `occupant_count_min/max` = 2/8, the threshold of 31, and the default. The `expected_currencies_subset` minor units are correct (EUR 2, GBP 2, JPY 0, KWD 3, USD 2, XAF 0, XOF 0), and `excluded_currencies` equals the spec §5.5 list. All 32 displayed bounds convert back inside their canonical ranges (inward property holds). |
| Leaf values compared | 4 930 (52 request fixtures) |
| Contract | 47 component schemas meta-valid; 53 distinct `$ref`s, 0 unresolved. All 27 success requests and responses are valid. All 25 problem bodies are valid. The 422 requests that are schema-valid (E4, E6, X04–X08, X14, X15, X19) are all server-side rules, as expected. R01 is valid once `currencies` is replaced by the subset. As written, with the placeholder string, it is not valid, as the README states. |
| Negative mutations | Rejected by the contract (11 of 12 on responses):<br>• 8 rows or 6 rows;<br>• a row with `occupant_count` 1 or divisor 0;<br>• the old key `contribution_by_passenger_count`;<br>• `inputs_used.occupancy.passenger_count`, or `occupant_count` 9;<br>• a `zero_distance` warning;<br>• the new warning without params;<br>• the new code used as a confidence factor.<br>Accepted: rows in descending order (Q-50).<br>On requests, `occupant_count` values 1, 9, 0, −1, `"3"`, `true` and `null`, and `passenger_count`, are all rejected. `3.0` is accepted by jsonschema (Q-35, unchanged). Distance `"0"` is schema-valid, which is correct because D10 is a server-side phase-2 rule. |
| Structural invariants (all 27 success fixtures) | Each of the following holds in every fixture:<br>• `inputs_used.occupancy` = {request count, request method, correct divisor};<br>• rows are exactly 2..8;<br>• every row divisor follows §7;<br>• the step-8 divisor, the `cost_sharing_method` assumption divisor and `inputs_used` agree;<br>• the row for the requested count equals `estimate.suggested_contribution`;<br>• no `zero_distance` code appears. |
| Spec §15 table vs fixtures | Energy cost, trip expenses, contribution, the presented contribution range and the confidence level agree for all 27 rows. Every stated occupant count and method agrees. |

**Numerical boundaries (oracle4, independently of the fixtures):**

| Probe | Result |
|---|---|
| L1 distance | `0` km, `0.000000` km and `0` mi give 422 `value_out_of_range` at `/trip/distance/value`. `0.000001` km is accepted. `20000` km is accepted; `20000.000001` km is rejected. `12427.42` mi is accepted; `12427.43` mi is rejected (agrees with §5.6). |
| L10 occupants (both methods) | 1 and 9 give 422 `value_out_of_range` at `/occupancy/occupant_count`. 2 and 8 are accepted. Divisors: including driver 2→2 … 8→8; passengers only 2→1 … 8→7. Never 0. |
| D11 at the inclusive bound | Official `2` and `2.000000` L/100 km: **no warning**, medium (the bound is inclusive, as intended). `1.999999`: `official_rating_below_typical_range` (2.00–25.00), no cap, medium. Inverse units: `50` km/L none, `50.000001` warns (4.00–50.00). `117.60` mpg_us none (canonical 2.00012), `117.61` warns (9.41–117.60). `141.24` mpg_imp none, `141.25` warns (11.30–141.24). |
| D11 lower and upper edges | Official `0.5` L/100 km is accepted with the new warning; `0.499999` gives 422 (L2 still applies, see Q-44). Official `25` none; `25.000001` gives rule 2, `consumption_outside_typical_range`, capped at low. |
| D11 scope | Measured or estimate 1.5 L/100 km → rule 2, low. Diesel and LPG official 1.5 → new warning (applies to every liquid type, as the interpretation note says). Electric official 7 kWh/100 km → rule 2, low (no electric counterpart). |
| D11 × other rules | With official 1.5 and a 32-day-old price, the level is medium. Factors are `[consumption_official_rating, energy_price_stale]` and warnings are `[official_rating_below_typical_range, energy_price_stale]`. The stale cap cannot lower an official base, so there is no conflict. With a price of 0, the warnings are `[official_rating_below…, energy_price_zero]`. With measured 1.5 and stale, there are two cap factors and the level is low (matches E25's pattern). |

**Answers to Agent 1's challenge on D11.** The interpretation is consistent with the spec text and the contract. The two typical-range warnings are mutually exclusive, so their relative order in §11.2 never matters. The new warning's position before `energy_price_stale` and `energy_price_zero` is well defined and verified. It interacts with the stale cap without conflict. What is missing is a product question, not a mechanical one: Q-44 (the hard minimum rejects some real official PHEV ratings) and Q-45 (the uncapped band can put a fair PHEV price "above range"). Q-46 and Q-47 are smaller gaps.

**Agent 1's claim 5: confirmed.** For E1–E22 I ran my round-3 oracle on the current requests with `passenger_count = occupant_count − 1`, then compared the result with the current fixtures after removing `inputs_used.occupancy`, the table and the `cost_sharing_method` params:

- **All 20 surviving success fixtures are identical**, including E20 under its new inputs.
- The `cost_sharing_method` params are identical in all 20, and so are the divisors.
- Old rows 1..7 equal new rows 2..8 (divisor and presented range) in all 20.

My round-3 oracle reproduced every v2/v3 fixture exactly, so this confirms the claim:

- 19 of the 21 prior success fixtures are unchanged.
- E20 changed only because its old input (8 passengers, divisor 8, round-3 review) is no longer valid; it now uses 8 occupants, divisor 7.
- E4 is now a 422.

On 3 000 random requests:

- 2 903 are identical to round-3 semantics under the translation.
- The other 97 differ **only** by D11 (liquid, official, canonical < 2).
- There are 0 other differences.
- Invariants hold in all 3 000: the requested row equals the headline, the divisor follows §7, presented points never increase with occupants, and D11 cases are medium with no cap factor.

**Residual-term grep** (`passenger_count`, `zero_distance`, `contribution_by_passenger`, plus wording variants, over all `*.md`, `*.yaml` and `*.json` outside `docs/reviews/`): no stale usage. The remaining hits are legitimate:

- CLAUDE.md §6 and §14 and AGENT_TEAM ("handle zero-distance trips", now handled by rejection);
- the D10 records in the spec, ADR-0006, the openapi description and the plan;
- the E4 title;
- PRODUCT_BRIEF "number of passengers, including whether the driver is counted", which D12 answers.

Inside `docs/reviews/M0-review-resolution.md`, Q-10 and Q-29 still describe `passenger_count` and the 1–8 table without a "superseded by D12" note (Q-48).

### Round-3 findings: status

| ID | Status | Evidence |
|---|---|---|
| Q-37 | **Closed** | E23 (mpg_us, 9.41–117.60) and R01 carry the inward-rounded values; R01 also pins the `mi_per_kwh` bounds. The resolution doc still says "Planned" (Q-48). |
| Q-38 | **Closed** | Resolution doc Q-29 now names Agent 1, before M1. |
| Q-39 | **Closed** | Plan §6 lists `npm audit --omit=dev`, the secret scan, `openapi-spec-validator` and `coverage.py` (ADR-0008 at M1 start). |
| Q-40 | **Closed** | `limits.py` added to the overview; L13 and L15 at the API layer (plan §4 step 8). |
| Q-41 | **Closed** | §5.6 states exactly 2 dp; R01 uses exactly 2 dp everywhere (verified). |
| Q-42 | **Accepted** | — |

### New findings (round 4)

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-43 | **Medium** (fix before M1 entry) | fixtures | **X22's expected error set is incomplete and contradicts §5.4.** The request puts `provider_id` on **three** `user_entered` sources (distance, consumption and energy price), but `expected.errors` lists only `/trip/distance/source/provider_id`. §5.4 requires one error per pointer and **all** fields' errors, compared as a set. An implementation that follows the spec fails this normative fixture, and one that passes it violates the spec. The contract agrees with the spec: it rejects all three sources. | `x22-provider-field-on-user-source.json`; spec §5.4; `verify_fixtures4.py` (oracle: 3 errors); `contract_checks4.py` (3 schema errors) | Either expect all three `{pointer, unknown_field}` pairs, or keep the single expected error and remove `provider_id` from the consumption and energy-price sources. The second option keeps the fixture focused. Agent 5 re-runs the check afterwards. |
| Q-44 | **Medium** (PO decision) | spec / product | **L2's hard minimum (0.5 L/100 km) can reject the very ratings D11 is meant to explain.** D11 exists because plug-in-hybrid official ratings fall below 2 L/100 km. To the reviewer's knowledge, some current long-range PHEVs carry WLTP combined ratings **below 0.5 L/100 km**. This is not verified in this session (no network). A user who types the official figure from the vehicle's documents then gets 422 `value_out_of_range`, with no explanation and no warning path. **Verified:** official `0.499999` L/100 km gives 422, and `0.5` gives the D11 warning. | spec §5.1, §5.6 L2, §5.2 rule 1; `probes4.py` | Agent 4 should check published official ratings (M2 research, or earlier if cheap) and bring the result to the PO. Options: lower the liquid hard minimum (for example to 0.1 L/100 km; the 490 000 000 000 output maximum is unaffected because it is driven by electric maxima); or keep 0.5 and have the UI explain the rejection and suggest switching to a measured or estimated value. Whichever option is chosen, add a fixture at the new minimum. |
| Q-45 | **Medium** (PO confirmation) | product semantics | **With D11, a typical PHEV trip can be labelled `above_range` although the driver is probably below cost.** D11 keeps the `official_rating` band (−10 %/+20 %) and medium confidence. On a long trip with a depleted battery, real liquid consumption is typically several times the rating (reviewer domain knowledge, unverified). E24 (100 km, 1.5 L/100 km, 2 occupants) presents 1.2–1.7 and labels an advertised 2.00 `above_range`. At an illustrative 6 L/100 km, the same trip's equal share would be about 5.40. The warning code is present and the label is neutral, but the headline comparison points the wrong way. That conflicts with "the result must explain the price comparison without misleading the user" (CLAUDE.md §16) and the no-accusation rule (§6). | E24; spec §5.2, §10; ADR-0006 §17 | Ask the PO to confirm D11 with E24 as the concrete example. Options, all reversible: (a) keep, and require the client to show the D11 warning next to the comparison (spec §10.3); (b) widen the upper band when rule 1 applies; (c) return the comparison with an explicit caveat code. This is a pricing-semantics decision, so the PO decides (CLAUDE.md §10). |
| Q-46 | Low | docs | The §5.2 "interpretation note (Agent 1, for product-owner confirmation)" is still worded as open, while §13.2 says "Open items: none". In particular, it is unconfirmed whether D11 should cover diesel and LPG ratings, which the implementation applies (verified). | spec §5.2, §13.2 | Record the PO's confirmation in §13.1 (D11 row) or list it in §13.2. Q-45 can be decided in the same exchange. |
| Q-47 | Low | fixtures | D11 is pinned only by E24 (1.5 L/100 km, no other warnings). No fixture covers: the inclusive bound (official exactly 2 L/100 km, so no warning); D11 in an inverse unit (inward params, e.g. `50.000001` km/L → 4.00–50.00); or D11 combined with a stale price (factor `energy_price_stale` listed, level unchanged at medium, warning order). An implementation that caps D11 cases when they are stale, or uses `≤ 2`, would pass every current fixture. | `probes4.py` (expected values computed) | Add 1–2 fixtures, for example official 2 L/100 km, and official `50.000001` km/L with a 32-day-old price. Agent 5 can supply the expected bodies from `oracle4.py`. |
| Q-48 | Low | docs | **Verification is documented before it happened.** M1 plan §2 items 2–3 say Agent 5 "re-verified them (review round 4)" and "verified them". These sentences were written before this round, and with Q-43 open they are not yet true. The resolution doc still shows Q-37 as "Planned" and describes the superseded `passenger_count` and 1–8 table (Q-10, Q-29) without a note. | plan §2; M0-review-resolution.md Q-10, Q-29, Q-37; CLAUDE.md §19 | Change the plan entries to "verified, except Q-43" until Q-43 is fixed. Add "superseded by D12" to Q-10 and Q-29, and close Q-37. |
| Q-49 | Info | test | X12 depends on the raw JSON token `3.0`. A JavaScript consumer (Agent 2's mock server and component tests) that uses `JSON.parse` turns it into `3`, so the case cannot be replayed faithfully. jsonschema also accepts `3.0` (Q-35). | X12; testing doc §2 | State in the fixtures README that X12 is a backend-only raw-body test, or have JS consumers skip it. |
| Q-50 | Info | contract | Some rules are not schema-enforced, by design: table rows in ascending order (a reversed table passes the schema), row divisor = f(occupant_count, method), and `occupant_count_min/max` in `ReferenceData` have no `minimum`/`maximum`. Testing doc §2 lists the first two as API assertions. Also, the contract and methodology stay at 1.0.0 although D10 changes semantics. openapi gives the pre-release rationale, but testing doc §5 step 3 still says `methodology_version` "is bumped if semantics changed". | `contract_checks4.py` mutations; openapi `PresentedEstimate`, `ReferenceData.bounds`; testing doc §5 | Acceptable. Optionally add a pre-release exception sentence to testing doc §5. |

New-finding counts: **Critical 0, High 0, Medium 3** (Q-43, Q-44, Q-45), **Low 3** (Q-46 – Q-48), **Info 2** (Q-49, Q-50).

### Verdict (round 4)

- **No Critical or High findings remain open** (rounds 1–4).
- D10, D11 and D12 are implemented consistently across the spec, ADR-0006, the contract, R01 and the fixtures. My independent oracle reproduces 27/27 success fixtures, R01 and 24/25 validation fixtures exactly. Agent 1's claim 5 is confirmed.
- **Before M1 entry:** fix X22 (Q-43) and correct the plan's verification statements (Q-48). Agent 5 re-checks X22 afterwards; this is a one-fixture check.
- **For the product owner** (non-blocking for M1 engine work, but should be settled before M3 presents results): Q-44 (hard minimum vs real PHEV ratings) and Q-45 (D11 comparison direction), with Q-46 recorded at the same time.
- Q-47, Q-49 and Q-50 can be handled during M1.

### Round 4 follow-up

Run on 2026-12-03 with `oracle4.py`, `verify_fixtures4.py` and `contract_checks4.py` (session scratchpad qa folder). All checks below were run in this follow-up.

| Item | Result |
|---|---|
| Q-43 (X22) | **Closed.** X22 now has `provider_id` only on `/trip/distance/source`. Oracle and fixture agree on exactly one error, `/trip/distance/source/provider_id` `unknown_field`. The contract reports one schema error, at the same source. |
| Other files unchanged | **Confirmed by content, not by bytes.** I kept no hashes from the earlier check, so I cannot confirm the byte-identical md5 claim. Instead, all 55 files were re-verified. The 52 request fixtures that existed before match the oracle again with full JSON equality (error sets for 422s), and R01 still equals my independent reconstruction. The values are therefore the same as those verified earlier in round 4. |
| E30 | **Matches** (full JSON equality). Official exactly 2 L/100 km: no warning; factors `[consumption_official_rating]`; medium; contribution 1.80, presented 1.6–2.2. Request and response are contract-valid. |
| E31 | **Matches** (full JSON equality). Diesel 50.01 km/L official, price observed 2026-10-01 (63 days before the evaluation date). Warnings: `official_rating_below_typical_range` (4.00–50.00 `km_per_l`), then `energy_price_stale` (63). Factors: official base, then stale. Level medium. Request and response are contract-valid. |
| Totals | 200: **29 / 29**; 422: **25 / 25**; R01 equal; 0 contract failures; occupancy/table/divisor invariants hold in all 29; spec §15 rows agree with all 29 success fixtures. |
| Resolutions Q-43 – Q-50 | **Agree.**<br>• Q-43, Q-47: fixed (verified above).<br>• Q-46: §13.2 item 1 lists the D11 scope.<br>• Q-48: Q-37 is closed and Q-10/Q-29 carry the D12 supersession note. The plan's verification statements are now true.<br>• Q-49, Q-50: Info items, acceptance is reasonable. The fixtures README and testing doc §5 still carry no pre-release or X12 note. That is optional. |
| Spec §13.2 | **Agree** that none of the three open confirmations blocks M0 closure. Each has a defined current rule that the fixtures pin (D11 scope: E24 and E31; L2 minimum: 0.5 L/100 km; comparison direction: E24). Changing any of them later is a reversible contract minor change with new fixtures. Q-44 and Q-45 should be decided before M3 presents results to users. |

**No Critical or High findings remain open.** Open and awaiting product-owner confirmation, none blocking M0 closure: Medium Q-44 and Q-45, plus the D11 scope confirmation from Low Q-46 (tracked in §13.2).
