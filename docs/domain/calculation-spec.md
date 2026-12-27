# Calculation Specification — Methodology v1.1.0

**1.1.0 (2026-12-27, [ADR-0012](../adr/0012-realistic-consumption.md))** adds §5.8 (official ratings) and §10.4 (drawing positions), two optional steps and new codes. A request without the new fields is calculated exactly as in 1.0.0.

**Status:** 1.0.0 M0 final. Approved by the product owner on 2026-12-03, including the numerical limits (§5.6) and the occupancy definition (§7, decision D12). All product-owner decisions are recorded in §13.
**Owner:** Agent 3 (Backend/Domain) is accountable from M1. Agent 1 drafted it in M0. Changes that affect the contract need Agent 1. Changes to pricing semantics need the product owner. Agent 5 verifies independently.
**Contract:** [contracts/openapi.yaml](../../contracts/openapi.yaml). **Fixtures:** [contracts/fixtures/evaluations/](../../contracts/fixtures/evaluations/), the normative examples (§15).

This document is the authoritative definition of how an evaluation is calculated. It is implemented in M1 by `backend/src/carpool_eval/domain/` (see the M1 exit report for verification status).

---

## 1. Scope of methodology v1

In scope:

- One trip, one vehicle, **one energy source per trip**: liquid fuel *or* electricity.
- Energy cost = distance × consumption × unit price.
- Optional user-supplied additional trip expenses: toll, parking, ferry, other.
- Equal cost sharing, with two explicit methods (§7).
- A consumption-uncertainty range, presentation rounding, and contributions for 2–8 occupants including the driver (§8, §9).
- Comparison of an optional advertised per-passenger price with the suggested contribution (§10).
- A confidence level, assumptions, limitations and warnings, all as typed codes (§11).

Explicitly **not** computed in v1:

- Vehicle operating cost (depreciation, maintenance, tyres, insurance). Every result discloses that it is excluded.
- Currency conversion of any kind.
- Plug-in hybrid mixed-mode trips. A PHEV is evaluated in one mode only; this is a documented limitation.
- Adjustments for load, air-conditioning, elevation, speed, traffic or weather.
- Compressed gases (CNG, hydrogen). Their consumption is mass-based; deferred.
- A ranking of "most influential factors" beyond the calculation breakdown and confidence factors. The product owner decided on 2026-12-03 that the breakdown plus confidence factors satisfy PRODUCT_BRIEF §8 for the MVP.

## 2. Domain concepts

| Concept | Meaning | Never confused with |
|---|---|---|
| **Distance** | Trip length as supplied (by the user or a route provider), with unit. | The route actually driven. |
| **Consumption reference** | Energy per distance for this vehicle, with unit and *basis* (§5.3). | Real-world consumption measured on this trip. |
| **Energy type** | `gasoline`, `diesel`, `lpg` (liquids sold by volume) or `electricity` (sold by kWh). | Powertrain. A hybrid running on gasoline is `gasoline`. |
| **Energy price** | Price per unit of energy, with currency, unit, source and optional observation date. | Trip cost. |
| **Energy quantity** | Estimated litres or kWh for the trip. | Measured consumption. |
| **Energy cost** | Energy quantity × energy price. | Trip expenses; operating cost. |
| **Additional trip expenses** | User-supplied tolls, parking, ferry, other. Each has a currency and source. | Estimates. We never invent them. |
| **Trip expenses** | Energy cost + additional trip expenses. | Vehicle operating cost. |
| **Cost-sharing method** | The explicit rule for who shares the trip expenses. | A fairness judgement. |
| **Suggested contribution** | The indicative per-passenger share of trip expenses under the method. | The advertised price; a legal or "fair" price. |
| **Advertised price** | The price per passenger entered by the user. | Any estimate. |
| **Comparison** | Where the advertised price falls relative to the presented contribution range. | A verdict on the driver. |

## 3. Numeric model (normative)

1. **The domain computes with exact rational numbers** (Python `fractions.Fraction`, standard library). Every input decimal string converts exactly to a rational, and every conversion constant is an exact rational. Multiplication and division are therefore exact, and no intermediate value is ever rounded.
2. **Binary floating point is forbidden** anywhere in the calculation path.
3. **Rounding happens only when producing output strings** (§9), from the exact value, using exact integer floor/ceil/half arithmetic. `Decimal` may be used only for the final formatting step, and never with an operation that rounds before that step.
4. The rationale is the Agent 5 review (Q-01). Floor, ceiling and half-up are discontinuous. Any inexact intermediate (for example 28-digit `Decimal` after dividing by 3 or by 1.609344) changes headline ranges and comparison labels on ordinary inputs. Fixtures E17–E19 pin these cases.
5. **JSON input decimals** are strings that fully match `^(0|[1-9][0-9]{0,11})(\.[0-9]{1,6})?$`. Matching is over the whole string: no surrounding whitespace, no trailing newline, no sign, no exponent, no thousands separator, `.` as the separator. Locale-aware parsing of user input is the frontend's job.
6. **JSON output decimals** use plain notation and the exact number of decimal places defined in §9. They are never `-0`, never in exponent notation, and never have a leading `+`.
7. Every monetary value is `{amount, currency}` (ISO 4217 alphabetic). Every physical quantity is `{value, unit}`.
8. Currency minor units come from the supported currency table (§5.5).

## 4. Unit conversions

All conversions use **exact** defined constants and live in one units module.

| Constant | Exact value |
|---|---|
| 1 mile | 1.609344 km |
| 1 US gallon | 3.785411784 L |
| 1 imperial (UK) gallon | 4.54609 L |

Canonical internal units: distance **km**; liquid consumption **L/100 km**; electric consumption **kWh/100 km**; volume **L**; electric energy **kWh**.

### 4.1 Distance

| Input unit | → km |
|---|---|
| `km` | `d` |
| `mi` | `d × 1.609344` |

### 4.2 Consumption → canonical

| Input unit | Energy | → canonical | Inverse (canonical → input unit) |
|---|---|---|---|
| `l_per_100km` | liquid | `c` | `x` |
| `km_per_l` | liquid | `100 ÷ c` | `100 ÷ x` |
| `mpg_us` | liquid | `(100 × 3.785411784) ÷ (1.609344 × c)` ≈ `235.2145833 ÷ c` | same form |
| `mpg_imp` | liquid | `(100 × 4.54609) ÷ (1.609344 × c)` ≈ `282.4809363 ÷ c` | same form |
| `kwh_per_100km` | electric | `c` | `x` |
| `wh_per_km` | electric | `c ÷ 10` | `x × 10` |
| `km_per_kwh` | electric | `100 ÷ c` | `100 ÷ x` |
| `mi_per_kwh` | electric | `100 ÷ (1.609344 × c)` | same form |

- There is **no plain `mpg`**. US and imperial gallons differ by about 20 %.
- Inverse units with value `0` are rejected as `value_out_of_range` (§5.1). They never cause a division error.
- MPGe is not supported in v1.

### 4.3 Energy price → canonical

| `per_unit` | Energy | → price per L or kWh |
|---|---|---|
| `l` | liquid | `p` |
| `gal_us` | liquid | `p ÷ 3.785411784` |
| `gal_imp` | liquid | `p ÷ 4.54609` |
| `kwh` | electric | `p` |

### 4.4 Unit/energy compatibility

Liquid energy types accept only liquid consumption units and volume price units. `electricity` accepts only electric consumption units and `kwh`. `energy_type` is authoritative. A mismatch is reported on `/vehicle/consumption/unit` and/or `/energy_price/per_unit` as `unit_incompatible_with_energy_type` (§5.4).

## 5. Inputs and validation

The server validates everything at the API boundary in **strict mode**: no type coercion, so `2.0`, `"2"` or `true` is not an integer, and a JSON number is not a decimal string. The domain re-asserts its invariants. Unknown fields are rejected.

### 5.1 Field-level rules

| Input | Rule | Error code |
|---|---|---|
| any decimal string | full match of §3.5 | `invalid_decimal` |
| `trip.distance.value` | `0 < km ≤ 20 000` after conversion (zero is rejected, decision D10) | `value_out_of_range` |
| `vehicle.consumption.value` | `> 0`; after conversion, liquid `0.5–100` L/100 km, electric `1–200` kWh/100 km | `value_out_of_range` |
| `trip.speed_profile` | optional; ≤ 4 rows, each speed band once; the total is within 5 % of the distance | `too_many_items` / `unsupported_value` / `value_out_of_range` |
| `trip.has_toll` | optional boolean | `invalid_type` |
| `vehicle.official_rating` | optional; only with basis `official_rating`; `phases` only with cycle `wltp`, each in the consumption's unit and range | `unsupported_value` / `value_out_of_range` |
| `energy_price.amount` | `0 ≤ p ≤ 10 000 000` (≤ 6 dp via pattern) | `value_out_of_range` |
| `energy_price.observed_on` | optional date; `≤ evaluation_date + 1 day` (§11.1) | `date_in_future` |
| `additional_expenses` | ≤ 10 items | `too_many_items` |
| `additional_expenses[i].amount` | `0 ≤ a ≤ 1 000 000 000`; significant decimal places ≤ currency minor units | `value_out_of_range` / `too_many_decimal_places` |
| `advertised_price.amount` | `0 ≤ a ≤ 1 000 000 000`; significant decimal places ≤ currency minor units | `value_out_of_range` / `too_many_decimal_places` |
| `occupancy.occupant_count` | JSON integer, `2–8`, **including the driver** | `invalid_type` / `value_out_of_range` |
| any currency | in the supported table (§5.5) | `unknown_currency` |
| enums | known value (`category_typical` rejected in v1) | `unsupported_value` |
| required fields | present | `required` |
| unknown fields | absent | `unknown_field` |

"Significant decimal places" ignores trailing zeros. For JPY, `"1000.00"` is accepted and `"1000.50"` is rejected (fixture E22, X06). Echoed inputs keep the string as sent.

Upper bounds are chosen so that every output fits the 12-integer-digit output pattern (fixture E20, maximum inputs).

### 5.2 Soft plausibility (accepted, with a warning)

| Energy | Typical range (canonical) | Warning |
|---|---|---|
| Liquid | 2–25 L/100 km (inclusive) | `consumption_outside_typical_range` |
| Electric | 8–40 kWh/100 km (inclusive) | `consumption_outside_typical_range` |

The figure tested is the one entered, before any correction of §5.8.

Rules, applied in this order:

1. **Official rating below the liquid typical minimum (decision D11).** If the energy type is liquid, `consumption_basis` is `official_rating`, and the canonical consumption is **< 2 L/100 km**, the result carries the warning `official_rating_below_typical_range` *instead of* `consumption_outside_typical_range`. It adds **no confidence factor and no cap**; confidence stays at the `official_rating` base (`medium`). Such ratings are typical of plug-in hybrids, whose test-cycle figures assume a charged battery and rarely hold on a long trip. The warning explains this; the client copy must not imply the driver is at fault.
2. **Otherwise**, a canonical value outside the typical range gives `consumption_outside_typical_range` and caps confidence at `low`.

Scope note (Agent 1; listed for product-owner confirmation in §13.2, non-blocking): methodology v1 has no powertrain field, so rule 1 cannot tell a plug-in hybrid from any other liquid vehicle. It applies to **every** liquid vehicle with an official rating below 2 L/100 km. Values above 25 L/100 km, and every measured or estimated value outside the range, follow rule 2.

The warning parameters (both warnings) give the typical range **in the user's input unit**: converted with the §4.2 inverses, ordered min < max, and rounded **inward** to 2 dp (min rounded up, max rounded down). The client never converts units, and a flagged value can never appear inside the displayed range. The same inward rounding applies to all bounds that `GET /v1/reference` expresses in input units, so a displayed bound is always accepted by the server. These bounds are engineering defaults of methodology v1, not empirical facts.

### 5.3 Consumption basis (required)

| `consumption_basis` | Meaning | Band (lower / upper) | Base confidence |
|---|---|---|---|
| `measured` | Driver's own real-world average (trip computer, fill-up log) | −10 % / +10 % | `high` |
| `official_rating` | Official / manufacturer rating, test cycle or gap not known | −10 % / +20 % | `medium` |
| `official_rating` with a known cycle and gap (§5.8) | WLTP (gasoline, diesel, electricity) or EPA label | −15 % / +15 % | `medium` |
| `estimate` | User's rough estimate | −20 % / +20 % | `low` |

`category_typical` is reserved for M2. The band values were **approved by the product owner on 2026-12-03**. They are still not empirically validated and must be revisited when real trip data exists (risk R-03). The official band is skewed upward because official test-cycle figures commonly understate real-world consumption. It is used only when §5.8 cannot correct for that.

### 5.4 Validation phases and error precedence

1. **Phase 1, structural (per field):** `unknown_field`, `required`, `invalid_type`, `unsupported_value`, `too_many_items`, `invalid_decimal`, `unknown_currency`.
2. **Phase 2, field semantics:** `value_out_of_range` (distance; prices; expenses), `too_many_decimal_places`, `date_in_future`. Runs only on fields that passed phase 1.
3. **Phase 3, cross-field:** `unit_incompatible_with_energy_type`, then consumption range after conversion (`value_out_of_range` on `/vehicle/consumption/value`), then the rating and speed-profile rules of §5.8, then `currency_mismatch` (one error per expense whose currency differs from the energy-price currency, at `/additional_expenses/{i}/currency`). Runs **only if phases 1–2 produced no errors** (fixture X16).

Additional precedence rules (review Q-29):

- A check that depends on another field is **skipped** if that field has an error. `too_many_decimal_places` needs a valid currency; the distance range needs a valid unit; the phase-3 checks need everything else valid.
- `occupant_count`: the type check is phase 1 (`invalid_type`); the 2–8 range is phase 2 (`value_out_of_range`).
- An impossible calendar date (e.g. `2026-02-30`) or a malformed date is `invalid_type`.
- `null` is never accepted. To leave out an optional field, omit it. `null` gives `invalid_type`.
- `provider_id` or `retrieved_at` on a `user_entered` source gives `unknown_field` at that property's pointer.
- When `too_many_items` fires, the array's items are not validated. Only the array error is reported.

M1 clarifications (Agent 3, 2026-12-04). These cover cases the rules above left open. They change no contract schema, fixture or calculation, and are pinned by API tests:

- A value of the wrong JSON type where an enum string is expected (e.g. `5` for a unit) is `invalid_type`. A string that is not a known value stays `unsupported_value`, including a string with a lone UTF-16 surrogate escape (review Q-98). In any other string value, such an escape gets that field's ordinary code. Only in an object key does it make the body malformed (400).
- A `provider_id` that does not match the contract pattern or length, or a `retrieved_at` that is not an RFC 3339 date-time, is `invalid_type` (consistent with malformed dates).
- A body that is not strict JSON gives HTTP 400 `malformed_request`: invalid UTF-8, duplicate object keys, `NaN`/`Infinity`, nesting too deep to parse, an object key that escapes a lone UTF-16 surrogate (review Q-59), or a top level that is not an object.
- A JSON integer token longer than 20 digits is valid JSON. It is treated as a same-signed value of magnitude 10^20, so it gets the field's ordinary code (`value_out_of_range` for `occupant_count`) and never HTTP 500 (review Q-56).
- The name of an unknown field appears in its pointer (RFC 6901-escaped); its value never does.
- `retrieved_at` accepts exactly `YYYY-MM-DDTHH:MM:SS[.fraction](Z|±hh:mm)`, with `T`/`t` and `Z`/`z` accepted in either case, hours `00`–`23`, minutes and seconds `00`–`59`, and offsets with hours `00`–`23` and minutes `00`–`59` (review Q-57). A leap second (`:60`) or a space instead of `T` is `invalid_type`. It is provenance metadata with no effect on the calculation (review Q-52).
- `date_in_future` (an `observed_on` more than one day after the evaluation date) is decided without computing any date after the evaluation date, so it also works on 9999-12-31 (review Q-61).
- The consumption value, including `0`, is checked only in phase 3 (as in X05), so it is not reported when any phase 1–2 error exists (review Q-54).
- The consumption hard-range check depends only on the energy type and the consumption unit. It runs when the consumption unit is compatible, even if `/energy_price/per_unit` is incompatible, and both errors are reported (review Q-51).

Rules:

- At most **one error per JSON pointer**: the first failing rule in phase order.
- **All** fields' errors are reported.
- The order of `errors` is not significant; tests compare them as sets.
- Error bodies never echo submitted values.

### 5.5 Supported currencies

- The source is ISO 4217 list one (active codes), with a recorded retrieval date. The table is versioned data whose provenance Agent 4 owns.
- Excluded: precious metals (`XAU`, `XAG`, `XPD`, `XPT`), `XDR`, `XSU`, `XUA`, bond-market units (`XBA`–`XBD`), testing/no-currency (`XTS`, `XXX`), and fund codes (`BOV`, `CHE`, `CHW`, `CLF`, `COU`, `MXV`, `USN`, `UYI`, `UYW`). Real currencies such as `XAF`, `XOF`, `XPF` and `XCD` remain.
- The table is loaded once at startup in the composition root and **injected** into the domain. The domain performs no I/O.

### 5.6 Limits register (approved by the product owner, 2026-12-03)

This is the single list of numerical limits used by validation. The product owner approved L1–L15 on 2026-12-03, with the refinements recorded as D10 and D11. They are engineering defaults, not empirical facts. Values in non-canonical units are derived (§4), rounded inward and written with exactly 2 decimal places, as `GET /v1/reference` returns them (all `ReferenceData` consumption bounds use exactly 2 dp). "Hard" means HTTP 422 with the stated code at the stated pointer, and nothing is computed. "Soft" means the request is accepted with a warning and a confidence cap.

| # | Limit | Exact value | Rule | Type | Rationale |
|---|---|---|---|---|---|
| L1 | Distance | 0 < d ≤ 20 000 km (= 12 427.42 mi) | §5.1, `value_out_of_range` `/trip/distance/value` | Hard | Above any single road trip; catches unit and typing errors (e.g. metres entered as km). Zero is rejected (decision D10; fixture E4). |
| L2 | Liquid consumption, hard | 0.5–100 L/100 km (km/L 1.00–200.00; mpg_us 2.36–470.42; mpg_imp 2.83–564.96) | §5.1, phase 3, `value_out_of_range` `/vehicle/consumption/value` | Hard | Guards against typos and unit confusion (e.g. mpg typed as L/100 km); wide enough for any road vehicle. |
| L3 | Liquid consumption, typical | 2–25 L/100 km (km/L 4.00–50.00; mpg_us 9.41–117.60; mpg_imp 11.30–141.24) | §5.2, warning `consumption_outside_typical_range` | Soft: confidence capped at `low`, except official ratings below 2 L/100 km (warning `official_rating_below_typical_range`, no cap; decision D11, §5.2) | Covers ordinary cars and vans. |
| L4 | Electric consumption, hard | 1–200 kWh/100 km (Wh/km 10.00–2000.00; km/kWh 0.50–100.00; mi/kWh 0.32–62.13) | as L2 | Hard | Guards against typos and Wh/kWh confusion. |
| L5 | Electric consumption, typical | 8–40 kWh/100 km (Wh/km 80.00–400.00; km/kWh 2.50–12.50; mi/kWh 1.56–7.76) | as L3 | Soft: confidence capped at `low` | Covers ordinary electric cars and vans. |
| L6 | Energy price | 0 ≤ p ≤ 10 000 000 per unit, any currency | §5.1, `value_out_of_range` `/energy_price/amount` | Hard | Currency-neutral safety ceiling so outputs fit 12 integer digits; leaves room for high-nominal currencies. It is not a plausibility check: there is **no** per-currency price-plausibility warning in v1. |
| L7 | Each additional expense | 0 ≤ a ≤ 1 000 000 000 | §5.1, `value_out_of_range` `/additional_expenses/{i}/amount` | Hard | Output-size safety ceiling. |
| L8 | Number of expenses | ≤ 10 | §5.1, `too_many_items` `/additional_expenses` | Hard | Bounded request size; ample for toll, parking and ferry items. |
| L9 | Advertised price | 0 ≤ a ≤ 1 000 000 000 | §5.1, `value_out_of_range` `/advertised_price/amount` | Hard | Output-size safety ceiling. |
| L10 | Occupants | `occupant_count` 2–8, **including** the driver | §5.1, `invalid_type` / `value_out_of_range` `/occupancy/occupant_count` | Hard | Product-owner decision D12 (option C). A driver alone has no one to share with. |
| L11 | Price staleness | `age_days > 31` | §11.1, warning `energy_price_stale` | Soft: confidence capped at `medium` | Decision D2. |
| L12 | Future price date | `observed_on ≤ evaluation_date + 1 day` | §11.1, `date_in_future` `/energy_price/observed_on` | Hard | The one-day tolerance covers time zones ahead of UTC. |
| L13 | Decimal syntax | ≤ 12 integer digits, ≤ 6 decimals, no sign or exponent | §3.5, `invalid_decimal` | Hard | Bounds parsing cost and output size. |
| L14 | Money decimals | significant decimals ≤ currency minor units (advertised price, expenses) | §5.1, `too_many_decimal_places` | Hard | A price cannot be finer than the currency's smallest unit. |
| L15 | Request body | ≤ 16 KiB | ADR-0004, HTTP 413 | Hard | The largest valid request is about 3 KiB. |

Derived guarantee: at the maxima of L1, L4, L6, L7, L8 and L9, the largest output is 490 000 000 000 (trip-expenses high), which fits the 12-integer-digit output pattern (fixture E20).

### 5.7 Provenance

Each externally meaningful input (distance, consumption, energy price, each expense) carries `source: {kind, provider_id?, retrieved_at?}` with `kind ∈ {user_entered, provider}`. In v1 the server trusts the client's claim. This is acceptable only because results are neither stored nor shared (risk R-06). Provider freshness (`retrieved_at`) rules are defined with the M2 lookups; v1 does not use `retrieved_at` for confidence.

### 5.8 Official ratings (1.1.0)

An official rating becomes the consumption used in up to two steps. Both are exact, and both are left out when their inputs are missing.

**Route match** (step `route_rating`). Needs `official_rating.phases` and `trip.speed_profile`.

| Speed band of the route | WLTP phase |
|---|---|
| `under_30` | `low` |
| `30_to_60` | `medium` |
| `60_to_90` | `high` |
| `over_90` | `extra_high` |

`share(phase) = km in its band ÷ Σ km in the profile`, and `route_rating = Σ share(phase) × canonical(phase)`. It replaces the combined rating.

**Real-world gap** (step `real_world_adjustment`). `consumption = rating × (1 + gap ÷ 100)`.

| Cycle | Energy | Gap | Band | Assumption code |
|---|---|---|---|---|
| `wltp` | gasoline | 20.4 % | ±15 % | `real_world_gap_applied` |
| `wltp` | diesel | 16.7 % | ±15 % | `real_world_gap_applied` |
| `wltp` | electricity | 22 % | ±15 % | `real_world_gap_applied` |
| `wltp` | LPG | none published | −10 % / +20 % | `official_rating_may_understate` |
| `epa_label` | any | 0 (already adjusted, no step) | ±15 % | `rating_already_adjusted` |
| not given | any | none | −10 % / +20 % | `official_rating_may_understate` |

Sources and reasons: ADR-0012. The gaps are averages over many cars. They do not hold for plug-in hybrids, whose real use is several times their rating: the warning of §5.2 rule 1 still applies to those.

Validation, in phase 3 (after phases 1 and 2 are clean):

- `official_rating` with another basis gives `unsupported_value` at `/vehicle/official_rating`; nothing else in it is then checked.
- `phases` with `epa_label` gives `unsupported_value` at `/vehicle/official_rating/phases`.
- A phase outside the hard range gives `value_out_of_range` at that phase. It is skipped when the consumption unit does not fit the energy type.
- A profile whose total is zero or more than 5 % away from the distance gives `value_out_of_range` at `/trip/speed_profile`, even when it is not used.

In phase 1, a band given twice gives `unsupported_value` at the second `speed_band`, and more than 4 rows gives `too_many_items` (the rows are then not validated).

## 6. Core calculation

All values are exact rationals in canonical units.

| Step (`formula_id`) | Formula | Display params (§9.1 rounding) |
|---|---|---|
| `distance_to_km` | `distance_km = to_km(distance)` | `input_value`, `input_unit`, `distance_km` |
| `consumption_to_canonical` | `consumption = to_canonical(c)` | `input_value`, `input_unit`, `canonical_value`, `canonical_unit` |
| `route_rating` (only if applied) | §5.8 | `rated_value`, `route_value`, `unit`, `low_share_percent`, `medium_share_percent`, `high_share_percent`, `extra_high_share_percent` |
| `real_world_adjustment` (only if applied) | §5.8 | `cycle`, `input_value`, `gap_percent`, `adjusted_value`, `unit` |
| `energy_quantity` | `energy_quantity = distance_km × consumption ÷ 100` | `distance_km`, `consumption`, `consumption_unit`, `energy_quantity`, `energy_unit` |
| `energy_price_to_canonical` | `unit_price = to_canonical_price(p)` | `input_amount`, `input_per_unit`, `canonical_amount`, `canonical_per_unit`, `currency` |
| `energy_cost` | `energy_cost = energy_quantity × unit_price` | `energy_quantity`, `energy_unit`, `unit_price`, `energy_cost`, `currency` |
| `additional_expenses_total` | `additional = Σ expenses[i].amount` (0 if none) | `item_count`, `total`, `currency` |
| `trip_expenses` | `trip_expenses = energy_cost + additional` | `energy_cost`, `additional_expenses_total`, `trip_expenses`, `currency` |
| `contribution_per_passenger` | `contribution = trip_expenses ÷ divisor` (§7) | `trip_expenses`, `divisor`, `contribution`, `currency` |
| `consumption_band` | band per §5.3 | `basis`, `lower_pct`, `upper_pct` |

- `calculation.steps` lists the steps **in this order**. Nine are always present; the two marked "only if applied" are left out otherwise. `calculation.consumption_canonical` is the consumption used, after §5.8. All params are strings. `input_*` values echo the request exactly. The canonical formula text for each `formula_id` is above; clients localize it.
- Displayed step values are rounded independently, so recomputing from them may differ in the last digit (§9.1).
- The energy quantity is also reported in the user's price unit (`energy_quantity ÷ litres per price unit`).

Required invariants (exact):

- `contribution × divisor = trip_expenses`.
- All values `≥ 0`.
- `energy_cost` is linear in distance, consumption and unit price.
- `contribution` is non-increasing in `occupant_count`.

## 7. Cost-sharing methods

The method is a **required request field**. The API never defaults it; the frontend pre-selects the approved default and displays it.

| `cost_sharing_method` | Divisor | Status |
|---|---|---|
| `equal_including_driver` | `occupant_count` | **Default (product owner, 2026-12-03)** |
| `equal_passengers_only` | `occupant_count − 1` | Selectable alternative |

- `occupant_count` is the total number of people in the vehicle, **including the driver** (2–8, decision D12). The number of passengers is `occupant_count − 1`, so the divisor is always ≥ 1.
- All trip expenses (energy and additional) are shared by the same method. This is a disclosed assumption.
- The suggested contribution is a share of **trip expenses only**. It is never described as fair, legal or maximum.

## 8. Uncertainty range and occupancy scenarios

Methodology v1 models uncertainty from **consumption only**. Distance, energy price and expenses are taken as given, and the result discloses this.

```
energy_cost_low   = energy_cost × (1 − lower_pct ÷ 100)
energy_cost_high  = energy_cost × (1 + upper_pct ÷ 100)
trip_low          = energy_cost_low  + additional
trip_high         = energy_cost_high + additional
contribution_low  = trip_low  ÷ divisor
contribution_high = trip_high ÷ divisor
```

**Occupancy scenarios** (PRODUCT_BRIEF §15.3, decisions D7 and D12): `estimate.contribution_by_occupant_count` has exactly **7 rows, `occupant_count = 2…8`** (including the driver), in that order. Each row gives `occupant_count`, its `cost_sharing_divisor` under the request's sharing method, and the presented contribution range, so the client can show how occupancy changes the contribution without recomputing. The UI labels rows by total occupants including the driver (e.g. "3 people incl. driver"). There is no 1-occupant row: a driver alone has no one to share with, and under `equal_passengers_only` the divisor would be 0.

Each scenario is rounded independently (§9.2). Exact values and presented points never increase with more occupants, but a presented *bound* can when the step changes between scenarios (review Q-32). The UI should lead with the point and the range rather than imply strict monotonicity of the bounds.

## 9. Rounding, presentation and string formats

Both output layers come from the backend. **The frontend formats for locale; it never rounds or recomputes business values.**

All rounding starts from exact values. "Half-up" means **round half away from zero**. A result whose magnitude rounds to zero is written without a sign.

### 9.1 Calculation detail (`calculation`, `steps`, `difference_from_point`)

| Value | Decimal places (exact count, trailing zeros kept) | Mode |
|---|---|---|
| Money | currency minor units (EUR `"40.95"`, JPY `"630"`, KWD `"1.781"`) | half-up |
| Canonical energy price | 6 (`"0.951030"`) | half-up |
| Quantities (km, L, kWh, consumption) | 2 (`"350.00"`) | half-up |
| Band percentages, counts, divisors, age in days | integer (`"20"`, `"3"`) | exact |
| Gap, phase shares and drawing positions, in percent | 1 (`"20.4"`) | half-up |

Each value is rounded independently, so displayed parts may not sum to the displayed total. The UI must not "fix" this.

### 9.2 Presented ranges (`estimate`)

For each range (energy cost, trip expenses, contribution, and each occupancy scenario) independently:

```
if high == 0:  step = 10^(−minor_units)
else:          e    = the integer with 10^e ≤ high < 10^(e+1)    (exact; never float log10)
               step = max(10^(e − 1), 10^(−minor_units))
presented_low   = floor(low ÷ step) × step
presented_point = floor(point ÷ step + 1/2) × step              (half-up; values are ≥ 0)
presented_high  = ceil(high ÷ step) × step
```

- **Formatting:** `low`, `point`, `high` and `step` are written with exactly `d = max(0, −log10(step))` decimal places. Examples: step `"1"` gives `"36"`; step `"0.1"` gives `"5.0"`; step `"0.01"` gives `"0.00"`; step `"10"` gives `"560"`.
- The step is one tenth of the leading power of ten of `high`. This is about two significant figures, but at decade edges the presented high can show three (e.g. `"10"` with step 1, `"100"`).
- Guarantees: `presented_low ≤ presented_point ≤ presented_high`, and the presented range contains the exact range.
- Known trade-off (Agent 5 Q-07, accepted as decision D3): the step is set by the size of `high`, so a range just above a power of ten is widened by up to ~10 %, and `presented_low` is not monotone in the estimate.

## 10. Comparison with the advertised price

This step runs only if `advertised_price` is supplied. The advertised price is **per passenger**.

### 10.1 Status

| `status` | When | Fields present |
|---|---|---|
| `compared` | Advertised currency = estimate currency | `advertised_price`, `position`, `difference_from_point` |
| `not_comparable` | Currencies differ | `reason: currency_mismatch`, `advertised_price` |
| `not_requested` | No advertised price | none |

### 10.2 Position

The position is evaluated against the **presented** contribution range, inclusive at both ends, so the label always agrees with the displayed numbers:

| `position` | Rule |
|---|---|
| `below_range` | `advertised < presented_low` |
| `within_range` | `presented_low ≤ advertised ≤ presented_high` |
| `above_range` | `advertised > presented_high` |

Comparing against the displayed range rather than the exact estimate is decision D3. The trade-off is that tolerance varies by up to ~10 % at decade edges (§9.2, risk R-13).

`difference_from_point` = `advertised − contribution` (exact), formatted as detail money (§9.1). It is **detail-level** (decision D4): the client may show it in the breakdown, but **must not** use it as the headline. The headline is the position plus the presented range.

The field `advertised_total_all_passengers` is **removed permanently** (decision D5; review Q-09). Comparing it with trip expenses invited a misleading "profit" reading. It must not be reintroduced without a new product-owner decision.

### 10.3 Language rules (binding on all clients)

- Use neutral, factual wording. Approved style: "This offer is above the estimated fuel-sharing contribution range."
- Never use or imply "overcharging", "unfair", "scam", "dishonest" or equivalents, in any language.
- Any `above_range` display must show the exclusions (operating costs not included) and the confidence level alongside it.
- When the energy cost is zero (free charging) and the trip expenses are zero, any positive advertised price is `above_range`. The copy must explain that the estimate covers only the listed trip expenses.
- Additional-expense inputs must tell users not to enter fuel or charging there, to prevent double counting.

### 10.4 Drawing positions (1.1.0)

With status `compared`, `scale` gives the presented low, point and high and the advertised price as percentages of one axis. The axis starts at 0 and ends at 1.25 × max(presented high, advertised), so the largest value is always at 80 %. It is for drawing only and is never shown as a number. It is left out when everything is zero.

## 11. Confidence and explanation codes

The response carries **codes plus typed params**, never localized prose. The contract enumerates every code and its params, and clients map them to localized text.

### 11.1 Confidence

`level = min(base(consumption_basis), caps…)`, with `high > medium > low`. `factors` lists the base factor first, then each applying cap in the order of this table:

| Factor | Effect |
|---|---|
| `consumption_measured` / `consumption_official_rating` / `consumption_estimate` | Base level per §5.3 (always present, first) |
| `consumption_outside_typical_range` | Caps at `low` |
| `energy_price_stale` | Caps at `medium` |
| `toll_not_included` | Caps at `low`: `trip.has_toll` is true and no `toll` expense is given |

Date rules:

- `evaluated_at` is injected by the application layer (the domain never reads a clock). It is truncated to whole seconds and serialized as RFC 3339 UTC with a `Z` suffix and no fractional seconds, e.g. `2026-12-03T12:00:00Z`. Python's default `isoformat()` (`+00:00`, microseconds) is not acceptable.
- `evaluation_date` = the **UTC calendar date** of `evaluated_at`.
- `age_days = evaluation_date − observed_on`, in whole days.
- **Stale** iff `age_days > 31` (E10 = 32 days stale; E11 = 31 days not stale).
- **Future** iff `observed_on > evaluation_date + 1 day` → 422 (E12 accepted at +1, X14 rejected at +2). The one-day tolerance covers time zones ahead of UTC.
- A missing `observed_on` adds the assumption `energy_price_date_unknown` and **no cap** (decision D6).

Confidence describes how reliable the inputs are. It is not a statistical probability.

### 11.2 Codes (each array is ordered as listed)

| Kind | Code | When | Params |
|---|---|---|---|
| assumption | `cost_sharing_method` | always | `method`, `divisor` |
| assumption | `advertised_price_per_passenger` | advertised supplied | — |
| assumption | `distance_as_provided` | always | — |
| assumption | `energy_price_as_provided` | always | — |
| assumption | `energy_price_date_unknown` | no `observed_on` | — |
| assumption | `consumption_constant_conditions` | always | — |
| assumption | `consumption_band` | always | `basis`, `lower_pct`, `upper_pct` |
| assumption | `route_speed_matched` | route match applied (§5.8) | — |
| assumption | `official_rating_may_understate` | basis `official_rating`, no gap known (§5.8) | — |
| assumption | `real_world_gap_applied` | WLTP gap applied (§5.8) | `gap_percent` |
| assumption | `rating_already_adjusted` | cycle `epa_label` (§5.8) | — |
| assumption | `ev_charging_losses_may_be_excluded` | `electricity` | — |
| limitation | `excludes_vehicle_operating_costs` | always | — |
| limitation | `no_tolls_included` | no `toll` expense supplied | — |
| limitation | `no_currency_conversion` | comparison `not_comparable` | `estimate_currency`, `advertised_currency` |
| warning | `consumption_outside_typical_range` | §5.2 rule 2 | `typical_min`, `typical_max`, `unit` (input unit) |
| warning | `official_rating_below_typical_range` | §5.2 rule 1 | `typical_min`, `typical_max`, `unit` (input unit) |
| warning | `energy_price_stale` | §11.1 | `observed_on`, `age_days` |
| warning | `energy_price_zero` | energy price = 0 | — |
| warning | `toll_on_route_not_included` | `trip.has_toll` is true and no `toll` expense is given | — |

Adding a code is a contract minor-version change plus new frontend translations.

## 12. Edge cases

| Case | Behaviour | Fixture |
|---|---|---|
| Distance 0 | 422 `value_out_of_range` at `/trip/distance/value` (decision D10). A parking-only cost is not a trip to evaluate. | E4 |
| Energy price 0 | Valid; warning `energy_price_zero`. | E14 |
| Zero trip expenses (price 0, no expenses) | Ranges `0.00–0.00` (step = minor unit); advertised 0 → `within_range` | — |
| Official rating < 2 L/100 km | Warning `official_rating_below_typical_range`, no confidence cap (D11) | E24 |
| Occupants outside 2–8 | 422 `value_out_of_range` at `/occupancy/occupant_count` | X17, X18 |
| Advertised on a presented bound | `within_range` (inclusive) | E16 |
| Rounding boundaries | Exact arithmetic decides | E17, E18, E19 |
| Difference in (−0.005, 0) | `"0.00"`, never `"-0.00"` | E21 |
| Maximum inputs | Outputs fit the pattern | E20 |
| Different advertised currency | Estimate returned; `not_comparable`; limitation `no_currency_conversion` | E5 |
| Expense currency ≠ energy-price currency | 422 `currency_mismatch` per offending expense | E6, X15 |
| Consumption 0 in an inverse unit | 422 `value_out_of_range` | X05 |
| Negative, exponent, localized or whitespace decimals | 422 `invalid_decimal` | X01, X02, X16 |
| Numbers where strings are expected, floats as integers | 422 `invalid_type` | X12 |
| Trailing zeros beyond minor units | Accepted | E22 |
| PHEV | The user picks one energy type; mixed mode unsupported. A low official rating gets an explanatory warning (§5.2). | E24 |
| Fuel also entered as an expense | Not detectable; prevented by UI guidance (§10.3). M2 must de-duplicate provider and user tolls. | — |

## 13. Product-owner decisions

### 13.1 Decided (product owner, 2026-12-03)

| # | Decision | Where applied |
|---|---|---|
| D1 | Uncertainty bands: measured ±10 %, official rating −10 %/+20 %, rough estimate ±20 % | §5.3 |
| D2 | Price staleness threshold: 31 days | §11.1, §5.6 L11 |
| D3 | The comparison uses the **displayed, rounded** contribution range, not the exact estimate | §10.2 |
| D4 | `difference_from_point` appears only in the detailed breakdown, never as the headline | §10.2 |
| D5 | The "passengers together" field (`advertised_total_all_passengers`) is **removed permanently** | §10.2 |
| D6 | A missing price date is disclosed (`energy_price_date_unknown`) and does **not** reduce confidence | §11.1 |
| D7 | Keep the contribution-by-occupancy table, with occupants explicitly including the driver | §8 |
| D8 | The cost breakdown and confidence factors satisfy "most influential factors" for the MVP | §1 |
| D9 | Exact-fraction arithmetic and all existing regression fixtures are preserved | §3, §15 |
| D10 | Numerical limits L1–L15 approved. **Zero-distance trips are rejected** as invalid (L1 is `0 < d`); the `zero_distance` warning no longer exists | §5.1, §5.6, §12; E4 |
| D11 | An official liquid rating below 2 L/100 km gets an explanatory warning but does **not** by itself reduce confidence to `low` | §5.2, §11.2; E24 |
| D12 | Occupancy option C: the input is **`occupant_count`**, 2–8, **including the driver**; the contribution table covers 2–8 occupants | §5.1, §7, §8, L10; E20, X17, X18 |

### 13.2 Open items (non-blocking; M0 closed)

The former items were decided: limits as D10/D11, occupancy as D12 (option C). The options considered are recorded in [M0-review-resolution.md](../reviews/M0-review-resolution.md) and the round-3 review. Three confirmations remain open. Until the product owner decides, the current rules stand.

1. **Scope of D11** (§5.2 scope note): the rule applies to every liquid vehicle with an official rating below 2 L/100 km, because v1 has no powertrain field.
2. **Hard minimum for plug-in hybrid ratings** (review Q-44): official PHEV ratings below 0.5 L/100 km would be rejected by L2. Whether such ratings occur has not been verified.
3. **Comparison for low official ratings** (review Q-45): without a cap, a PHEV estimate based on its official rating can label an offer `above_range` when real consumption is probably higher. The warning and the `official_rating_may_understate` assumption disclose this.

   **Interim client rule (product owner, 2026-12-04, review Q-80).** If `warnings` contains `official_rating_below_typical_range`, clients show **no comparison position label** (below, within or above). They show the advertised price, the presented range and an explanation instead.
   - This decides presentation only: the API response, methodology v1.0.0 and the fixtures are unchanged.
   - Q-81 (plug-in hybrids rated at 2 L/100 km or more) cannot be detected in v1. For those, clients show the `official_rating_may_understate` assumption next to the comparison.
   - The full decision on Q-45 and Q-80 to Q-83 is still due at the pre-M3 review.

## 14. Versioning

- `methodology_version` (this document, semver) is returned with every result. Any change to formulas, constants, bands, bounds, rounding or codes bumps it: patch for a fix, minor for added behaviour, major for a semantic change.
- Methodology constants live in versioned domain code, **not** in environment configuration.
- `contract_version` equals the OpenAPI `info.version`.

## 15. Worked examples

The fixtures in `contracts/fixtures/evaluations/` are normative. Each contains the full expected response, computed with exact rational arithmetic, generated independently of the implementation and verified by Agent 5. Summary (evaluated at 2026-12-03T12:00:00Z):

| ID | Input summary (occupants include the driver) | Energy cost | Trip exp. | Contribution | Presented (step) | Comparison | Confidence |
|---|---|---|---|---|---|---|---|
| E1 | 350 km · 6.5 L/100 km official · 1.80 EUR/L · 3 occupants incl. · adv 15.00 | 40.95 | 40.95 | 13.65 | 12–17, pt 14 (1) | within, +1.35 | medium |
| E2 | 220 mi · 30 mpg_us measured · 3.60 USD/gal_us · toll 12.00 · 4 occupants passengers-only · adv 20.00 | 26.40 | 38.40 | 12.80 | 11–14, pt 13 (1) | above, +7.20 | high |
| E3 | 120 km · 150 Wh/km official · 35 JPY/kWh · 2 occupants incl. · adv 1000 | 630 | 630 | 315 | 280–380, pt 320 (10) | above, +685 | medium |
| E4 | 0 km (zero distance) | 422 `value_out_of_range` at `/trip/distance/value` (D10) | | | | | |
| E5 | E1 with adv 15.00 USD | 40.95 | 40.95 | 13.65 | 12–17 (1) | not_comparable | medium |
| E6 | E1 + toll 4.00 USD | 422 `currency_mismatch` at `/additional_expenses/0/currency` | | | | | |
| E7 | 100 km diesel · 40 mpg_imp measured · 1.50 GBP/L · 2 occupants incl. | 10.59 | 10.59 | 5.30 | 4.7–5.9, pt 5.3 (0.1) | not_requested | high |
| E8 | 100 km · 18 km/L estimate · 1.40 EUR/L · 5 occupants incl. · adv 4.00 | 7.78 | 7.78 | 1.56 | 1.2–1.9, pt 1.6 (0.1) | above, +2.44 | low |
| E9 | E1 with adv 10.00 | 40.95 | 40.95 | 13.65 | 12–17 (1) | below, −3.65 | medium |
| E10 | E1 measured, price observed 32 days earlier | 40.95 | 40.95 | 13.65 | 12–16 (1) | within | medium (stale cap) |
| E11 | as E10, 31 days | 40.95 | 40.95 | 13.65 | 12–16 (1) | within | high |
| E12 | as E10, observed tomorrow | 40.95 | 40.95 | 13.65 | 12–16 (1) | within | high |
| E13 | 80 km · 30 L/100 km measured · 7.00 GBP/gal_imp · 3 occupants incl. · adv 10.00 | 36.95 | 36.95 | 12.32 | 11–14, pt 12 (1) | below, −2.32 | low (typical-range cap) |
| E14 | 60 km · 6 km/kWh measured · 0 EUR/kWh · parking 4.00 · 2 occupants incl. · adv 2.00 | 0.00 | 4.00 | 2.00 | 2.0–2.0 (0.1) | within, 0.00 | high |
| E15 | 250 km LPG · 9.5 L/100 km official · 0.075 KWD/L · toll 0.500 + parking 1.250 · 4 occupants passengers-only · adv 1.500 · MOCK provider distance | 1.781 | 3.531 | 1.177 | 1.1–1.3, pt 1.2 (0.1) | above, +0.323 | medium |
| E16 | 150 mi · 3.5 mi/kWh official · 0.20 USD/kWh · 2 occupants incl. · adv = presented high | 8.57 | 8.57 | 4.29 | 3.8–5.2, pt 4.3 (0.1) | within (on bound) | medium |
| E17 | 90 km · 9 km/L estimate · 1.00 EUR/L · 2 occupants incl. | 10.00 | 10.00 | 5.00 | energy 8–12 (1) | not_requested | low |
| E18 | 100 km · 9 km/L estimate · 1.50 EUR/L · 2 occupants incl. | 16.67 | 16.67 | 8.33 | 6–10, pt 8 (1) | not_requested | low |
| E19 | 100 mi · 20 mpg_us official · 2.50 USD/gal_us · 2 occupants incl. · adv 7.55 | 12.50 | 12.50 | 6.25 | 5.6–7.5, pt 6.3 (0.1) | above, +1.30 | medium |
| E20 | Maximum valid inputs (20 000 km, 200 kWh/100 km, 10 000 000 EUR/kWh, 10 × 1e9 expenses, 8 occupants passengers-only (divisor 7), adv 1e9) | 400000000000.00 | 410000000000.00 | 58571428571.43 | 47e9–70e9, pt 59e9 (1e9) | below | low |
| E21 | 100 km · 18 km/L estimate · 1.40 EUR/L · 4 occupants incl. · adv 1.94 | 7.78 | 7.78 | 1.94 | 1.5–2.4, pt 1.9 (0.1) | within, **0.00** | low |
| E22 | E3 with adv "1000.00" JPY | 630 | 630 | 315 | 280–380 (10) | above, +685 | medium |
| E23 | 100 km · 117.61 mpg_us measured · 1.50 EUR/L · 2 occupants incl. | 3.00 | 3.00 | 1.50 | 1.3–1.7, pt 1.5 (0.1) | not_requested | low; warning bounds 9.41–117.60 (inward) |
| E24 | 100 km · 1.5 L/100 km **official** · 1.80 EUR/L · 2 occupants incl. · adv 2.00 | 2.70 | 2.70 | 1.35 | 1.2–1.7, pt 1.4 (0.1) | above, +0.65 | medium; `official_rating_below_typical_range` (D11) |
| E25 | Outside typical range **and** stale price | 43.20 | 43.20 | 14.40 | 12–16, pt 14 (1) | not_requested | low; two cap factors |
| E26 | `additional_expenses` omitted (echoed as `[]`) | 18.70 | 18.70 | 6.23 | 5.6–6.9, pt 6.2 (0.1) | above, +1.77 | high |
| E27 | Ferry and other expenses · 4 occupants incl. | 39.90 | 88.40 | 22.10 | 21–24, pt 22 (1) | below, −2.10 | high |
| E28 | E11 evaluated at 23:59:59Z (31 days) | 40.95 | 40.95 | 13.65 | 12–16 (1) | not_requested | high |
| E29 | E11 evaluated at 00:00:00Z the next day (32 days) | 40.95 | 40.95 | 13.65 | 12–16 (1) | not_requested | medium (stale cap) |
| E30 | 100 km · **exactly 2 L/100 km official** · 1.80 EUR/L · 2 occupants incl. | 3.60 | 3.60 | 1.80 | 1.6–2.2, pt 1.8 (0.1) | not_requested | medium; no warning (inclusive bound) |
| E31 | 100 km diesel · 50.01 km/L official · 1.60 EUR/L · 2 occupants incl. · price 63 days old | 3.20 | 3.20 | 1.60 | 1.4–2.0, pt 1.6 (0.1) | not_requested | medium; warnings `official_rating_below_typical_range` (4.00–50.00 km_per_l) then stale |
| E32 | 400 km · 5.0 L/100 km WLTP gasoline (used: 6.02) · 2.00 EUR/L · 4 occupants incl. · adv 12.00 | 48.16 | 48.16 | 12.04 | 10–14, pt 12 (1) | within, −0.04 | medium |
| E33 | 400 km · 4.8 L/100 km WLTP diesel with phases, 75 % motorway (route 5.04, used 5.88) · 1.70 EUR/L · 3 occupants incl. · adv 15.00 · toll road, no toll entered | 40.00 | 40.00 | 13.33 | 11–16, pt 13 (1) | within, +1.67 | low (toll cap) |
| E34 | 200 mi · 32 mpg_us EPA label · 3.20 USD/gal_us · toll 6.50 · 2 occupants incl. · adv 20.00 | 20.00 | 26.50 | 13.25 | 11–15, pt 13 (1) | above, +6.75 | medium |
| E35 | 300 km · 165 Wh/km WLTP (used 20.13 kWh/100 km) · 0.25 EUR/kWh · 3 occupants incl. | 15.10 | 15.10 | 5.03 | 4.2–5.8, pt 5.0 (0.1) | not_requested | medium |
| E36 | 50 km town route · 7.5 L/100 km WLTP LPG with phases (route 8.50, no gap) · 1.00 EUR/L · 2 occupants incl. · adv 3.00 | 4.25 | 4.25 | 2.13 | 1.9–2.6, pt 2.1 (0.1) | above, +0.88 | medium |

Validation fixtures X24–X29 cover the rules of §5.8.

Validation fixtures X01–X23 (with E4 and E6) cover every 422 error code and the precedence rules of §5.4: X17/X18 occupants 9 and 1; X19 an unknown currency skips the decimal-places check; X20 an impossible date; X21 `null`; X22 a provider field on a user source; X23 `too_many_items` suppresses item errors. R01 is the expected `GET /v1/reference` body.

### Hand-check of E1

350 × 6.5 ÷ 100 = 22.75 L; × 1.80 = 40.95 EUR; 3 occupants including the driver, `equal_including_driver` → ÷ 3 = 13.65.
Band −10 %/+20 %: 12.285 – 16.38. Step = 10^(1−1) = 1 → 12 – 17, point 14. 15.00 ∈ [12, 17] → `within_range`.

### Hand-check of E33

Shares: 10, 30, 60 and 300 of 400 km = 2.5, 7.5, 15 and 75 %. Route rating = 0.025 × 6.0 + 0.075 × 4.8 + 0.15 × 4.2 + 0.75 × 5.2 = 5.04. With the diesel gap: 5.04 × 1.167 = 5.88168 L/100 km.
400 km → 23.52672 L × 1.70 = 39.995424 EUR ÷ 3 = 13.331808. Band ±15 %: 11.33–15.33 → 11–16, point 13.

### Hand-check of E19 (why exact arithmetic matters)

100 mi ÷ 20 mpg_us = 5 US gal × 2.50 = 12.50 USD exactly; 2 occupants including the driver → ÷ 2 = 6.25.
High = 12.50 × 1.2 ÷ 2 = **7.5 exactly** → step 0.1 → presented high 7.5. An advertised 7.55 is `above_range`.
With 28-digit `Decimal` through the canonical path, high becomes 7.5000…01 → ceil 7.6 → `within_range`, which is wrong.
