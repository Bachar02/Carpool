# M1 Independent Assessment: PHEV and Consumption Evidence (Q-44, Q-45, D11 scope, R-03)

**Author:** Agent 5, second instance (independent of the backend reviewer). **Date:** 2026-12-04.
**Input assessed:** [phev-and-consumption-evidence.md](../data/research/phev-and-consumption-evidence.md) (Agent 4), [calculation-spec.md](../domain/calculation-spec.md) §5.2, §5.3, §5.6 (L2, L3), §10.3, §13.2, [risk-register.md](../architecture/risk-register.md) R-03, R-08, R-11.
**Status:** input for product-owner decisions due before M3. **Nothing here changes a rule during M1**, and nothing here recommends changing one during M1.

Labels:

- **[retrieved]**: I opened the page or PDF myself and read the figure there. PDFs were downloaded and their text extracted locally.
- **[snippet]**: the figure appeared only in a search-result summary. I did not open the page, so it is unverified.
- **[inference]**: my own reasoning or arithmetic.

Findings are numbered from Q-80. The frontend review continues the sequence in [M1-frontend-review.md](M1-frontend-review.md).

---

## 1. Verification of Agent 4's key claims

| # | Agent 4 claim | Source | My result | Notes |
|---|---|---|---|---|
| V1 | C 300 e (pre-2025): "combined fuel consumption, weighted 0.7 – 0.5 l/100 km", 16–12 g/km, 19.8–17.8 kWh/100 km, page dated 6 April 2023 | S4 | **Confirmed** [retrieved] | Exact wording and date match. |
| V2 | GLC Coupé 400 e: 0.5 l/100 km combined, 7.6 battery empty | S7 | **Confirmed** [retrieved]. Agent 4 had only a snippet. | ADAC page: "0,5 l/100 km" combined (WLTP), "7,6 l/100 km" battery empty, **"Euro 6e (WLTP) 36EA"**, 128 km electric range, 04/24–06/25. |
| V3 | C 300 e Euro 6e-bis: 2.3 l/100 km combined, 7.1 battery empty | S5 | **Confirmed** [retrieved] | "Euro 6e-bis (WLTP) 36EB", 108 km electric range, 04/25–08/26. S6 (facelift, 2.1/6.9) not checked. |
| V4 | ISI/ICCT 2022: real world 4.0–4.4 (private) and 7.6–8.4 (company) vs 1.6–1.7 l/100 km WLTP; "three to five times"; country ratios 2.5–3.5 and 4–5; electric share 45–49 % / 11–15 % vs 70–85 % assumed; about 9,000 vehicles; "varies greatly between vehicle models and users"; long-distance driving listed as a cause | S1 | **Confirmed**, all sub-claims [retrieved] | Not in Agent 4's summary: the same fact sheet suggests incentives only for users who show "about 2 l / 100 km" in real use. That supports 2 L/100 km as a realistic real-world floor. |
| V5 | European Commission, 2021 registrations: ICE about 20 % above WLTP, petrol +23.7 %, diesel +18.1 % (1–1.5 l/100 km); PHEV 3.5 times (4 l/100 km); sample 600,000 cars, 10.6 % of 2021 cars | S2 | **Confirmed** [retrieved] | The quotes are verbatim. |
| V6 | OBFCM, about 1 million PHEVs registered 2021–2023: mean 5.9 l/100 km (about +300 %); CD mode about 2.8, CS mode 7.4; "never falls below" 2.8; gap >300 % / about 100 % / about 40 % under the rules until 2024 / for 2025–26 / from 2027; dₙ 800 / 2,200 / 4,260 km | S3 | **Confirmed** [retrieved] | Agent 4 quotes "20% average of ICE vehicles". That phrase is **not verbatim**. S3 says PHEVs would need to consume "only 20% more than their type approval values, as is currently the case for vehicles with combustion engines only". The substance is the same. |
| V7 | TNO: BEV WLTP gap 13 % (2020) → 22 % (2024), about 45,000 EVs, WLTP at 23 °C; whether charging losses are included "is not stated" | S8 | **Confirmed** [retrieved] | The page does not say whether the 13 %/22 % figures include charging losses. It does say that WLTP does not account for "charging losses at different rates". |
| V8 | EPA MY2024–2026 statistics (Conventional n=1944, 6.03 / 7.59 / 11.20 / 15.68 / 26.13; Hybrid; PHEV `comb08` n=122, 4.52–18.09; BEV n=927, 14.38 / 17.09 / 23.49 / 31.13 / 44.58; extremes Mirage, Bugatti, Lucid, Hummer) | S10 | **Confirmed** [retrieved, re-analysed independently from `vehicles.csv.zip`] | Every n, min, median and max matches, and so do the Conventional, Hybrid, PHEV and BEV p5/p95. Diesel p5/p95 differ by percentile method (mine 9.32/11.50 vs 9.41/11.20). That does not matter. |
| V9 | Proposals to freeze the utility factor are "[snippet] only and unverified" | — | **Now confirmed in substance** [retrieved] | S3 states that "some have also proposed to suspend the upcoming adjustments". Reuters via TimesLIVE (30 Nov 2026) reports that the Commission **proposed** postponing the update "until 2030" for vehicles "having an electric range of at least 80km". It is a proposal: member states and Parliament may object. [TimesLIVE/Reuters](https://www.timeslive.co.za/motoring/2026-11-30-eu-set-to-delay-plug-in-hybrid-emissions-rating-update-until-2030/) |
| V10 | No official PHEV rating below 0.5 L/100 km found | — | **Not contradicted** | My searches for "0,4 l/100 km" / "0.4 l/100 km" weighted ratings and for "0.3 l/100km" PHEVs found no instance [snippet-level negative result]. This is not proof of absence. The EEA query is still outstanding. |

Not accessed by me: S6, S9 (ORNL), S11 (ICCT 2026, 403 for Agent 4), S12, and the EEA dataset.

**Overall:** Agent 4's evidence is accurately reported. I found no material misquotation. Two items Agent 4 marked as snippets are now retrieved (V2, V9). The one paraphrase presented as a quotation (V6) does not change the meaning.

## 2. Counter-evidence and missing perspectives

1. **Ratings just below the D11 threshold of 2 L/100 km are not the only problem.** The EU utility-factor change for new type approvals from 2025 (dₙ 2,200 km) produces long-range PHEV ratings of about **2.1–2.3 L/100 km** (V3; S6 per Agent 4). These are *above* 2, so they get **no warning at all**. Yet S3 projects the mean real-world gap under these rules at **"approx. 100%"** [retrieved]. If the Commission's freeze is adopted (V9), long-range PHEVs keep this rating regime until 2030. A growing share of new PHEVs will therefore be rated around 2.0–2.5 L/100 km with no warning. See Q-81.
2. **A weighted PHEV rating has an electricity component as well as a fuel one.** V1: 0.5–0.7 L **and** 17.8–19.8 kWh per 100 km. The v1 model takes one energy type, so a user who enters the weighted litres figure drops the electricity cost entirely. Even a trip that followed the test-cycle weighting exactly would be under-costed. [inference] See Q-82.
3. **The `measured` basis is also exposed.** A PHEV driver's trip-computer lifetime average reflects their commuting mix. S3 gives the fleet CD-mode average as 2.8 and the overall mean as 5.9 L/100 km [retrieved]. A frequently charged PHEV can show a long-run average of about 2.5–3.5 L/100 km. That is inside the typical range, gets `high` confidence and ±10 %, and is applied to a long carpool trip that will run mostly in charge-sustaining mode (7.4 L/100 km per S3). No rule detects this. [inference] See Q-83.
4. **Markets outside the EU and US.**
   - **NEDC-era ratings:** BMW i3 REx at 0.6 l/100 km NEDC [snippet: BMW press caption, ADAC catalogue and others via search summary]. Older NEDC PHEV/REx ratings sit close to the 0.5 floor, and NEDC-rated used cars remain on the road.
   - **China:** BYD markets NEDC low-battery figures of 2.6–2.9 L/100 km. China's MIIT official figure for the same 80 km Qin L variant was reportedly 3.8 L/100 km (WLTC) [snippet: carnewschina.com, news.metal.com]. Chinese consumers see several cycles quoted (NEDC, WLTC, CLTC) and "low-battery" figures. Users may enter any of them under `official_rating`. Not verified.
   - **Australia:** ADR 81/02 (NEDC-based) gives the Outlander PHEV 1.5 L/100 km [snippet: carexpert.com.au]. A new ADR 81/03 exists [snippet]. Not verified.
   - **UK:** Which? (2021) [retrieved]. Official PHEV claims up to 313.0 mpg (imperial) for the Mercedes GLE, about 0.90 L/100 km. Measured values 61 % below claims on average across 22 models (in mpg terms). L2 accepts these values (mpg_imp hard max 564.96).
   - **Japan and India:** not researched (gap).
5. **No source contradicts the PHEV gap direction.** Every retrieved source shows real-world PHEV fuel use far above official weighted ratings. I found none showing the opposite at fleet level.

## 3. What the user sees today: worked example (spec formulas, exact arithmetic)

Input: 300 km · gasoline · **1.0 L/100 km `official_rating`** · 1.80 EUR/L · 3 occupants including the driver · `equal_including_driver` · advertised 5.00 EUR.

By hand (cross-checked with an independent `Fraction` script in my scratch area):

| Step | Computation | Exact | Displayed |
|---|---|---|---|
| energy_quantity | 300 × 1.0 ÷ 100 | 3 L | `3.00` |
| energy_cost | 3 × 1.80 | 5.40 EUR | `5.40` |
| trip_expenses | 5.40 + 0 | 5.40 | `5.40` |
| contribution | 5.40 ÷ 3 | 1.80 | `1.80` |
| band (official) | −10 % / +20 % | low 5.40 × 0.9 ÷ 3 = 1.62; high 5.40 × 1.2 ÷ 3 = 2.16 | — |
| step (§9.2) | 10⁰ ≤ 2.16 < 10¹ → e = 0; step = max(10⁻¹, 10⁻²) | 0.1 | — |
| presented | floor(16.2)·0.1; floor(18 + ½)·0.1; ceil(21.6)·0.1 | | **1.6 – 2.2, point 1.8** |
| comparison | 5.00 > 2.2 | | **`above_range`**, difference_from_point `3.20` (detail only) |
| confidence | base `official_rating`, no cap (D11) | | **`medium`** |
| codes | warning `official_rating_below_typical_range` (2.00–25.00 l_per_100km); assumptions incl. `consumption_band` (official, 10, 20), `official_rating_may_understate`; limitations `excludes_vehicle_operating_costs`, `no_tolls_included` | | |

The same trip at realistic consumption from the retrieved evidence (point contribution per person, exact):

| Consumption scenario (source) | L/100 km | Litres | Trip expenses | Contribution | Same 5.00 offer would be |
|---|---|---|---|---|---|
| Official weighted rating (input) | 1.0 | 3.0 | 5.40 | 1.80 | **above** (as shown) |
| Fleet CD-mode floor, "never falls below" (S3) | 2.8 | 8.4 | 15.12 | 5.04 | within |
| Private-car real-world average (S1) | 4.0–4.4 | 12.0–13.2 | 21.60–23.76 | 7.20–7.92 | below |
| OBFCM mean (S3) | 5.9 | 17.7 | 31.86 | 10.62 | below |
| Battery-empty ratings (S5, S7) | 7.1–7.6 | 21.3–22.8 | 38.34–41.04 | 12.78–13.68 | below |
| Charge-sustaining mean (S3) | 7.4 | 22.2 | 39.96 | 13.32 | below |

The "would be" column is my inference. It treats each scenario's contribution as the point of a range computed the same way.

**Reading:** the 5.00 EUR offer is *below* the passenger's share at every real-world consumption level in the evidence, including the best-case fleet floor (5.04). The product labels it **`above_range`** with `medium` confidence. The label can be **inverted**, not merely imprecise.

How much band widening would be needed: the presented high reaches 5.0 only if the exact high exceeds 4.9, i.e. 1.80 × (1 + u) > 4.9, so **u > 172 %**. Covering the charge-sustaining case would need **u ≈ +640 %** (verified by script: +180 % gives 1.6–5.1 `within`; +640 % gives 1.0–14). Widening the band cannot fix this case without making the range meaningless.

### Is the label misleading, and how well do the mitigations work?

- **§10.3 compliance.** The approved wording ("This offer is above the estimated fuel-sharing contribution range"), shown with exclusions and confidence, is *formally* neutral. But the spec is satisfied while the content is probably wrong in the driver's disfavour. R-08 (users read `above_range` as overcharging) is realised in its worst form: neutral words on a wrong-direction label. CLAUDE.md §6 ("Never make unsupported accusations") and §16 ("must explain the price comparison without misleading the user") are at risk even though no forbidden word is used.
- **`official_rating_below_typical_range` warning.** This is the right signal, but it is a parameterised code. Its strength depends entirely on M3 copy and placement, and **no copy exists yet**: `frontend/src/i18n/messages/en.json` has only shell strings. It does not change the label, the range or the confidence. A `medium` confidence beside an `above_range` label tells the user the estimate is moderately reliable, which the evidence contradicts.
- **`official_rating_may_understate` assumption.** It is attached to *every* official rating, including ICE ratings with about a 20 % gap. It therefore cannot tell the reader that this case is off by a factor of 3–7. It is a weak mitigation here.
- **Coverage gaps.** The mitigation covers only official ratings < 2 L/100 km. It misses Euro 6e-bis PHEVs at 2.0–2.5 (Q-81), the dropped electricity component (Q-82) and PHEV `measured` averages (Q-83).

**Verdict [inference]:** for low-rated PHEVs the current rules give an `above_range` label that is *likely misleading*. The two mitigations disclose the problem but do not prevent it. That is acceptable for M1, where there is no UI, but not for an M3 user-facing release.

## 4. Options for the product owner

"Contract", "methodology" and "fixtures" give the impact of each option. Methodology changes follow spec §14. **Fixture changes interact with decision D9** ("all existing regression fixtures are preserved"). Any option that changes the output of an existing fixture (E24, E30, E31, or every official-rating fixture for band changes) needs D9 to be explicitly amended for that fixture, or a versioned fixture set. That is a product-owner call.

### 4.1 Q-44: L2 hard minimum (0.5 L/100 km, inclusive)

| Option | Effect | Methodology | Contract | Fixtures |
|---|---|---|---|---|
| **A. Keep 0.5 inclusive** | Every official rating found (exactly 0.5; NEDC 0.6) is accepted. A hypothetical 0.4 gives a 422. | none | none | none |
| B. Lower to 0.1–0.3 | No plausible rating is rejected. The typo guard weakens a little (e.g. "0.3" meant as 3). Every accepted value in 0.1–0.5 still yields a useless estimate. | minor bump | `ReferenceData` values change (schema does not) | R01 and L2-derived bounds; new boundary fixtures |
| C. Keep 0.5 and make the M3 422 copy for a too-low liquid rating suggest the "battery empty" figure or a measured value | Turns a dead end into guidance | none | none (existing error code and pointer) | none |

**Recommendation: A + C.** Confidence: **medium-high**. No evidence shows a sub-0.5 rating. A rating at 0.5 is already about 12–15× below charge-sustaining consumption, so accepting 0.4 would not help the user. Condition: Agent 4 runs the EEA minimum-PHEV query when the service is back (M2). If ratings below 0.5 appear, revisit B.

### 4.2 Q-45 and D11 scope: comparison for low official ratings

| Option | Effect | Methodology | Contract | Fixtures |
|---|---|---|---|---|
| A. Keep warning-only (status quo) | Inverted labels possible (§3) | — | — | — |
| B. Cap confidence at `low` when D11 fires | Stronger signal; the label is still wrong-direction. Reverses part of D11. | minor | none (existing factor; new factor code would be minor) | E24, E31 confidence change |
| C. Widen the upper band for low official ratings | Needs about +170 % to +640 % (§3); the range becomes uninformative | minor/major | none | E24, E31 |
| D. Suppress the comparison when D11 fires (estimate shown; `status: not_comparable`, new reason such as `consumption_basis_unreliable`), or soften it to "not assessed" | Removes the wrong-direction label for < 2 L/100 km. Still misses Q-81/Q-82/Q-83. | minor | **new enum value** (contract minor) plus new frontend copy | E24 comparison changes; new fixtures |
| E. Add a powertrain question ("Is this a plug-in hybrid?"). If yes, ask for the battery-empty / charge-sustaining figure (published in EU sources next to the weighted value, S5/S7; EPA `comb08` for PHEVs is already gasoline-only per Agent 4) or a measured value, and disclose that the electric share is not credited | Fixes Q-81/Q-82/Q-83 at source. Errs toward the driver, which fits the fairness philosophy. | minor (new input, new assumption codes) | **request schema change** (contract minor), new codes | new fixtures; existing ones unchanged if the field is optional |

**Recommendation: E for M3, with D as the fallback for any official liquid rating < 2 L/100 km when the powertrain answer is absent.** Confidence: **medium** on the direction, **low** on the exact UX and formula, which need Agent 1/2 design and product-owner approval of the pricing semantics. Rationale:

- A and B leave a wrong-direction label in place.
- C destroys the range's usefulness.
- D alone cannot detect Euro 6e-bis-rated PHEVs at 2.0–2.5.
- E is the smallest change that addresses the root cause (missing powertrain), and the evidence shows the needed figure is published.

Using the charge-sustaining figure for the whole trip overstates cost for short trips within electric range. Carpool trips are mostly long, but that is an assumption, not data, so it must be disclosed.

**D11 scope (§13.2 item 1).** Without a powertrain field, D11 also fires for any non-PHEV liquid vehicle with an official rating < 2 L/100 km. The EPA data has no conventional or hybrid rating below 4.13 L/100 km (V8), so in practice this affects almost only PHEVs and REx vehicles. **Recommendation: confirm the current scope** (confidence medium-high). The issue is coverage *above* 2 (Q-81), not over-coverage below it.

### 4.3 R-03: band evidence

| Option | Effect | Methodology | Contract | Fixtures |
|---|---|---|---|---|
| A. Keep bands, disclose (status quo) | Official band upper edge ≈ fleet-mean gap for WLTP ICE and BEV | — | — | — |
| B. Widen or re-centre the official band (e.g. −10/+30) | Fleet means for WLTP petrol (+23.7 %), diesel (+18.1 %) and BEV (+22 %) fall inside rather than at or beyond the edge. EPA-adjusted ratings (about unbiased per S9, not retrieved by me) are still covered. | minor or major (Agent 1 to classify per §14) | `consumption_band` params change; no schema change | **every official-rating fixture** (E1, E3, E5, E9, E15, E16, E19, E24, E30, E31, …) → needs D9 amendment |
| C. Regime-specific bands (WLTP vs EPA vs NEDC) | Best calibrated; needs a regime input or provider metadata | minor | request or provider field | new fixtures |
| D. Defer until real trip data exists | No change | — | — | — |

**Recommendation: D for the band values, plus a disclosure change for M3.** M3 copy must not describe the official band as conservative or as covering most drivers: S9 (via Agent 4) puts the individual 95 % interval at about ±7 MPG, and the WLTP fleet mean sits at the band's upper edge. Revisit B or C together with Q-45 option E, since both are methodology bumps and would best ship as one version. Confidence: **medium**. The evidence for the WLTP mean gap is strong (EC, OBFCM, TNO), but the right band *width* depends on the dispersion, which no retrieved source quantifies for trip-level use.

## 5. Empirical status of the current numbers

The product must not claim that any of these is empirically validated.

| Number | Status | Basis |
|---|---|---|
| Measured band ±10 % | **Untested** | No retrieved evidence on trip-to-trip variability around a driver's own average. For PHEVs, a measured lifetime average can be far below long-trip consumption (Q-83) [inference]. |
| Official band −10/+20 % | **Partly contradicted** for WLTP (ICE fleet mean +18 to +24 %, petrol mean outside the band; BEV mean +22 %). Mean **contained** for EPA-adjusted ratings (S9 via Agent 4, not retrieved by me). **Strongly contradicted** for PHEV weighted ratings (×2.5–5 fleet; about +100 % even under 2025 rules). | V4–V7, S3 Table 1 |
| Estimate band ±20 % | **Untested** | No evidence on the accuracy of user estimates. |
| L2 hard min 0.5 L/100 km | **Consistent** with evidence (lowest found: exactly 0.5 WLTP; 0.6 NEDC [snippet]); not verified fleet-wide | V2, V10 |
| L2 hard max 100 L/100 km | **Untested**; wide headroom (EPA max 26.13) | V8 |
| L3 typical 2–25 L/100 km | Upper bound **supported** for US light-duty ratings (2 hypercars exceed). Vans and minibuses untested; real-world heavy SUVs may exceed. Lower bound **contradicted as a plausibility limit for PHEV ratings** (fleet mean 1.6–1.7 is below it), which is why D11 exists. Supported for non-PHEV ratings (EPA min 4.13). | V4, V8 |
| D11 threshold 2 L/100 km as a PHEV signal | **Contradicted** as a sufficient detector: Euro 6e-bis PHEVs are rated 2.1–2.3 | V3 |
| L4 1–200 kWh/100 km | **Untested**; wide headroom (EPA max 44.58) | V8 |
| L5 typical 8–40 kWh/100 km | Upper bound **slightly contradicted** (Hummer EV ratings 44.6); lower bound supported (EPA min 14.38) | V8 |

## 6. Findings

### Q-80 — High — Low official PHEV ratings can produce a wrong-direction `above_range` label

- **Evidence:** §3. 300 km, 1.0 L/100 km official, 1.80 EUR/L, 3 occupants, advertised 5.00 → `above_range`, `medium` confidence. Every evidenced real-world consumption (2.8–7.6 L/100 km) puts 5.00 within or below the passenger's share. E24 already pins this behaviour (above, +0.65).
- **Recommendation:** decide Q-45 before M3 (§4.2: option E, with D as the fallback). Until decided, M3 must not ship `above_range` for D11 cases with copy weaker than the warning's. Agent 5 to review that copy.

### Q-81 — High — Euro 6e-bis-rated PHEVs (about 2.0–2.5 L/100 km) get no warning at all

- **Evidence:** V3 (C 300 e 2.3, Euro 6e-bis). S3 Table 1 gives an "approx. 100%" mean gap under 2025–2026 rules. The proposed UF freeze until 2030 (V9) means this rating band persists for long-range PHEVs. These values pass L3 and D11 silently, with the plain official band (+20 %).
- **Recommendation:** treat this as part of the Q-45 decision. A threshold change alone (e.g. D11 at 3 L/100 km) would start catching efficient non-PHEV hybrids and is not recommended without a powertrain signal.

### Q-82 — Medium — The electricity share of a weighted PHEV rating is silently dropped

- **Evidence:** V1 (weighted 0.5–0.7 L **plus** 17.8–19.8 kWh/100 km). Methodology v1 takes one energy type (§1).
- **Recommendation:** cover this in the Q-45 option E design (use the charge-sustaining figure, or disclose the omission explicitly). Add an assumption code if the weighted figure remains accepted.

### Q-83 — Medium — The `measured` basis for PHEVs is unguarded

- **Evidence:** S3 (CD 2.8, CS 7.4, mean 5.9) [retrieved]. A frequently charged PHEV's lifetime average of about 2.5–3.5 L/100 km is inside L3, gets `high` confidence and ±10 %, and is applied to long trips [inference].
- **Recommendation:** include in the option E design. M3 copy for `measured` should say "the average for trips like this one".

### Q-84 — Low — L2 = 0.5 has no evidence against it, but the margin is zero

- **Evidence:** WLTP ratings of exactly 0.5 exist (V1, V2); NEDC 0.6 [snippet]; EEA query outstanding.
- **Recommendation:** keep it (§4.1, A + C). Agent 4 runs the EEA minimum query in M2. M3 copy for the 422 suggests the battery-empty figure.

### Q-85 — Medium — The official band's upper edge is the fleet-mean gap, not a conservative bound

- **Evidence:** V5 (petrol +23.7 %), V7 (BEV +22 %), S3 (ICE about +20 %).
- **Recommendation:** no change in M1. M3 copy must not imply the band covers most drivers. Revisit together with the Q-45 methodology bump (§4.3). Any band change requires a D9 amendment for the affected fixtures.

### Q-86 — Low — Cycle and unit confusion outside the EU (NEDC, CLTC, low-battery claims, MPGe)

- **Evidence:** §2 item 4 [snippets]. Agent 4's MPGe example: 100 "mpg" = 2.35 L/100 km, inside L3, no warning.
- **Recommendation:** M3 input help text names the figure wanted ("fuel used with an empty battery" for PHEVs; "not MPGe"). Agent 4 documents per-market rating cycles in M2 coverage docs.

### Q-87 — Info — Agent 4's evidence is accurately reported

- **Evidence:** 10 claims checked (§1). 9 confirmed outright; 1 confirmed in substance with a non-verbatim quote (V6). The EPA re-analysis was reproduced. Two snippet-level items are upgraded to retrieved (V2, V9).
- **Recommendation:** Agent 4 updates the "[snippet]" labels for S7 and the UF freeze when the document is next revised (not in M1 unless Agent 1 assigns it).

## 7. Sources I accessed

| Source | Access |
|---|---|
| S1 ISI/ICCT fact sheet 2022: <https://www.isi.fraunhofer.de/content/dam/isi/dokumente/cce/2022/PHEV_ISI-ICCT_Fact_Sheet_ENG-Update-2022.pdf> | retrieved (PDF text extracted) |
| S2 European Commission news, 18 Mar 2024: <https://climate.ec.europa.eu/news-other-reads/news/first-commission-report-real-world-co2-emissions-cars-and-vans-using-data-board-fuel-consumption-2024-03-18_en> | retrieved |
| S3 Fraunhofer ISI / Öko-Institut / ifeu policy brief: <https://www.oeko.de/fileadmin/oekodoc/PHEV2025_Policy_Brief_EN_final.pdf> | retrieved (PDF text extracted) |
| S4 Mercedes-Benz C 300 e environmental check: <https://group.mercedes-benz.com/sustainability/environment-climate/decarbonisation/environmental-check/c-300-e-plug-in-hybrid.html> | retrieved |
| S5 ADAC C 300 e (04/25–08/26): <https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mercedes-benz/c-klasse/206/340081> | retrieved |
| S7 ADAC GLC Coupé 400 e: <https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mercedes-benz/glc/254/335022/> | retrieved |
| S8 TNO, 18 Dec 2025: <https://www.tno.nl/en/newsroom/insights/2025/12/how-far-battery-electric-car/> | retrieved |
| S10 EPA `vehicles.csv.zip`: <https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip> | retrieved and re-analysed |
| Reuters via TimesLIVE, 30 Nov 2026: <https://www.timeslive.co.za/motoring/2026-11-30-eu-set-to-delay-plug-in-hybrid-emissions-rating-update-until-2030/> | retrieved |
| Which?, 2021: <https://www.which.co.uk/news/article/plug-in-hybrid-cars-use-more-fuel-than-official-figures-claim-aIpyB5l2V4A8> | retrieved. The article gives the Prius PHEV and BMW X5 the same official figure, 188.3 mpg, which may be an error in the source. |
| BMW i3 REx NEDC 0.6 l/100 km (BMW press caption, ADAC catalogue, AutoScout24) | [snippet] only |
| BYD NEDC/WLTC figures (carnewschina.com, news.metal.com) | [snippet] only |
| Outlander PHEV ADR 81/02 1.5 L/100 km (carexpert.com.au) | [snippet] only |

Not accessed: S6, S9, S11, S12, EEA dataset.
