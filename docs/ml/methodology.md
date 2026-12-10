# Route consumption model: methodology (v1.0.0, experimental)

Contract: [ADR-0011](../adr/0011-consumption-prediction.md). Code: [../../ml/](../../ml/README.md). Results: [evaluation-report.md](evaluation-report.md). This is not calculation methodology v1, which is unchanged.

## 1. Data

Vehicle Energy Dataset (VED), Apache-2.0, <https://github.com/gsoh/VED> at commit `6baa4963782d515a67d32a5490bd5d11f5d9bf0d`, downloaded 2026-12-04: personal cars in Ann Arbor, Michigan, November 2017 to November 2018, logged through OBD-II. Paper: [arXiv 1905.02081](https://arxiv.org/abs/1905.02081). Checksums are in `ml/README.md`. No raw or per-trip data is committed. GPS columns are never read.

Only ICE (`petrol`) and HEV (`hybrid`) vehicles are used. PHEV and EV files are not used. One vehicle whose engine description says diesel is excluded (5 trips). Flex-fuel vehicles are treated as petrol (the fuel actually burned is unknown).

## 2. Fuel per trip

There is **no measured fuel label** for any petrol or hybrid trip used here: the logged fuel-rate signal appeared only on the excluded diesel vehicle. Every label is **derived**, following Algorithm 1 of the VED paper:

- correction = 1 + STFT/100 + LTFT/100 (banks averaged; a missing trim counts as 0);
- from mass air flow (MAF, g/s): L/h = MAF × correction / AFR / density × 3600;
- without MAF: MAF = absolute load/100 × air density × displacement × RPM / 120.

AFR = 14.08 (E10, from the paper). **Assumed by us:** fuel density 750 g/L and air density 1.2 kg/m³ (the paper gives neither). RPM = 0 means no fuel (engine off). A density error scales every trip equally, so it does not affect the route-effect evaluation, which is relative.

Differences from the paper: one method per trip, not per sample (the first of fuel rate, MAF, load that covers at least 90 % of the trip's time); the uncovered remainder is filled at the covered mean rate. Signals are carried forward only for a limited time (speed 5 s, MAF and RPM 8 s, load and short trims 15 s, long trims 90 s). Gaps between rows over 10 s are not integrated. Distance is the integral of OBD speed. Trip temperature is the median outside-air reading; readings outside -30 to 45 degC are treated as missing (-40 is the OBD floor value).

| | Petrol | Hybrid |
|---|---|---|
| Raw trips / vehicles | 18,931 / 263 | 9,507 / 93 |
| Kept trips / vehicles | 14,932 / 193 | 3,142 / 76 |
| Kept trips by MAF (vehicles) | 12,418 (157) | 3,107 (75) |
| Kept trips by load and RPM (vehicles) | 2,514 (36) | 35 (1) |
| Fleet L/100 km (total fuel / total distance) | 10.66 | 5.81 |
| Trip L/100 km, 5th / 50th / 95th percentile | 6.6 / 10.4 / 17.1 | 3.4 / 5.6 / 9.3 |
| Trips with temperature | 40 % | 62 % |

Sanity checks: the magnitudes (about 22 and 40 US mpg on short urban trips) are plausible. Where both could be computed (20,192 trips, 247 vehicles), the load-based estimate over the MAF estimate had median 0.99 (10th 0.90, 90th 1.07). This shows internal consistency, **not accuracy**: both share AFR, density and trims. MAF-based estimates do not model deceleration fuel cut.

## 3. Cleaning (rules fixed before fitting; applied in order)

| Rule | Trips removed |
|---|---|
| Start: ICE and HEV trips | 28,438 total |
| Duration under 120 s | 2,736 |
| Distance under 1 km | 590 |
| More than 5 % of elapsed time without speed (gaps) | 5,615 |
| Average speed outside 5 to 130 km/h | 14 |
| No fuel method covers 90 % of the trip | 1,129 |
| Fuel use outside 1 to 40 L/100 km | 23 |
| Vehicle with fewer than 10 usable trips | 257 |
| **Kept** | **18,074** |

The gap rule removes a large share. Removed trips were somewhat longer (median 5.4 km against 4.5 km; 5.5 % over 15 km against 3.4 %), so the rule may lean the sample further towards short trips. The cause of the gaps was not established.

## 4. Model

`f(v) = a/v + b + c·v²`, v = trip average speed in km/h **including stops**, one set per powertrain, coefficients non-negative, scaled so that f(46.5) = 1. Because vehicles are anonymised, f describes **relative** fuel per km. Fitting alternates between each training vehicle's level (median of y/f) and a, b, c minimising relative absolute error (iteratively reweighted least squares).

Temperature candidate: median residual factor in 10 degC bins centred at -10, 0, 10, 20, 30 (a bin needs 200 trips and 20 vehicles), 1 at 20 degC. **Extra rule set by Agent 4 before results:** it ships only if it lowers held-out MAPE against the speed curve alone. It did not, so the artifact carries a flat factor 1 over the observed temperature range.

ML candidates: HistGradientBoosting (absolute error, 300 iterations, learning rate 0.05, 15 leaves, at least 100 trips per leaf) and random forest (200 trees, at least 50 trips per leaf), on speed, distance and temperature only. No hyperparameter search. Vehicle class, weight and displacement were not offered: the product does not have all of them for every rating.

## 5. Evaluation design

- 5-fold GroupKFold by vehicle: a vehicle is never in both training and test.
- Every model predicts a factor s per trip. Prediction = vehicle level × s. The **route-blind baseline is s = 1**, which stands for "one fixed figure per vehicle".
- The held-out vehicle's level is the median of y/s over **its own trips on other days** (at least 5). The evaluated trip and same-day trips (often the return leg) are excluded. This uses other test-vehicle data, including later days, identically for every model. Alternatives (leave one trip out; ratio-of-sums level) are reported.
- Intervals: 10th and 90th percentile of actual / predicted from out-of-fold predictions, by distance. Calibration takes limits from four folds and measures coverage on the fifth.
- The final coefficients are fitted on all vehicles; error figures come from the fold models.

## 6. Limitations

1. **One US city, one year (2017 to 2018).** No evidence for other countries, road systems, driving styles, climates or newer cars.
2. **Short, slow trips.** 99th percentile distance about 20 km (petrol) and 17.5 km (hybrid); speeds mostly below 90 km/h. **Typical intercity carpool trips lie outside the training data**, so the product gives no figure for them (ADR-0011 amendment). The petrol curve is almost flat above 60 km/h, so it probably does not capture the rise in consumption at 110 to 130 km/h (inference, untested).
3. **The absolute level is not validated.** The product multiplies an official rating by the factor. Vehicles cannot be matched to ratings, so nothing here measures how far rating × factor is from real fuel use. Ratings can differ systematically from real use (the EU reports about 20 % for petrol cars registered 2021 to 2022).
4. **The interval is trip-to-trip variation of a vehicle whose own level is known.** It excludes the vehicle's offset from its rating, so real coverage around a rating-based prediction is expected to be well below 80 %, by an unmeasured amount.
5. **Speed input mismatch.** Training uses realised average speed; the product uses a router's modelled duration without traffic. The router's bias was not measured. Sensitivity is in the report.
6. Trip ends are removed by VED's de-identification (about the cold-start portion and the last streets), so short-trip penalties are understated.
7. Labels are derived, not measured. No diesel, LPG, electric or plug-in hybrid model.
8. Fuel is integrated over every time step of 10 s or less, but distance only over steps with a speed reading. The 5 % gap rule limits the resulting upward bias per trip to roughly 5 %; it was not quantified.
9. Elevation, wind, rain, load, air conditioning, tyres and driving style are not modelled by the artifact. The backend applies no elevation term (ADR-0011 amendment). VED speed and fuel already include Ann Arbor's gentle terrain.
