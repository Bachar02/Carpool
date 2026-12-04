# ADR-0011 — Consumption prediction component

**Status:** Accepted for the local preview (product-owner instruction of 2026-12-04). Experimental.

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
   - The speed curve ships only if, on held-out vehicles, it lowers MAPE against the rating-only
     (route-blind) baseline for that powertrain.
   - An ML model replaces it only if it lowers held-out MAE by at least 10 % for each powertrain,
     no speed or distance stratum gets worse by more than 5 %, and it uses only features the
     product has before a trip.
6. The client may feed the predicted figure into `/v1/evaluations` with basis `estimate`
   (existing −20/+20 band). The rating-based result is shown beside it. Which one is the headline
   is a pricing-semantics decision for the product owner.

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
     "evaluation": {"rating_only_mape_percent": "0", "model_mape_percent": "0",
                    "held_out_trips": 0, "held_out_vehicles": 0}
   }
 }
}
```
- `temperature` is sorted by `celsius`; beyond the ends the end value is used and
  `temperature_outside_training_range` is reported.
- `intervals` are sorted by `min_distance_km` (first is `"0"`); use the last row not above the
  trip distance. Range = prediction × ratio.
- A speed outside `[speed_min_kmh, speed_max_kmh]` is clamped and reported.
- A powertrain that fails the promotion rule is left out of `powertrains`.
- A missing or invalid file: `model_not_available`, and the rest of the app works.

## Elevation term (backend constants, documented assumptions)
Mass 1500 kg plus 75 kg per occupant (default 1 occupant); g = 9.81; fuel energy 32 MJ/L;
tank-to-wheel efficiency on climbs 0.30 (petrol, hybrid); share r of descent energy credited
0.3 (petrol) or 0.5 (hybrid). Extra litres =
`m·g·(ascent − r·descent) / (0.30 · 32e6)`. The total is never below 70 % of the pre-elevation
value. These are engineering assumptions, not validated.

## Lookup contract additions
- `Route.speed_profile` (optional): `[{speed_band, distance_km, share_percent}]`, bands
  `under_30`, `30_to_60`, `60_to_90`, `over_90` km/h from the router's modelled edge speeds (not
  traffic). Display only.
- `GET /v1/vehicles/search?market=<id>&q=<2..60 chars>` → `{"matches": [{"make","model"}]}`, at
  most 20, every whitespace-separated token must occur (case- and accent-insensitive) in
  "make model". Make-prefix matches first, then alphabetical.
