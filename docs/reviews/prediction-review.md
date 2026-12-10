# Consumption prediction: independent review (Agent 5)

Date: 2026-12-05. Branch `feature/route-prediction`, uncommitted working tree.

## Verdict

**Not ready to show route-adjusted costs or labels to users.** The backend arithmetic, input validation, logging and stale-result handling held up, and the headline held-out figures reproduce. The problem is what the product does with the model: it applies a fit made on short urban trips to carpool trips it has no data for, turns it into a second contribution and an above/below label, and describes the evidence as something it is not.

## Recommendation on long and fast trips

**Do not show a prediction when `distance > distance_max_km` (20.1 km) or the average speed is above `speed_max_kmh` (87.9 km/h).** Answer `unavailable` with a new reason such as `trip_outside_model_range` (contract change, technical lead; wording and scope, product owner). No figure, no second contribution, no label. This hides the feature for nearly all carpool trips. That is the accurate description of what the data supports. A warning is not enough, because the figure is not merely uncertain there: the available outside evidence points the other way (PR-01).

## Findings

| ID | Severity | Summary |
|---|---|---|
| PR-01 | Critical | Unsupported extrapolation drives a second cost range and an above/below label |
| PR-02 | High | UI says the model was compared with "the rating alone"; no rating was used |
| PR-03 | High | Out-of-range warnings are hidden in collapsed details |
| PR-04 | High | Switching to basis `estimate` lowers the band and drops the understatement disclosure |
| PR-05 | High | "Meant to cover 80% of similar trips" is not supported around rating × factor |
| PR-06 | Medium | French upper-bound rating is shown as "Official rating" |
| PR-07 | Medium | ADR, spec and README contradict the implementation |
| PR-09 | Medium | Vehicle search: keyboard highlight leaves the visible list |
| PR-10 | Low | Zero-length route gives a failure with a retry that cannot succeed |
| PR-11 | Low | Unbounded output can be rejected by the evaluator |
| PR-12 | Low | Availability precedence differs from the specification |
| PR-13 | Low | Pipeline counts fuel on rows that add no distance |
| PR-14 | Low | Some announcements may be missed; independence check is direct-import only |

PR-08 (reference anchoring never evaluated) is part of PR-01.

### PR-01 Critical: extrapolation

`backend/src/carpool_eval/domain/prediction.py:302-341`, `frontend/src/features/prediction/useRouteAdjusted.ts`, `RouteAdjustedPanel.tsx` (`Costs`).

Petrol training support (recomputed from `trips.csv`, 14,932 trips, 193 vehicles):

| | trips | vehicles |
|---|---|---|
| over 20 km | 162 | 35 |
| over 30 km | 5 | 4 |
| over 50 km | 1 | 1 |
| 100 km/h average or more | 17 | 15 |
| 80 km/h or more **and** 50 km or more | 0 | 0 |

- Speed is clamped, so every trip averaging 88 km/h or more gets the same factor: -9.5 % (WLTP) or -11.6 % (EPA label). 90, 100 and 130 km/h give an identical figure.
- Outside check, ADEME Car Labelling (same file as the lookup snapshot, SHA-256 `3e1c2536...`): the official WLTP extra-high phase divided by combined, petrol non-hybrid, has median **0.99** (lower bounds, n = 1483) and **1.03** (upper bounds, n = 1514). Only 4.5 % and 2.5 % of variants are below 0.905. For these cars, fast driving does not support a 9.5 % saving. This is a test-cycle comparison, not real motorway data.
- The training data cannot see this: the fitted `c` is tiny (curve minimum at 85 km/h, +7 % at 130 relative to 88 even without clamping).
- The anchoring to `f_ref` was never evaluated (no vehicle has a rating). EPA label values are adjusted from more than the two cycles whose average speeds are used; model city/highway contrast is 1.23 against an EPA median of 1.37.
- A trip average also hides the speed mix, and the router's no-traffic bias is unmeasured.
- Live result, 150 km, 100 km/h, WLTP 6.5, EUR 1.80/L, 3 occupants including driver:

| advertised | rating-based (5.2 to 7.1) | route-adjusted (4.2 to 6.4) |
|---|---|---|
| 5.00 | below | within |
| 6.50 | within | **above** |
| 7.00 | within | **above** |

A driver asking a price the rating-based estimate calls within range is shown as "above" (CLAUDE.md sections 6 and 25: no unsupported accusations).

Fix: the recommendation above. Until then, at least remove the second evaluation and any label when a range limitation is present.

### PR-02 High: false comparison claim

`frontend/src/i18n/messages/en.json` `prediction.evaluation`: "... {model}% with this model and {rating}% using the rating alone." Vehicles are anonymised and no official rating enters the evaluation. The 14.54 % baseline is each vehicle's **own median consumption from its other days** (`ml/src/vedml/evaluate.py:25-43, 173-176`, factor = 1). I reproduced 14.54 % that way. The field name `rating_only_mape_percent` (contract, artifact) and ADR-0011 rule 1 carry the same mistake.

Fix: "... compared with always using that car's own average from other days", and say the test trips were short (99 % under about 20 km) and urban. Rename the field. Update `routeAdjusted.test.tsx`, which asserts the current sentence. Review test: `routeAdjusted.review.test.tsx` PR-02.

### PR-03 High: warnings hidden

`RouteAdjustedPanel.tsx`: `speed_outside_training_range` and `distance_outside_training_range` appear only inside the closed `<details>`. Visible by default are the figure, contribution, label and "Driving speeds on this route: 9.5% less fuel", next to "Average modelled speed: 100.0 km/h" although 87.9 was used. The only visible hint is "No measured trip variation is available". Fix: moot if PR-01 is adopted; otherwise show range limitations above the figure. Review test: PR-03.

### PR-04 High: band and disclosure change

The prediction is `official rating × factor`, so it keeps the rating's own gap to real use (methodology section 6.3: about 20 % for recent EU petrol cars). Sending it as `estimate` replaces the approved official-rating band of -10/+20 % with -20/+20 % (calculation-spec section 5.3) and removes `official_rating_may_understate` (confirmed live). The panel also lacks the `comparison.aboveContext` sentence about vehicle costs, while the vehicle card says real consumption is often higher than the rating. This is user-facing pricing semantics: **product-owner decision**. Suggested: no label from a predicted figure, and keep the understatement note.

### PR-05 High: interval wording

`en.json` `prediction.range` says the interval is "meant to cover 80% of similar trips". Methodology section 6.4 and report section 7 say the intervals assume the vehicle's own average is known, real coverage around a rating-based prediction is "well below 80 %", and they "must not be presented as the uncertainty of the user's trip cost". The `range.explain` sentence does not undo the 80 % claim. Fix: drop the percentage, or drop the range until it is measured around ratings.

### PR-06 Medium: French upper bound

`backend/scripts/build_lookups.py:233-239` stores the maximum of the WLTP range. In the ADEME file all petrol and hybrid rows with both bounds differ, median 12.9 %, 90th percentile 19.9 %, maximum 31.2 %. The variant label says "upper value", but the panel says "Official rating: X" and the factor is described as a change from it. Fix: say "upper value of the published range" wherever the figure is shown as the rating; the choice of bound stays an open product-owner decision (`docs/data/lookup-snapshots.md`).

### PR-07 Medium: documentation

- `docs/adr/0011-consumption-prediction.md`: the amendment does not mention that the elevation term was removed. Decision 2 and "Elevation term" still describe it, while the specification and methodology cite the amendment for its removal.
- `backend/README.md` says predictions cover petrol **and hybrid**. Hybrid is withheld.
- `docs/domain/prediction-spec.md` Limitations, third bullet, still mentions "very large ascent".
- `en.json` keeps an unused-by-backend elevation factor and limitation text (harmless).

### PR-09 Medium: vehicle search keyboard use

`frontend/src/features/vehicle/VehicleSearch.tsx:60-72` with `.place__list` (`max-block-size: 18rem; overflow-y: auto`) and up to 20 options of at least 2.75rem. Nothing scrolls the `aria-activedescendant` option into view, so after about six presses a sighted keyboard user selects blind (WCAG 2.4.7). Fix: `scrollIntoView({ block: 'nearest' })` on change of the active option. Review test: PR-09.

### Low

- **PR-10** `plan.ts`: a route with distance 0 or duration 0 is still sent; the backend answers 422 (confirmed for both) and the panel offers a retry. Treat as not applicable.
- **PR-11** Rating 90 on a 2 km crawl predicts 170.92 L/100 km, rating 0.5 on a fast trip predicts 0.45; both are rejected by `/v1/evaluations` (confirmed live). The UI then says the cost "could not be calculated" and offers a retry. Strict xfail test.
- **PR-12** `hybrid` with `rating_cycle: none` answers `needs_official_rating`; the specification table checks powertrain omission first. Align one of them. Strict xfail test.
- **PR-13** `ml/src/vedml/extract.py:82-109`: fuel is integrated over every step of 10 s or less, distance only over steps with a speed reading. The 5 % gap rule bounds the per-trip upward bias at roughly 5 %. From code reading; not quantified (needs raw data).
- **PR-14** "No matching make and model" is a live region created together with its text, and the arrival of a prediction is not announced. Not tested with a screen reader. Separately, `test_oracle_units` checks direct imports only: `tests/api/lookup_support.py`, used by the route-first review, imports `carpool_eval.adapters.http.Timing`.

## Checked and found sound

- **Leakage:** none found. Folds are split by vehicle; curve and ML fits use training vehicles only; the held-out level uses other days of the same vehicle, identically for the baseline; intervals come from out-of-fold ratios. Temperature and hybrid decisions were made on held-out results, a small selection effect that is disclosed for hybrid.
- **Numbers:** cleaning re-implemented from the rules gives 14,932 trips and 193 vehicles; baseline MAPE 14.54 %; the shipped coefficients give 9.77 % (report 9.78 % from fold models). The work-directory artifact equals the committed one.
- **Fuel formulas:** MAF, trim, AFR, density and load-to-MAF units are consistent. No error beyond PR-13.
- **Backend:** 9 of 9 predictions recomputed exactly without application code. Wrong types, huge integers, deep or duplicate-key JSON, surrogates, oversize bodies and bad query parameters give 4xx, no 500. No client text in request logs; the server runs without an access log. Vehicle search averaged at most about 20 ms for adversarial queries on the local machine.
- **Frontend:** a pending prediction is aborted by a new submission and a late answer is not shown; no call for an overridden figure, a typed distance or after an energy-type change. Plug-in hybrids get `unsupported_powertrain`; `Costs` also withholds their label.
- **Earlier interrupted edit:** adding `test_lookups_route_first_review.py` to the black-box list is correct and sufficient (`test_oracle_units.py` passes). Without it that committed file fails the import check.

## What was run

- Own scripts in the session scratchpad over `trips.csv`/`results.json` and the ADEME CSV (downloaded once, new empty directory, run with `python -I`).
- Own backend on 127.0.0.1:8765 for live probes, then stopped. No Photon or Valhalla calls.
- `pytest` on `test_prediction_review.py`, `test_oracle_units.py`, `test_lookups_route_first_review.py`: 104 passed, 3 expected failures (before a format-only change; the first two rerun after it: 69 passed, 3 xfailed). `ruff check` and `ruff format` on `tests/verification`; `mypy` on the new test.
- `vitest` on `routeAdjusted.review.test.tsx`: 3 passed, 3 expected failures; each expected failure was also run as a normal test and failed on its intended assertion. `eslint`, `prettier --check`, `tsc -b --noEmit`: no errors.

Review files: `backend/tests/verification/test_prediction_review.py` (new), `test_oracle_units.py` (one list entry), `frontend/src/features/prediction/routeAdjusted.review.test.tsx` (new). No product code changed. No commits.

## Not verified

Full suites, coverage and audits (run by the lead); VED raw extraction and the pipeline re-run; real motorway fuel data; router speed bias; EPA and WLTC cycle average speeds against a primary source; browser rendering, screen readers and contrast; the ADEME upper-bound effect after snapshot de-duplication (figures are over source rows).

## Resolution (technical lead, 2026-12-05)

| ID | Outcome |
|---|---|
| PR-01 | Adopted: `outside_model_range` outside the tested trips. In addition, no above/below verdict is drawn from any predicted figure. **For product-owner confirmation.** |
| PR-02 | Fixed: wording, and the field is now `route_blind_mape_percent`. |
| PR-03 | Moot after PR-01: there is no figure to warn about. |
| PR-04 | Partly: the understatement note is shown and no verdict is drawn. The `estimate` band (-20/+20 %) is unchanged: **product-owner decision**. |
| PR-05 | Fixed: no coverage percentage is claimed. |
| PR-06 | Disclosed in the panel. The choice of bound stays a **product-owner decision**. |
| PR-07 | Fixed. |
| PR-09 | Fixed. |
| PR-10 | Fixed. |
| PR-11 | Fixed: an unusable result is `outside_model_range`. |
| PR-12 | Fixed. |
| PR-13 | Open: recorded as a limitation (methodology §6). |
| PR-14 | Open. |

The fixes were verified by the lead's test runs, not by a second independent review.

