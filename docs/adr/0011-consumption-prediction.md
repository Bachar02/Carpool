# ADR-0011 — Consumption prediction component

**Status:** Accepted for the local preview (product-owner instruction of 2026-12-04). Experimental. **Read the amendment: it supersedes parts of the decision.**

## Decision
1. A prediction component, separate from evaluation: `POST /v1/predictions`
   (`contracts/predictions.openapi.yaml`). Pure domain code with exact `Fraction` arithmetic; no
   floats, no network, no new runtime dependency. Methodology v1 and `openapi.yaml` are unchanged.
2. v1 model: official combined rating × route factor.
   `f(v) = a/v + b + c·v²` (v = trip average speed, km/h), fitted per powertrain on real-world data.
   - speed factor = `f(v_route) / f_ref`; `f_ref` is `0.55·f(34.1) + 0.45·f(77.7)` for `epa_label`
     (EPA city/highway weighting and cycle speeds) and `f(46.5)` for `wltp`.
   - temperature factor: piecewise linear table from the artifact, 1 at the reference temperature;
     applied only when the user gives a temperature.
   - elevation: additive physics term, generic assumed mass and efficiencies, labelled unvalidated.
3. Supported only where data exists: `petrol` and `hybrid`. Others return `unavailable`.
4. Coefficients, intervals and evaluation figures live in a versioned artifact
   `backend/data/models/route-model-v1.json`, produced by the reproducible pipeline in `ml/`
   (whose dependencies are separate from the backend's).
5. Promotion rules, fixed before training:
   - The speed curve ships only if, on held-out vehicles, it lowers MAPE against the route-blind
     baseline for that powertrain.
   - An ML model replaces it only if it lowers held-out MAE by at least 10 % for each powertrain,
     no speed or distance stratum gets worse by more than 5 %, and it uses only features the
     product has before a trip.
6. The client may feed the predicted figure into `/v1/evaluations` with basis `estimate`
   (existing −20/+20 band; **superseded by amendment 2: basis `official_rating`**). The rating-based result is shown beside it. Which one is the headline
   is a pricing-semantics decision for the product owner.

## Amendment (2026-12-05, after evaluation)
- **Hybrid is withheld.** It passes rule 1 overall (MAPE 20.53 → 19.13 %) but is worse than ignoring
  the route above 60 km/h and above 15 km. It answers `unsupported_powertrain`. Restoring it is a
  product-owner choice (`WITHHELD` in `ml/src/vedml/evaluate.py`).
- **No prediction outside the tested trips** (independent review, PR-01). Longer than
  `distance_max_km` (20.1 km), or average speed outside 13.1 to 87.9 km/h: `unavailable`,
  `outside_model_range`. Training data has 5 trips over 30 km, and official high-speed test phases
  do not support the saving the curve gave for motorway trips. This replaces clamping. Most intercity
  trips get no figure. Relaxing it needs motorway data or a product-owner decision.
- **No above/below verdict from a predicted figure.** The advertised price is compared with the
  rating-based result only; the prediction shows a cost and contribution.
- **The elevation term is removed** (the "Elevation term" section and the elevation bullet of
  decision 2 are superseded). On a real route with 781 m up and 778 m down it added 12 % from summed
  300 m samples and unvalidated constants. Climb and descent are route facts only.
- **The baseline is route-blind, not "rating only":** each held-out car's own usual consumption.
  No official rating was tested. The field is `route_blind_mape_percent`.
- **Temperature is not used:** it did not lower held-out error; the UI no longer asks for it.
- No ML model met rule 2 (best MAE gain 3.6 %). Figures: `docs/ml/evaluation-report.md`.

## Not done
Live traffic, weather lookup, live GPS tracking, OBD-II, electric and plug-in hybrid prediction.

## Artifact format (shared by `ml/` and the backend)
All numbers are strings matching `^-?[0-9]+(\.[0-9]+)?$`, except counts (integers).

```json
{"schema_version": 1, "model_id": "ved_speed_curve", "version": "1.0.0",
 "kind": "physics_informed_regression", "maturity": "experimental",
 "dataset": {"name": "...", "url": "...", "licence": "...", "retrieved_on": "YYYY-MM-DD"},
 "reference_temperature_c": "20",
 "powertrains": {
   "petrol": {
     "a": "0", "b": "0", "c": "0",
     "speed_min_kmh": "0", "speed_max_kmh": "0", "distance_max_km": "0",
     "temperature": [{"celsius": "-10", "factor": "1.10"}],
     "interval_coverage_percent": 80,
     "intervals": [{"min_distance_km": "0", "low_ratio": "0.8", "high_ratio": "1.25"}],
     "evaluation": {"route_blind_mape_percent": "0", "model_mape_percent": "0",
                    "held_out_trips": 0, "held_out_vehicles": 0}
   }
 }
}
```
- `temperature` is sorted by `celsius`; beyond the ends the end value is used and
  `temperature_outside_training_range` is reported.
- `intervals` are sorted by `min_distance_km` (first is `"0"`); use the last row not above the
  trip distance. Range = prediction × ratio.
- A speed outside `[speed_min_kmh, speed_max_kmh]` gives no prediction (amendment).
- A powertrain that fails the promotion rule is left out of `powertrains`.
- A missing or invalid file: `model_not_available`, and the rest of the app works.

## Lookup contract additions
- `Route.speed_profile` (optional): `[{speed_band, distance_km, share_percent}]`, bands
  `under_30`, `30_to_60`, `60_to_90`, `over_90` km/h from the router's modelled edge speeds (not
  traffic). Display only.
- `GET /v1/vehicles/search?market=<id>&q=<2..60 chars>` → `{"matches": [{"make","model"}]}`, at
  most 20, every whitespace-separated token must occur (case- and accent-insensitive) in
  "make model". Make-prefix matches first, then alphabetical.

## Amendment 2 (2026-12-09): product decisions, delegated to the technical lead

On 2026-12-09 the product owner delegated these pricing-semantics decisions to the technical lead
("decide as you recommend"). They close the open items of the first amendment and of the review
([prediction-review.md](../reviews/prediction-review.md), Resolution table).

| Decision | Reason |
|---|---|
| **Keep the range gate.** No figure for trips longer than `distance_max_km` or with an average speed outside `[speed_min_kmh, speed_max_kmh]`. | The training data has 5 petrol trips over 30 km and none at 80 km/h or more over 50 km. Official test phases contradict the saving the curve gave for fast trips (review PR-01). No figure is better than an unsupported one. Relaxing it needs motorway fuel data. |
| **The headline stays rating-based.** | The rating-based estimate has a documented method, band and disclosure (calculation spec §5.3). The predicted figure has no measured error against official ratings. |
| **No above/below verdict from the predicted figure.** The advertised price is compared with the rating-based result only. | A verdict from an unvalidated figure could call a fairly priced offer "above" (review PR-01 table); CLAUDE.md §6 and §25 forbid unsupported accusations. |
| **The predicted figure keeps the official-rating band (-10/+20 %)** until validation data exists. It is sent to `/v1/evaluations` with basis `official_rating`, never `estimate`. | It is the rating times a route factor, so it inherits the rating's known gap to real use; switching to `estimate` lowered the band and dropped the understatement note (review PR-04). To be revisited with fill-to-fill data ([validation log](../ml/validation-log.md)) or the rating-gap study. |
| **French ratings use the upper bound of the WLTP range**, labelled "upper value of the published range". | Cautious for drivers: real consumption is usually above the WLTP figure (published EU gap about 20 % for petrol), so the upper bound understates the cost less. The label says which bound is used (review PR-06). |
| **Hybrid prediction stays withheld.** | On held-out vehicles the hybrid curve is worse than ignoring the route above 60 km/h and above 15 km, the strata closest to carpool trips, and has almost no advantage left if the router is 20 % optimistic (evaluation report §3, §5). |

Follow-up from the M4a re-review ([prediction-rereview.md](../reviews/prediction-rereview.md)):

| Decision | Reason |
|---|---|
| **The predicted figure always shows Low confidence** (RR-02). | Its error against official ratings has never been measured. Under basis `official_rating` the evaluation would give it the same level as the headline, which would present unvalidated output as equally reliable. |
| **The second evaluation carries no advertised price.** | No verdict is drawn from it, so nothing should compute one. |
| **No change for predicted figures below the typical rating range** (RR-03). | Such figures need a petrol rating near 2 L/100 km; hybrid and plug-in hybrid are not predicted, so this does not occur in supported cases. Accepted as a low-severity wording issue. |

These are recorded as the lead's decisions under delegation; the product owner may reverse any of
them. The review's open items PR-13 and PR-14 are handled in the M4a re-review
([prediction-rereview.md](../reviews/prediction-rereview.md)).
