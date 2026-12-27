# Consumption prediction specification (experimental)

Implements [ADR-0011](../adr/0011-consumption-prediction.md) and `contracts/predictions.openapi.yaml`. Code: `backend/src/carpool_eval/domain/prediction.py`. It is separate from the evaluation method and never changes an evaluation. The web app no longer calls it ([ADR-0012](../adr/0012-realistic-consumption.md)); the endpoint stays available.

All arithmetic is exact (`Fraction`). Rounding is half away from zero and only on output: consumption, energy and range 2 decimals; speed and effect percentages 1 decimal.

## Availability

Checked in this order:

| Condition | `reason` |
|---|---|
| Powertrain is not `petrol` or `hybrid`, or a valid artifact omits it (hybrid at present) | `unsupported_powertrain` |
| `rating_cycle` is `none` | `needs_official_rating` |
| No valid artifact | `model_not_available` |
| Distance above `distance_max_km`, or average speed outside `speed_min_kmh` to `speed_max_kmh` | `outside_model_range`, with `supported_range` |
| The result would fall outside the evaluator's 0.5 to 100 L/100 km | `outside_model_range`, with `supported_range` |

## Input limits

| Field | Rule |
|---|---|
| Consumption | > 0. Petrol and hybrid: a liquid unit, 0.5 to 100 L/100 km after conversion. Other powertrains: not checked further (the answer is `unavailable`) |
| `distance_km` | 0 < d ≤ 20 000 |
| `duration_seconds` | integer, 1 to 10 000 000 |
| `ascent_m`, `descent_m` | both or neither, each ≤ 100 000 |
| `outside_temperature_c` | −50 to 60, at most one decimal |
| `occupant_count` | integer, 1 to 8, including the driver |

## Calculation

1. `rated` = consumption in L/100 km (units module).
2. `v = distance × 3600 / duration`. Nothing is clamped or extrapolated: see Availability.
3. `speed_factor = f(v) / f_ref`, `f(v) = a/v + b + c·v²`. `f_ref` is `0.55·f(34.1) + 0.45·f(77.7)` (`epa_label`) or `f(46.5)` (`wltp`). The reference speeds are cycle constants and may lie outside the tested range.
4. If the artifact's table is 1 everywhere, temperature is not used: no factor, no temperature limitation, input `not_used`. Otherwise, if a temperature is given: multiply by the piecewise-linear table value; beyond the ends the end value is used.
5. `energy = consumption × distance / 100`.
6. Ascent and descent are accepted and reported as `not_used`: no validated elevation effect exists.
7. Range: the last interval row with `min_distance_km ≤ distance`; `consumption × low_ratio` and `consumption × high_ratio`, in L/100 km. Omitted when the artifact's `intervals` list is empty.

`factors`: `route_speed` always; `temperature` when given and the table is not flat (even if the effect is 0.0). `effect_percent` is the change that step made.

## Inputs and limitations

`traffic` is always `unavailable`. `vehicle_mass` and `occupants` are `not_used`.

Always reported: `single_region_training_data`, `no_live_traffic`, `vehicle_specific_bias_not_covered`, and `experimental_model` unless the artifact says `validated`. Conditional: temperature outside the training range; `temperature_not_provided`.

## Artifact acceptance

The whole file is rejected (predictions become `model_not_available`, with a warning at startup) unless it follows the ADR-0011 format and: `kind` is `physics_informed_regression`; only `petrol` and `hybrid` entries; `a, b, c ≥ 0`, not all zero; `0 < speed_min ≤ speed_max`; `distance_max_km > 0`; a non-empty, strictly ascending temperature table with positive factors; strictly ascending intervals starting at 0 with `0 ≤ low ≤ high`; coverage 1 to 100. Numbers are at most 64 characters, the file at most 1 MiB. Unused keys are ignored.

## Use of the figure

The client may evaluate it with basis `official_rating` (band -10/+20 %, with the understatement note), without an advertised price, to show a cost and contribution. The web app draws **no above/below verdict** from that second evaluation and shows it with Low confidence; the comparison with the advertised price uses the rating-based result (ADR-0011 amendment 2).

## Limitations

- The committed artifact (1.0.0) was tested on short trips: up to about 20 km, at average speeds of about 13 to 88 km/h. **Most intercity carpool trips therefore get no prediction.** Its temperature tables are flat.
- It covers petrol only. Hybrid is withheld.
- The error against a car's official rating has never been measured: the test cars were anonymised.
- Climb and descent do not change the figure: the training data has no elevation, and the generic physics term tried first was removed (ADR-0011 amendment).
- The interval describes how one car's trips varied in the training data, not the uncertainty around rating × factor, and it is not widened for the temperature term.
