# Consumption prediction: second independent review of the fixes (Agent 5)

Date: 2026-12-09. Branch `m4/trust-and-i18n`, HEAD `da29cc4` plus the uncommitted change to
`frontend/src/features/prediction/useRouteAdjusted.ts` (basis `official_rating`). Scope: PR-01 to
PR-12 of [prediction-review.md](prediction-review.md), checked against
[ADR-0011 amendment 2](../adr/0011-consumption-prediction.md). PR-13 and PR-14 are not covered here.

## Verdict

**The fixes hold, but the amendment 2 switch is not complete.** The backend gate, the precedence
and the hard-range rejection are correct at every boundary I tried. Every predicted figure the
evaluator receives is accepted, and the result matches the independent oracle. The panel draws no
verdict. Switching the basis to `official_rating` restored the -10/+20 % band and the backend
understatement note as intended. It also left one stale sentence (RR-01), raised the experimental
figure's confidence badge from Low to Medium (RR-02), and changed how a very low predicted figure
is described (RR-03). The documents that describe the second evaluation still say `estimate`
(RR-04). None of these is critical. RR-01 and RR-04 are wording fixes. RR-02 is a
pricing-semantics question that amendment 2 does not answer.

## Outcome per finding

| ID | Outcome | Evidence |
|---|---|---|
| PR-01 | **Verified** | Gate `prediction.py:290-297`: inclusive at 20.1 km, 13.1 and 87.9 km/h, and no figure for 20.100001 km, 87.901 or 130 km/h. `supported_range` equals the artifact. No consumption, energy, range, rating or factors in an unavailable answer. The panel shows no verdict even when the second evaluation's result says `above_range` (fixture E3). Residual: the second request still carries `advertised_price` (`useRouteAdjusted.ts:26-37`), so the backend computes a position that the panel then ignores (live probe: `above_range`). Suggested defence in depth: drop `advertised_price` from the second request. |
| PR-02 | **Verified** | The response has `route_blind_mape_percent` and no `rating_only` text. The panel says "ignoring the route and using each car's own usual consumption". |
| PR-03 | **Verified (moot)** | Outside the range there is no figure. The reason and "Tested trips: up to 20.1 km … 13.1 to 87.9 km/h" are outside `<details>`. |
| PR-04 | **Partial** | Basis `official_rating` (`useRouteAdjusted.ts:35`) gives `range_basis` -10/+20 and `official_rating_may_understate` for all 60 predicted figures of a 70-request grid (7 ratings × 5 routes × 2 cycles; the other 10 answer `outside_model_range`), each also equal to the oracle's full body. The understatement text appears **once** in the panel: `Costs` renders warnings and limitations but not assumptions (`RouteAdjustedPanel.tsx:172-190`), so the backend note and the panel's own sentence (`:235-243`) never both appear. Open: RR-01, RR-02, RR-03. |
| PR-05 | **Verified, with a residual** | The UI shows no percentage ("Trip variation: …" with the explanation). The API and contract still return `range.coverage_percent: 80` with no caveat (`predictions.openapi.yaml:109-114`), so another client could show the old claim. Suggested: describe the field in the contract as the training-data coverage of one car's own trips, not of the trip cost. |
| PR-06 | **Verified, with residuals** | For `wltp` (market `fr`) the panel says "For this market it is the highest value of the published range, where the dataset gives a range". There is no such sentence for `epa_label` (`us`). Residuals: (a) the sentence is keyed on the cycle, not on the data source (`RouteAdjustedPanel.tsx:237`). A future WLTP market with single values would get it wrongly. (b) The figure itself is still introduced as "Official rating: X" (`en.json` `prediction.rated`). Amendment 2 asks for the label "upper value of the published range". (c) `docs/data/lookup-snapshots.md:78` still says the choice "needs a product-owner decision". |
| PR-07 | **Partial** | The original items are fixed: the ADR amendment records the elevation removal, `backend/README.md:9` says petrol only, the spec has no "very large ascent", and `en.json` has no elevation factor. New drift from amendment 2 (RR-04). |
| PR-09 | **Verified** | `VehicleSearch.tsx:54-59` scrolls the active option with `{block: 'nearest'}` on each move. My test checks the element and the options on all 8 moves. The earlier review test only checked that the function was called. |
| PR-10 | **Verified** | `plan.ts:125-128`: no request for duration 0 or distance `0.00`, and no panel. The backend still answers 422 for distance `0`, `0.0` and duration 0. |
| PR-11 | **Verified** | `prediction.py:322-324`. 90 L/100 km at 18 km/h, 60 at 13.1 km/h, 0.5 at 77 km/h and 0.55 at 87.9 km/h all give `outside_model_range` with `supported_range` (spec, availability row 5). Edges 100 at 46.5 km/h (gives 100.00), 0.56 at 87.9 km/h and 52 at 13.1 km/h are predicted and accepted by `/v1/evaluations`. |
| PR-12 | **Verified** | With the committed model, hybrid (any cycle), diesel+`none` and plug-in hybrid give `unsupported_powertrain`, and petrol+`none` gives `needs_official_rating`. With an invalid artifact, petrol and hybrid with `wltp` give `model_not_available`, petrol and hybrid with `none` give `needs_official_rating`, and diesel gives `unsupported_powertrain`. All match spec §Availability. |

The earlier review's xfails are now ordinary passing tests: no `xfail` remains in
`test_prediction_review.py` and no `it.fails` remains in `routeAdjusted.review.test.tsx`. Two of
them are weak. `test_predicted_figure_is_usable_by_the_evaluator` asserts nothing when the answer
is `unavailable`, which it is for all three of its cases. The PR-09 test only checks that
`scrollIntoView` was called. My tests cover both points more strictly.

## New findings from the amendment 2 switch

| ID | Severity | Finding | Suggested fix |
|---|---|---|---|
| RR-01 | Medium | `en.json` `prediction.costRange` says "These cost ranges come from the evaluation's allowance for an **estimated** consumption", but the second evaluation now uses the official-rating allowance (-10/+20). Shown live in the panel. Test: `routeAdjusted.rereview.test.tsx` RR-01 (`it.fails`; run as a normal test, it fails on that sentence). | Example wording: "These cost ranges use the same allowance as an official rating (10 % lower to 20 % higher consumption), not the trip variation." No existing test asserts the sentence. Update the other locale files too. |
| RR-02 | Medium (pricing semantics) | The experimental figure now gets **Medium confidence**, the same as the rating-based headline. Under `estimate` it was Low. The badge appears in the panel (`RouteAdjustedPanel.tsx:191`). The result's confidence factor is `consumption_official_rating` ("The consumption is an official rating"), which is not true of a predicted figure. That text is not rendered in the panel today. Live probe: predicted 1.90 from rating 2.1 gives `medium` with `official_rating`, and `low` with `estimate`. Amendment 2 decides the band and the note but says nothing about confidence. | Lead decision. Either do not show a confidence badge for the experimental figure, or state in amendment 2 that it inherits the rating's Medium, and why. |
| RR-03 | Low | A predicted figure below 2 L/100 km from a rating at or above 2 now gets `official_rating_below_typical_range`, which says "The official rating used is below the typical range… common for plug-in hybrids". It does not lower confidence (D11 rule 1). The rating is not below the range, and plug-in hybrids never get a prediction. Under `estimate` it was `consumption_outside_typical_range` with confidence capped at Low. Rare in practice (it needs a rating of about 2.2 or less). | Suppress that warning in the panel, or treat a predicted figure outside the typical range as `outside_model_range` in the domain. |
| RR-04 | Low (docs) | These still say the predicted figure is sent with basis `estimate`: `docs/domain/prediction-spec.md:54` ("Use of the figure"), the `contracts/predictions.openapi.yaml:8` description, and ADR-0011 decision 6 (`:26`). Amendment 2 does not explicitly supersede decision 6, and the ADR status line still says "Read the amendment" (singular). | Update the spec and the contract description to `official_rating`. Mark decision 6 as superseded by amendment 2. |

Hybrid withheld, the range gate, rating-based headline and no verdict from the predicted figure all
match amendment 2.

## What I ran (actual results)

Backend, from `backend/`:

- `uv run pytest tests/verification/test_prediction_rereview.py tests/verification/test_prediction_review.py -q -p no:cacheprovider`
  gave **55 passed in 3.80s**.
- `uv run pytest tests/verification/test_oracle_units.py -q -p no:cacheprovider` gave **1 failed,
  48 passed**. The failure is `test_verification_code_never_imports_the_application[test_prediction_rereview.py]`.
  This is expected: my file imports the seam (`carpool_eval.main`, `carpool_eval.config`) like
  `test_prediction_review.py`, and only the lead may add it to `BLACK_BOX_MODULES`.
- `uv run ruff check` and `uv run ruff format --check` on the new file: clean, after one comment was
  reworded for ERA001. `uv run mypy` on the new file: no issues.
- Live probes went through the in-process TestClient (scratchpad scripts). No server was started,
  and there were no Photon or Valhalla calls.

Frontend, from `C:\projects\carpool-app\frontend`:

- `npx vitest run src/features/prediction` on the first complete version of my file gave **3 files,
  25 passed, 1 expected fail**.
- `RR-01` run as a normal test failed on `not.toHaveTextContent('allowance for an estimated consumption')`,
  as intended. The `it.fails` marker was then restored.
- I then fixed type and lint errors in my test file (helper types, no client arithmetic).
- Final run, after the concurrent i18n work had added its locale files:
  `npx vitest run src/features/prediction` gave **3 files, 25 passed, 1 expected fail** (RR-01).
- `npx eslint` and `npx prettier --check` on my file: clean.
- `npx tsc -b --noEmit` exits 2, but no error is in my file or in `features/prediction`. The errors
  are in `src/i18n/languageSwitch.test.tsx` and `src/i18n/translations.test.ts`, which belong to
  another agent's concurrent work.

## Not verified

The full backend and frontend suites. Browser rendering, screen readers, RTL and the non-English
wording of the prediction strings. The understatement and upper-value sentences in other locales.
Whether the vehicle card outside the panel labels the French upper bound (outside this scope).
Real-world accuracy of any predicted figure. PR-13 and PR-14.

## PR-13 and PR-14

Handled by the technical lead; see below.

### Technical lead (2026-12-09)

- **PR-14, announcements:** fixed. The arrival of a route-adjusted result is announced through the results status region, which is always mounted (`EvaluationPage.tsx`, `PredictionAnnouncement`: "Route-adjusted estimate ready." or "No route-adjusted figure for this trip."). "No matching make and model" is now announced by the vehicle search's always-mounted hidden status region; the visible paragraph no longer carries `role="status"`. Not tested with a screen reader; covered by the Agent 5 accessibility audit.
- **PR-14, independence check:** fixed. `test_verification_code_never_imports_the_application` follows imports of `tests.*` helpers transitively, including relative imports (`test_independence_check_follows_indirect_imports`). The helper `tests/api/lookup_support.py` now imports `Timing` from the composition seam (`carpool_eval.main` declares it in `__all__`, being part of `create_app`'s signature) instead of `carpool_eval.adapters.http`.
- **PR-13:** stays a documented limitation (methodology §6). The raw VED data is not in this environment, so the bias cannot be quantified; the 5 % gap rule bounds it at roughly 5 % per trip.
- **RR-01:** fixed in en, fr and ar. **RR-02, RR-03:** decided in ADR-0011 amendment 2 (Low confidence always; RR-03 accepted). **RR-04:** fixed (spec, contract description, ADR decision 6). Residual: the advertised price is no longer sent with the second evaluation.
