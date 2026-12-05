# Route consumption model: evaluation report (v1.0.0)

Run on 2026-12-04 with `ml/` on VED. Method and limits: [methodology.md](methodology.md). All figures are **held-out vehicles**, with the vehicle's level estimated from its other days, so they measure **how well the route effect is captured**, not how accurate rating × factor is for a user's car. "Route-blind" is each car's own usual consumption with the route ignored; no official rating is involved. MAE, RMSE and bias are in L/100 km; bias = predicted minus actual.

## 1. Verdicts (ADR-0011 rules, applied as written)

| | Petrol | Hybrid |
|---|---|---|
| Held-out trips / vehicles | 14,932 / 193 | 3,142 / 76 |
| Rule 1: speed curve lowers MAPE against route-blind | **Yes**, 14.54 to 9.78 % | **Yes, narrowly**, 20.53 to 19.13 % |
| 95 % interval of the MAPE gain (vehicle bootstrap) | 4.4 to 5.1 points | 0.8 to 2.0 points |
| Temperature added (own rule: must lower MAPE) | No (9.79 against 9.78) | No (19.21 against 19.13) |
| Rule 2: ML lowers MAE by at least 10 % | No (best 1.6 %) | No (best 3.6 %) |

**Result:** the speed curve passes rule 1 for petrol and hybrid. No ML model replaces it.

**Lead decision after this evaluation:** only petrol is in the shipped artifact. Hybrid is withheld (ADR-0011 amendment), because it is worse than ignoring the route on faster and longer trips (§3). The hybrid columns below describe the evaluated curve, which the product does not use.

## 2. Overall

| Model | Petrol MAE | RMSE | MAPE % | Bias | Hybrid MAE | RMSE | MAPE % | Bias |
|---|---|---|---|---|---|---|---|---|
| Route-blind | 1.651 | 2.415 | 14.54 | -0.36 | 1.068 | 1.473 | 20.53 | -0.08 |
| Speed curve (shipped) | 1.062 | 1.460 | 9.78 | -0.09 | 0.962 | 1.319 | 19.13 | -0.01 |
| Speed curve + temperature | 1.062 | 1.459 | 9.79 | -0.09 | 0.974 | 1.329 | 19.21 | -0.04 |
| HistGradientBoosting | 1.049 | 1.446 | 9.72 | -0.07 | 0.949 | 1.293 | 18.71 | -0.04 |
| Random forest | 1.045 | 1.433 | 9.69 | -0.06 | 0.927 | 1.266 | 18.29 | -0.04 |
| Curve on 1 km segments + temperature (see §6) | 1.060 | 1.463 | 9.73 | -0.09 | 0.960 | 1.313 | 18.88 | -0.04 |

## 3. Strata (MAE / MAPE %)

### Petrol

| Stratum (trips) | Route-blind | Speed curve | Curve + temp | HGB | Random forest |
|---|---|---|---|---|---|
| Speed under 30 km/h (4,212) | 2.67 / 17.8 | 1.28 / 9.4 | 1.29 / 9.4 | 1.27 / 9.3 | 1.25 / 9.2 |
| 30 to 60 (9,545) | 1.22 / 12.7 | 1.00 / 10.1 | 1.00 / 10.1 | 0.99 / 10.0 | 0.99 / 10.0 |
| 60 to 90 (1,053) | 1.47 / 17.7 | 0.76 / 9.0 | 0.76 / 9.0 | 0.77 / 9.1 | 0.75 / 8.9 |
| Over 90 (122) | 1.48 / 17.8 | 0.74 / 8.5 | 0.71 / 8.2 | 0.75 / 8.6 | 0.76 / 8.7 |
| Distance 1 to 3 km (4,397) | 2.25 / 18.0 | 1.43 / 12.3 | 1.43 / 12.3 | 1.40 / 12.3 | 1.39 / 12.3 |
| 3 to 8 (7,775) | 1.43 / 13.3 | 0.96 / 9.2 | 0.96 / 9.2 | 0.95 / 9.1 | 0.95 / 9.1 |
| 8 to 15 (2,222) | 1.33 / 12.3 | 0.81 / 7.6 | 0.81 / 7.6 | 0.79 / 7.4 | 0.79 / 7.4 |
| Over 15 (538) | 1.25 / 13.3 | 0.66 / 6.8 | 0.66 / 6.9 | 0.66 / 7.0 | 0.65 / 6.8 |
| Below 0 degC (708) | 1.49 / 12.5 | 1.02 / 8.9 | 1.02 / 9.0 | 0.97 / 8.8 | 0.97 / 8.6 |
| 0 to 10 (1,594) | 1.52 / 13.7 | 0.96 / 9.0 | 0.96 / 9.1 | 0.96 / 9.1 | 0.96 / 9.0 |
| 10 to 20 (1,314) | 1.50 / 14.2 | 0.99 / 9.8 | 0.97 / 9.5 | 0.96 / 9.4 | 0.97 / 9.5 |
| 20 and up (2,377) | 1.72 / 15.1 | 1.07 / 10.0 | 1.06 / 10.0 | 1.06 / 9.9 | 1.05 / 9.7 |
| Temperature missing (8,939) | 1.69 / 14.7 | 1.09 / 10.0 | 1.10 / 10.0 | 1.08 / 9.9 | 1.08 / 9.9 |

### Hybrid

| Stratum (trips) | Route-blind | Speed curve | Curve + temp | HGB | Random forest |
|---|---|---|---|---|---|
| Speed under 30 km/h (322) | 1.95 / 26.0 | 1.24 / 20.6 | 1.30 / 21.2 | 1.29 / 20.4 | 1.29 / 21.4 |
| 30 to 60 (2,355) | 1.02 / 21.4 | 0.97 / 20.1 | 0.97 / 20.1 | 0.96 / 19.9 | 0.93 / 19.2 |
| 60 to 90 (414) | **0.70 / 12.3** | 0.72 / 12.6 | 0.74 / 12.9 | 0.67 / 11.8 | 0.66 / 11.7 |
| Over 90 (51) | **0.74 / 11.6** | 1.01 / 16.9 | 0.94 / 15.7 | 0.65 / 10.2 | 0.61 / 9.8 |
| Distance 1 to 3 km (1,092) | 1.37 / 27.2 | 1.21 / 25.5 | 1.22 / 25.6 | 1.20 / 25.1 | 1.19 / 24.7 |
| 3 to 8 (1,536) | 0.96 / 18.4 | 0.87 / 16.8 | 0.88 / 16.8 | 0.86 / 16.7 | 0.84 / 16.1 |
| 8 to 15 (412) | 0.76 / 13.1 | 0.70 / 12.3 | 0.72 / 12.6 | 0.67 / 11.5 | 0.65 / 11.2 |
| Over 15 (102) | **0.72 / 11.4** | 0.80 / 13.5 | 0.80 / 13.5 | 0.64 / 10.2 | 0.64 / 10.5 |
| Below 0 degC (249) | 1.15 / 17.1 | 0.92 / 14.4 | 0.91 / 15.0 | 0.93 / 15.2 | 0.91 / 14.6 |
| 0 to 10 (574) | 0.96 / 18.4 | 0.88 / 17.4 | 0.90 / 18.7 | 0.92 / 18.3 | 0.89 / 17.6 |
| 10 to 20 (400) | 1.01 / 23.6 | 0.97 / 22.7 | 0.96 / 22.3 | 0.87 / 19.5 | 0.87 / 19.2 |
| 20 and up (737) | 1.06 / 23.9 | 1.05 / 23.6 | 1.01 / 22.2 | 0.98 / 21.1 | 0.96 / 21.0 |
| Temperature missing (1,182) | 1.13 / 19.2 | 0.95 / 16.9 | 1.01 / 17.4 | 0.97 / 17.9 | 0.95 / 17.4 |

**Hybrid warning (bold):** above 60 km/h and above 15 km the shipped curve is **worse than ignoring the route**. These are the strata closest to carpool trips. Rule 1 is overall, so the curve still passes; the rule was not changed after seeing this.

## 4. Fitted curve and EPA sanity check

| | a | b | c | speed range km/h | max distance km |
|---|---|---|---|---|---|
| Petrol | 16.894 | 0.6072 | 0.00001365 | 13.1 to 87.9 | 20.1 |
| Hybrid | 21.646 | 0.3881 | 0.00006770 | 18.7 to 92.6 | 17.5 |

Product speed factor `f(v) / f_ref` (EPA-label reference):

| km/h | 15 | 20 | 30 | 46.5 | 60 | 77.7 | 88 |
|---|---|---|---|---|---|---|---|
| Petrol | 1.70 | 1.42 | 1.16 | 0.98 | 0.92 | 0.89 | 0.88 |
| Hybrid | 1.69 | 1.37 | 1.07 | 0.92 | 0.91 | 0.99 | 1.06 |

City / highway consumption ratio, model `f(34.1)/f(77.7)` against official EPA ratings (model years 2012 on, computed from `vehicles.csv`, SHA-256 `5aedc6ba26b38ffbfa7c5995a3c686b51af7151b7becc63e350a4d94ca4e25b4`):

| | Model | EPA 10th / median / 90th percentile |
|---|---|---|
| Petrol (14,682 ratings) | 1.23 | 1.23 / 1.37 / 1.50 |
| Hybrid (1,759 ratings) | 1.02 | 0.91 / 1.22 / 1.39 |

The direction agrees, and hybrids gain less on highways than petrol cars, as expected. The model's contrast is **weaker** than the typical rating: at the bottom 10th percentile for petrol and well below the median for hybrid. A speed average is not a drive cycle and label values are adjusted, so this is a plausibility check, not a validation.

Temperature factors that were **not shipped** (speed-adjusted, all data): petrol -10: 1.07, 0: 1.04, 10: 1.01, 20: 1.00, 30: 1.04; hybrid 0: 1.12, 10: 1.07, 20: 1.00, 30: 1.02. The direction is physically plausible but did not improve held-out error; temperature is missing for most petrol trips. This does not show that temperature does not matter.

## 5. Sensitivity

### Speed input (router duration differs from realised)

Curve inputs multiplied; vehicle level kept from unperturbed trips, since a rating does not depend on the router.

| Speed multiplier | Petrol MAPE % (bias) | Hybrid MAPE % (bias) |
|---|---|---|
| 0.90 | 10.90 (+0.41) | 19.84 (+0.13) |
| 1.00 | 9.78 (-0.09) | 19.13 (-0.01) |
| 1.10 | 9.93 (-0.49) | 19.31 (-0.07) |
| 1.20 | 10.78 (-0.81) | 20.05 (-0.08) |
| 1.35 | 12.49 (-1.18) | 21.96 (+0.01) |
| Route-blind, for reference | 14.54 | 20.53 |

If the router is faster than reality (likely without traffic, but not measured), petrol is under-predicted, by about 0.8 L/100 km (average factor -6 %) at +20 %, and still beats the baseline. **Hybrid has almost no advantage left at +20 % and loses to the baseline at +35 %.**

### Level estimator (MAPE %)

| | Route-blind | Speed curve |
|---|---|---|
| Petrol, leave one trip out | 14.53 | 9.77 |
| Petrol, ratio-of-sums level | 15.34 | 9.88 |
| Hybrid, leave one trip out | 20.51 | 19.12 |
| Hybrid, ratio-of-sums level | 20.74 | 19.18 |

Conclusions do not depend on these choices.

## 6. Per segment against trip average

The curve was refitted with v² taken as the distance-weighted mean over consecutive 1 km segments (the a/v term is identical by construction) and compared with the trip-average curve with temperature: petrol 9.79 to 9.73 %, hybrid 19.21 to 18.88 %. The gain is small. It is an **upper bound**: it uses realised segment speeds, which the product does not have. No case for per-segment calculation now.

## 7. Intervals (80 %)

| Distance from | Petrol low / high | Hybrid low / high |
|---|---|---|
| 0 km | 0.841 / 1.241 | 0.677 / 1.322 |
| 3 km | 0.860 / 1.144 | 0.775 / 1.248 |
| 8 km | 0.880 / 1.119 | 0.809 / 1.179 (includes over 15 km) |
| 15 km | 0.897 / 1.120 | merged: too few trips |

Held-out coverage: petrol 79.9 % overall (79.8 to 79.9 % by distance band); hybrid 79.6 % (76.5 % over 15 km). Across vehicles it is uneven: median vehicle 81 %, 10th percentile vehicle 67 % (petrol) and 57 % (hybrid).

**These intervals assume the vehicle's own average consumption is known.** Around a prediction built from an official rating, coverage would be lower by an amount not measured here. They must not be presented as the uncertainty of the user's trip cost. For trips beyond about 20 km they are extrapolated.

## 8. Independent review

[docs/reviews/prediction-review.md](../reviews/prediction-review.md) found that the product applied the curve far outside its data. The product now gives **no figure** above 20.1 km or outside 13.1 to 87.9 km/h average, and draws no above/below verdict from a predicted figure (ADR-0011 amendment).

## 9. What this does and does not support

- Supports: in this data, adjusting a petrol car's own average by trip speed reduces trip error by about a third (relative MAPE).
- Weakly supports the same for hybrids, and not for fast or longer trips. Agent 4 recommends that the lead and product owner consider **not showing the hybrid adjustment** (or marking it clearly) despite the rule pass.
- Does not support any claim about absolute accuracy, long motorway trips, other countries, diesel or electric vehicles.
