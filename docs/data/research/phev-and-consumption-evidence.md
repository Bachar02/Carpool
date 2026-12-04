# Evidence: plug-in hybrid ratings, real-world gaps and consumption bounds

**Author:** Agent 4. **Retrieved:** 2026-12-04, all sources. **Status:** evidence input only.

This document informs the open items in calculation spec §13.2 (Q-44, Q-45, scope of D11) and risk R-03. It does **not** change any rule or limit. Agent 5 will assess it independently, and the product owner decides before M3. Nothing here should be changed during M1.

Labels used below:

- **[retrieved]**: the figure was read from the source page or PDF itself.
- **[snippet]**: the figure appeared only in a search-engine result summary. The page itself could not be retrieved, so it is unverified.
- **[inference]**: Agent 4's own reasoning or arithmetic.

## Sources

| ID | Source | Access |
|---|---|---|
| S1 | Plötz, Link, Ringelschwender, Keller, Moll, Bieker, Dornoff, Mock: *Real-world usage of plug-in hybrid vehicles in Europe: A 2022 update* (Fraunhofer ISI / ICCT fact sheet, June 2022). <https://www.isi.fraunhofer.de/content/dam/isi/dokumente/cce/2022/PHEV_ISI-ICCT_Fact_Sheet_ENG-Update-2022.pdf> | retrieved (PDF) |
| S2 | European Commission news item, 18 March 2024: first Commission report on real-world CO2 emissions of cars and vans using OBFCM data. <https://climate.ec.europa.eu/news-other-reads/news/first-commission-report-real-world-co2-emissions-cars-and-vans-using-data-board-fuel-consumption-2024-03-18_en> | retrieved (HTML). The formal report itself was not retrieved. |
| S3 | Plötz, Gnann, Kasten, Steinbach, Jöhrens: *Regulatory adjustments needed for plug-in hybrid vehicles in Europe* (Fraunhofer ISI / Öko-Institut / ifeu policy brief, © 2026). <https://www.oeko.de/fileadmin/oekodoc/PHEV2025_Policy_Brief_EN_final.pdf> | retrieved (PDF) |
| S4 | Mercedes-Benz Group environmental check, C 300 e plug-in hybrid (dated 6 April 2023). <https://group.mercedes-benz.com/sustainability/environment-climate/decarbonisation/environmental-check/c-300-e-plug-in-hybrid.html> | retrieved |
| S5 | ADAC Autokatalog, Mercedes-Benz C 300 e Avantgarde Premium Plus 4MATIC (04/25–08/26). <https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mercedes-benz/c-klasse/206/340081> | retrieved |
| S6 | ADAC Autokatalog, Mercedes-Benz C 300 e Avantgarde 4MATIC (from 08/26). <https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mercedes-benz/c-klasse/206-facelift/352248/> | retrieved |
| S7 | ADAC Autokatalog, Mercedes-Benz GLC Coupé 400 e (04/24–06/25), e.g. <https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mercedes-benz/glc/254/335022/> | [snippet]: 0.5 l/100 km combined, 7.6 l/100 km with empty battery. The page was not opened. |
| S8 | TNO, *How far can you travel in an electric car?*, 18 Dec 2025. <https://www.tno.nl/en/newsroom/insights/2025/12/how-far-battery-electric-car/> | retrieved |
| S9 | Saulsbury, Hopson, Greene, Gibson: *Clean Cities Strategic Planning White Paper: Light Duty Vehicle Fuel Economy*, ORNL/TM-2015/151, April 2015. <https://info.ornl.gov/sites/publications/files/Pub55109.pdf> | retrieved (PDF) |
| S10 | US EPA/DOE fueleconomy.gov vehicle dataset `vehicles.csv.zip` (vehicle data labelled "Updated: Friday November 20 2026"). <https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip>. Field definitions: <https://www.fueleconomy.gov/feg/ws/index.shtml> | retrieved; analysed locally |
| S11 | ICCT, *real-world CO2 emission values vehicles Europe* (Jun 2026). <https://theicct.org/publication/real-world-co2-emission-values-vehicles-europe-jun26/> | HTTP 403. [snippet] only |
| S12 | ICCT blog by P. Mock, "What 3 years of driving an electric car taught me…" (July 2024) | [snippet] only |
| — | EEA CO2 monitoring dataset (Discodata SQL endpoint and catalogue) | **not retrieved**: the EEA services returned HTTP 503 ("Temporary disruption") on 2026-12-04; retried later the same day, still 503 (see §1a) |
| S13 | ADEME, *Car Labelling* open dataset (French-market new cars), CSV `ADEME-CarLabelling.csv`, 3,604 rows, data updated 2026-11-15. Metadata: <https://data.ademe.fr/data-fair/api/v1/datasets/ademe-car-labelling>. CSV: <https://data.ademe.fr/data-fair/api/v1/datasets/ademe-car-labelling/raw>. Catalogue: <https://www.data.gouv.fr/datasets/ademe-car-labelling>. Data lexicon (2021-03 .docx) linked from the metadata. | retrieved 2026-12-04; MD5 `6f7902273fec24728f2c58d3d69a5394` matches the published metadata; analysed locally |
| S14 | EEA legal notice (copyright and re-use), "Modified 02 Jul 2026". <https://www.eea.europa.eu/en/legal-notice> | retrieved 2026-12-04 |
| S15 | data.europa.eu metadata records for the EEA datasets *Monitoring of CO2 emissions from passenger cars, 2024 - Final* (id `5018ec17-2348-4c92-8761-6f2377bbd1c0`, issued 2026-07-30) and *2021 Final* (id `0172c621-9e03-4756-ac5f-47cc3e241201`). API: `https://data.europa.eu/api/hub/search/datasets/<id>` | retrieved 2026-12-04 (metadata only; data files are on the unreachable EEA hosts) |

## 1. Q-44: do official PHEV ratings fall below 0.5 L/100 km (hard minimum L2)?

### Findings

- **Fleet averages.** The average WLTP type-approval fuel consumption of PHEVs in S1's European sample was "1.6 – 1.7 l/100 km" (about 9,000 vehicles) [retrieved, S1].
- **Lowest official values found: exactly 0.5 L/100 km. None below.**
  - Mercedes-Benz C 300 e (W206, Euro 6e era): "combined fuel consumption, weighted 0.7 – 0.5 l/100 km", CO2 16–12 g/km, electricity 19.8–17.8 kWh/100 km [retrieved, S4, dated 2023-04-06].
  - Mercedes-Benz GLC Coupé 400 e: 0.5 l/100 km [snippet, S7].
  - Searches for "0,4 l/100 km" and "0.4 l/100 km" weighted PHEV ratings found no instance.
  - **This is not proof of absence.** The systematic check would be a query of the EEA CO2 monitoring dataset (fuel mode "P", minimum WLTP fuel consumption). That dataset was unreachable (HTTP 503) on the retrieval date.
- **Official values have been rising for new models since 2025 (regulatory change).**
  - S3, Table 1, gives the WLTP utility-factor scaling parameter dₙ as "EU regulation until 2024: 800 km", "2025–2026: 2,200 km" and "from 2027: 4,260 km" [retrieved]. A larger dₙ lowers the assumed electric share, which raises the official fuel figure.
  - Observed effect on one model:
    - C 300 e, pre-2025 rating: 0.7–0.5 l/100 km [S4].
    - C 300 e homologated to "Euro 6e-bis": 2.3 l/100 km combined and 7.1 l/100 km "Batterie leer" (battery empty) [retrieved, S5].
    - C 300 e facelift from 08/26: 2.1 l/100 km combined and 6.9 l/100 km battery empty [retrieved, S6].
  - [inference] Newly rated PHEVs will be at or above the 2 L/100 km typical minimum more often. Used PHEVs with pre-2025 ratings of 0.5–1.5 L/100 km will stay on the road and in carpool use for years. Secondary sources report proposals to freeze the 2025 utility factor for long-range PHEVs. These are [snippet] only and unverified, so the 2027 step may not apply in full.
- **US EPA.** The EPA dataset gives PHEVs a gasoline figure (`comb08`, "combined MPG for fuelType1") and a composite MPGe (`phevComb`). It does not give an EU-style utility-factor-weighted litres figure.
  - For MY2024–2026 PHEVs (n=122), `comb08` converts to 4.52–18.09 L/100 km (median 10.23) [retrieved, S10, own conversion].
  - [inference] `comb08` for PHEVs appears to be the gasoline-only operating mode, so EPA-sourced PHEV ratings would not fall near 0.5 L/100 km. A user could instead quote an MPGe figure as if it were mpg. For example, 100 "mpg" is about 2.35 L/100 km, which L2 accepts but which is physically wrong for fuel. That is a separate input-confusion risk.
- **Other markets** (China CLTC/NEDC, Japan WLTC): not researched. Gap.

### Typical span of official EU PHEV figures

- Fleet mean: 1.6–1.7 l/100 km WLTP (S1, pre-2022 cohort).
- Examples found:
  - 0.5–0.7 (C 300 e, pre-2025) [S4]
  - 0.5 (GLC Coupé 400 e) [snippet, S7]
  - 0.9–1.1 (BMW 8 Series plug-in) [snippet]
  - 1.4–1.9 (BMW 330e) [snippet]
  - 3.3 (BMW X3 30e) [snippet]
  - 2.1–2.3 (C 300 e, Euro 6e-bis) [S5, S6]
- [inference] Roughly 0.5–3.5 L/100 km for weighted figures, with the lowest values from long-range PHEVs rated before 2025.

### Data quality and limitations

- No full-population query was possible (EEA outage).
- The evidence below 1 L/100 km rests on one manufacturer page and one ADAC snippet.
- Published ranges are rounded to 0.1 L. A vehicle's individual Certificate of Conformity value could be lower than the advertised range minimum. Not verified.

### Options for the product owner (not recommendations)

| Option | Implication |
|---|---|
| A. Keep L2 at 0.5 L/100 km | Every official value found is accepted, assuming the bound is inclusive as spec §5.1 reads ("0.5–100"). A hypothetical 0.4 rating gives a hard 422, which blocks the user. They can still enter a measured value or an estimate. |
| B. Lower L2 (e.g. to 0.1 or 0.2 L/100 km) | No real rating would be rejected. The typo guard weakens slightly: mpg typed as L/100 km is unaffected, but entries such as 0.3 meant as 3 would pass, with only the D11 warning. Methodology version bump; fixtures E-series and L2 derived bounds change. |
| C. Add a powertrain field (`phev`) or ask for the WLTP "battery empty" figure | Addresses Q-44, Q-45 and the D11 scope together. EU sources publish a battery-empty (charge-sustaining) value next to the weighted one (S5/S6: 6.9–7.1 l/100 km; S7: 7.6). This adds a UX input and contract changes, so it belongs in M3 or later. |

## 1a. Q-44 follow-up (M2 preparation, 2026-12-04)

Requested by review finding Q-84 ("Agent 4 runs the EEA minimum query in M2"). Anonymous, free, read-only access only.

### EEA retry: still unreachable

| Endpoint (2026-12-04) | Result |
|---|---|
| `https://discodata.eea.europa.eu/sql?query=SELECT TOP 1 * FROM [CO2Emission].[latest].[co2cars_2025Pv31]…` | HTTP 503, page title "Temporary disruption to European Environment Agency online services" |
| `https://discodata.eea.europa.eu/`, `https://sdi.eea.europa.eu/catalogue/…`, `https://sdi.eea.europa.eu/webdav/datastore/public/` | HTTP 503 |
| `https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-…`, `https://co2cars.apps.eea.europa.eu/` | no response (timeout) |
| `https://www.eea.europa.eu/en/legal-notice` | 200 (S14) |
| data.europa.eu metadata API | 200 (S15); records carry no download distribution and no licence field |

**Result: the fleet-wide EEA query is still not done.** It stays open for M2.

What was established without the data:

- **Licence [retrieved, S14]:** the EEA legal notice says EEA materials "are published under the CC-BY license" and "may be re-used without prior permission, free of charge, for commercial or non-commercial purposes, provided that the EEA is always acknowledged as the original source … and that the original meaning or message of the content is not distorted". It adds: "The re-use of certain data may be subject to different conditions", and the permissions "do not apply to content supplied by third parties". [unverified] Whether the CO2-cars dataset (reported by Member States) carries item-specific conditions could not be checked, because its EEA page was unreachable.
- **Fields [retrieved, S15]:** the 2024 Final description lists "specific emissions of CO2 (WLTP protocol) … fuel type and mode, eco-innovations and electricity consumption". It does **not** list a fuel-consumption field. [unverified] Whether a WLTP fuel-consumption column exists in the table therefore remains open. If it does not, a PHEV query would have to use CO2 (g/km) as a proxy.

### Alternative evidence: ADEME Car Labelling (France), retrieved and analysed

S13 is an official open dataset, **Licence Ouverte / Open Licence** (Etalab) [retrieved]. It lists new cars on sale in France, with `Energie`, combined consumption minimum/maximum (`Conso vitesse mixte Min/Max`), electric consumption and electric range.

- Energy codes [retrieved]: `ELEC+ESSENC HR` 174 rows and `ELEC+GAZOLE HR` 1 row. "HR" = *hybride rechargeable* (PHEV); "HNR" = non-rechargeable hybrid. [inference] The meaning comes from standard French usage; the lexicon does not define the codes.
- Units are **not stated** in the lexicon [retrieved]. [inference] From magnitudes: L/100 km for combined consumption, Wh/km for electric consumption (129–242), km for range (44–93).
- [inference] The combined figures are the weighted (utility-factor) WLTP values: they sit at 0.6–3.1 alongside an electricity figure. The dataset does not label them as weighted, and it does not state the homologation rule set (pre-2025 or Euro 6e-bis) per row.

**Results** (PHEV rows; Agent 4's own aggregation of S13):

| Measure | `Conso vitesse mixte Min` | `Conso vitesse mixte Max` |
|---|---|---|
| Rows with a value | 158 (17 blank) | 175 |
| Minimum | **0.61** | 0.861 |
| 5th percentile | 0.90 | 1.12 |
| Median | 1.505 | 1.98 |
| 95th percentile | 2.5 | 3.1 |
| Maximum | 2.6 | 3.1 |

Distribution of the `Min` column (158 rows): < 0.5: **0**; exactly 0.5: **0**; 0.5–< 1.0: 15; 1.0–< 1.5: 52; 1.5–< 2.0: 65; 2.0–< 2.5: 18; 2.5–< 3.0: 8. So **132 of 158 rows (84 %) are below 2.0 L/100 km**, the D11 threshold.

- Lowest rows: BMW 225e xDrive Active Tourer 0.61–0.861 (range 80–93 km); Kia Niro PHEV 0.82–1.013; Ford Kuga PHEV 0.90–1.30.
- The 175 rows are 55 distinct (make, description, min, max) combinations across 14 brands. Rows repeat per version or trim, so the counts are **not** sales-weighted or model-weighted.
- Non-PHEV liquid-fuel rows (petrol, diesel, non-plug-in hybrids, E85, LPG): lowest combined value **3.757**; none below 3.0. This supports the D11 scope finding that a rating below 2 L/100 km is effectively always a PHEV or range extender.

### What this does and does not show

- **Supports keeping L2 = 0.5 inclusive (Q-84, option A):** no rating at or below 0.5 in the current French catalogue. Lowest 0.61.
- **Confirms the scale of R-16 / Q-80:** most current PHEV ratings on sale in France (84 % of rows) sit below 2.0 and would trigger D11. Most of the rest sit in the 2.0–3.1 band that Q-81 identifies as unwarned.
- **Not proof of absence of sub-0.5 ratings.** This is one market's current catalogue (about 55 variants), not the EU registration population. Earlier ratings of exactly 0.5 (S4, S7) are absent from it. The EEA query remains the systematic check.

### Next step

Re-run the EEA query when `discodata.eea.europa.eu` responds. First confirm the table name and whether a fuel-consumption column exists. Suggested aggregate (no row download): for the plug-in-hybrid value of the fuel-mode field (column names to be confirmed from the table definition), count and min of the WLTP fuel-consumption field (or of WLTP CO2 g/km if absent) by 0.1 L bins from 0 to 3. Record the dataset-specific licence from the dataset page.

## 2. Q-45: gap between official PHEV ratings and real-world consumption

### Findings

- **S1** [retrieved]:
  - Real-world consumption averages "4.0 – 4.4 l /100 km for private vehicles and 7.6 – 8.4 l /100 km for company cars compared to an average of 1.6 – 1.7 l /100 km in WLTP type approval". That is "three to five times higher".
  - Country-average ratios range "between 2.5 and 3.5" for private cars and "between 4 and 5" for company cars.
  - Real-world electric driving share is "about 45– 49% for private cars and about 11 – 15% for company cars", against a WLTP assumption of "around 70 – 85%".
  - The deviation "varies greatly between vehicle models and users".
  - Listed causes include: "long-distance driving exceeds the electric driving range".
- **S2, European Commission** [retrieved]:
  - For PHEVs first registered in 2021, real-world CO2 is "on average 3.5 times higher than the laboratory values", which is about 4 l/100 km above type approval.
  - Sample: OBFCM data from about 600,000 cars, covering 10.6% of cars first registered in 2021.
- **S3**, OBFCM data for about 1 million PHEVs registered 2021–2023 [retrieved]:
  - Mean real-world consumption is "5.9 l/100 km", about 300% above type approval.
  - Charge-depleting mode averages "about 2.8 l/100 km"; charge-sustaining mode averages "7.4 l/100 km".
  - Even with frequent charging, average consumption "never falls below … 2.8 l/100 km".
  - Projected mean gap: >300% under rules until 2024, ~100% for vehicles rated under the 2025–2026 rules, ~40% under the 2027 rules.
- **S11, ICCT 2026** [snippet only]: the gap grew "from 265% in 2021 to 400% in 2023". Not verified (HTTP 403).

### Relevance to carpooling [inference]

Carpool trips are often long-distance, so much of the trip is likely beyond the electric range. Fuel use then tends toward the charge-sustaining figure (S3: 7.4 l/100 km; S5–S7: 6.9–7.6 battery-empty ratings).

Worked example: a 0.5 L/100 km official rating gives an upper band edge of 0.6 L/100 km (official band +20%). That is about 12 times below the charge-sustaining figure. For a 500 km trip the band tops out at 3 L, against roughly 37 L in charge-sustaining operation.

An `above_range` label on such an estimate can therefore be wrong in the driver's disfavour (risk R-08). The current warning and the `official_rating_may_understate` assumption disclose this but do not correct it.

### Data quality and limitations

- The data is EU-only, mostly vehicles registered 2021–2023.
- OBFCM values are lifetime averages per vehicle, not per trip.
- S1 is a sample of about 9,000 vehicles, not the full fleet.
- ICCT and T&E figures are [snippet] only.
- No US or Asian real-world PHEV data was retrieved.

### Options for the product owner (not recommendations)

| Option | Implication |
|---|---|
| A. Keep D11 as is (warning, no confidence cap) | Simple. The comparison can mislabel offers for low-rated PHEVs, and relies on disclosure only. |
| B. Cap confidence at `low` for official liquid ratings below 2 L/100 km | This reverses part of D11. The result signals uncertainty more strongly but is still numerically biased low. |
| C. Suppress the `above_range` label for official liquid ratings below 2 L/100 km, or always show a "battery empty" scenario | Reduces the risk of unfair labels (R-08). Needs a new rule and fixtures. |
| D. Powertrain field plus a PHEV model (weighted CD/CS by trip distance and electric range, or use the battery-empty figure for long trips) | Most accurate. It needs more inputs and a new formula, so it is not v1 scope. |

## 3. Uncertainty bands (risk R-03) and plausibility limits

Approved bands: measured ±10%, official −10%/+20%, estimate ±20%.

### Official-rating gap, conventional ICE

- **S2** [retrieved], cars first registered in 2021:
  - Real-world consumption is "around 20% higher" than WLTP.
  - Petrol: **+23.7%**. Diesel: **+18.1%**, which is 1–1.5 l/100 km.
- **S3** [retrieved] cites "20% average of ICE vehicles".
- **S11** [snippet]: conventional gap "18% in 2021 to 19% in 2023".
- **US.** EPA label values are already "adjusted" by the 5-cycle method. Per S9, unadjusted values "are about 20% higher" in MPG. Analyses of 3,000 and 35,000 My MPG records found adjusted EPA estimates "very nearly unbiased" on average [retrieved, S9].
- **[inference] Implication.**
  - For WLTP ratings, the fleet-average real-world value sits at or beyond the **upper edge** of the −10/+20 band. The petrol mean, +23.7%, lies outside it.
  - The band therefore does not centre on the expected value: it brackets the mean, but at its edge.
  - For EPA adjusted ratings, which are roughly unbiased on average, a band skewed +20% may be conservative in the other direction.
  - The spec currently treats all official ratings the same.

### Official-rating gap, BEV

- **S8** [retrieved]: the WLTP-to-real-world gap was "13%" in 2020 and grew to "an average of 22%" in 2024. Data: about 45,000 EVs in the Netherlands.
  - Whether charging losses are included is not stated on the page.
  - WLTP is run at "23 degrees Celsius".
- **S12** [snippet]: one ICCT staff car ran about 12% above WLTP. Charging losses add "about 17.5%". Not verified.
- **[inference]**
  - A BEV's official rating may understate consumption by about 20% on average, before charging losses.
  - The +20% upper edge again sits near the mean, not near a high percentile.
  - Whether energy price × consumption should include charging losses is a methodology question for Agent 1. No evidence was found that this has been decided.

### Individual (between-driver) variability

- **S9** [retrieved] (Greene et al. 2006, via ORNL 2015): EPA adjusted estimates are nearly unbiased on average, but "the accuracy … for any particular vehicle was poor, however, with a 95% confidence interval of +/- 7 MPG". This was confirmed on 35,000 records (Lin and Greene 2011).
- [inference] At 25 mpg, ±7 MPG is about −28%/+39% in consumption terms. Individual outcomes spread much wider than any of the approved bands. The bands describe a central range, not a 95% interval. The product should not describe them as covering most drivers.
- **S1** [retrieved]: PHEV deviation "varies greatly between vehicle models and users".
- **Measured band (±10%): no direct evidence retrieved** on how far a driver's own long-run average differs from a specific trip (speed, load, weather, passengers). This is a gap. Candidate sources not retrieved: Spritmonitor aggregates (licence unclear), TNO fuel-card reports (S8 family), OBFCM per-vehicle data.

### Typical-range and hard-limit plausibility (L2–L5)

Data: EPA fueleconomy.gov dataset, model years 2024–2026 [retrieved, S10]. Converted by Agent 4 with 1 US gal = 3.785411784 L and 1 mi = 1.609344 km. EPA values are label (adjusted) ratings.

| Group (atvType) | n | min | p5 | median | p95 | max |
|---|---|---|---|---|---|---|
| Conventional, L/100 km | 1944 | 6.03 | 7.59 | 11.20 | 15.68 | 26.13 |
| Hybrid, L/100 km | 663 | 4.13 | 4.80 | 9.05 | 13.84 | 19.60 |
| Diesel, L/100 km | 56 | 9.05 | 9.41 | 10.23 | 11.20 | 12.38 |
| PHEV gasoline mode (`comb08`), L/100 km | 122 | 4.52 | 5.88 | 10.23 | 16.80 | 18.09 |
| BEV (`combE`), kWh/100 km | 927 | 14.38 | 17.09 | 23.49 | 31.13 | 44.58 |

- Extremes (Conventional and EV groups):
  - Lowest conventional: Mitsubishi Mirage, 6.03.
  - Highest conventional: Bugatti Chiron Super Sport and Mistral, 26.13, the only values above 25. Next is Mercedes-AMG G63 4x4², 21.38.
  - Lowest BEV: Lucid Air Pure RWD, 14.38.
  - Highest BEV: GMC Hummer EV, about 44.6, above the 40 kWh/100 km typical maximum.
- [inference] For US-market light vehicles:
  - The liquid typical range of 2–25 covers every rated non-PHEV vehicle except two hypercars.
  - The electric typical range of 8–40 covers all but the Hummer EV variants.
  - The hard limits (0.5–100 L, 1–200 kWh) have wide headroom.
  - Real-world values run about 20% above ratings (above), so a heavy SUV or truck could exceed 25 L/100 km or 40 kWh/100 km in practice and get the `low` confidence cap for a legitimate value.
  - The dataset holds light-duty vehicles only. Vans and minibuses used for carpooling were not analysed.
- Whether `combE` includes charging losses (wall-to-wheel) was **not verified** from the retrieved field definition ("combined electricity consumption in kWh/100 miles").

### Options for the product owner (not recommendations)

| Option | Implication |
|---|---|
| A. Keep the bands and limits; keep disclosing them | Consistent with D1. The evidence suggests the official band's upper edge is near the average real-world value, not a conservative bound. |
| B. Re-centre or widen the official band, e.g. −0/+30%, or separate bands by test regime (WLTP vs EPA adjusted) | Better calibrated to OBFCM/TNO means. Needs a regime field or an assumption. Methodology bump. |
| C. Raise the typical maxima, e.g. liquid 30 or electric 50 | Fewer `low` caps for legitimate large vehicles. Weaker typo signal. |
| D. Defer until real trip data exists (R-03 as written) | No change. Evidence is recorded here for the M3 decision. |

## Open gaps

- No EEA dataset query (retried 2026-12-04, still HTTP 503). The minimum official PHEV value is not verified across the fleet. Partial substitute: the French ADEME catalogue (§1a) has no PHEV rating at or below 0.5 (minimum 0.61).
- No non-EU/US official PHEV data (China, Japan, Korea, India).
- No retrieved evidence on within-driver trip-to-trip variability (measured band).
- ICCT 2026 and T&E figures are unverified (blocked pages).
- The Commission's formal OBFCM report text (beyond the news item) and later Commission reports for 2022–2023 data were not retrieved.
