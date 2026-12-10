# Consumption prediction: datasets, providers, live tracking and OBD-II

**Author:** Agent 4. **Retrieved:** 2026-12-04. **Status:** research only. Only VED was downloaded and used (see [../../ml/methodology.md](../../ml/methodology.md)). No sign-up, key or cost. Not legal advice.

Labels: **[retrieved]** read on the source's page or file today; **[snippet]** search summary only; **[inference]** Agent 4's reasoning; **[unverified]** not checked or the page did not load.

## 1. Trip-level energy datasets

| Dataset | Licence / commercial use | Geography, period | Vehicles and size | Features and label | Real or lab | Verdict |
|---|---|---|---|---|---|---|
| **VED**, [github.com/gsoh/VED](https://github.com/gsoh/VED) | Apache-2.0 [retrieved]; permits commercial use with notice | Ann Arbor, Michigan, US; Nov 2017 to Nov 2018 [retrieved: paper] | 383 vehicles (paper); about 374,000 miles; 2.78 GB CSV, 0.17 GB compressed [retrieved] | OBD-II: speed, MAF, RPM, load, trims, outside temperature, sparse fuel rate, battery signals for PHEV/EV; GPS (de-identified). Make, model and year removed. Fuel is mostly **derived**, not measured [retrieved] | Real driving | **Used** (petrol and hybrid) |
| **eVED**, [github.com/zhangsl2013/eVED](https://github.com/zhangsl2013/eVED) | Repository shows Apache-2.0 [retrieved]; data is on Bitbucket, whose own licence file **[unverified]**. Enrichments derived from Google Elevation/Maps APIs and OpenStreetMap [snippet], which raises a separate terms question: Google forbids using its content to train or test models (§2.1) | Same trips as VED | Same vehicles | Adds elevation, speed limits, intersections, signals, stops [retrieved] | Real | Not used. Clarify the provenance of the Google-derived columns before any use |
| **EPA / DOE fueleconomy.gov** | US government site; terms of use not stated on the download page [retrieved] | US, model years 1984 onward | Per vehicle model, not per trip | Official label city/highway/combined values | Lab-based (adjusted) | Reference only: ratings and sanity checks; already used by the lookup snapshot |
| **EPA drive schedules**, [epa.gov](https://www.epa.gov/vehicle-and-fuel-emissions-testing/dynamometer-drive-schedules) | US government; terms not stated on page | n/a | Second-by-second speed traces (UDDS, HWFET, US06, SC03, LA-92, WLTP not listed there) [retrieved] | Speed only, **no energy** | Lab | Not training data |
| **EEA CO2 monitoring, OBFCM real-world data** | Download via EEA Datahub as CSV [snippet]; licence wording **[unverified]** (datahub page did not load) | EU, cars registered 2021 and 2022 in the first publication | About 2.2 million cars (2021) and 0.74 million (2022), covering 26.7 % and 18.6 % of registrations [retrieved: Commission news] | **Per-vehicle lifetime** fuel and distance from the on-board meter; no trips, no speed | Real | Best candidate to calibrate the *rating to real-world* level gap, which VED cannot. Published average gap for petrol: 19.8 % (2021), 21.1 % (2022) [retrieved] |
| **JRC OBFCM concatenation 2021-2023** | **[unverified]** (catalogue page rejected the request) | EU | One record per vehicle [snippet] | As above | Real | Check with EEA data |
| **TUM BMW i3, "Battery and Heating Data in Real Driving Cycles"**, [IEEE DataPort](https://ieee-dataport.org/open-access/battery-and-heating-data-real-driving-cycles) | CC BY 4.0 [retrieved]; download needs a (free) account, possibly a subscription (page is inconsistent) | Germany [inference] | 1 EV, 72 trips [retrieved] | Battery V/A/SOC, speed, temperature, elevation, heating | Real | Too small for a model; useful later as an EV check. Not downloaded (account) |
| **ReachNow EV data**, [OSTI 1876632](https://www.osti.gov/dataexplorer/biblio/dataset/1876632) | No licence stated [retrieved] | Seattle, Portland, New York; 2016-2017 | About 100 BMW i3, about 49,000 rentals [retrieved] | Rental start/end, parking location, distance. Whether energy is included: **[unverified]** | Real | Not usable without a licence; privacy review needed |
| **NREL TSDC / Livewire** | **[unverified]** (hosts did not resolve from here) | US | Various | GPS travel surveys [unverified] | Real | Revisit |

**Conclusion.** No open dataset found offers trip-level fuel labels with known vehicle ratings across countries. VED is the only open, permissively licensed, trip-capable source found for petrol and hybrid. Nothing found supports diesel prediction. EV and PHEV: VED has 3 EVs and 24 PHEVs, too few vehicles for a held-out-vehicle claim.

## 2. Routing, traffic, vehicle and weather providers

The route-first stack (Photon, Valhalla, OSRM, vehicle and price snapshots) is in [route-first-providers.md](route-first-providers.md). This section covers what matters to prediction.

### 2.1 Google Maps Platform, Routes API

What it exposes:

- **Traffic-aware routing** (`TRAFFIC_AWARE`, `TRAFFIC_AWARE_OPTIMAL`), billed as Pro [retrieved: [usage and billing](https://developers.google.com/maps/documentation/routes/usage-and-billing)].
- **Speed reading intervals**: `extraComputations: TRAFFIC_ON_POLYLINE` plus a traffic-aware preference returns polyline index ranges labelled only `NORMAL`, `SLOW`, `TRAFFIC_JAM` (categories, not km/h) [retrieved].
- **Fuel**: `extraComputations: FUEL_CONSUMPTION` returns `routes.travelAdvisory.fuelConsumptionMicroliters` for the whole route; `emissionType` GASOLINE (default), DIESEL, ELECTRIC, HYBRID (electric converted to microlitres of fuel). **Fuel-efficient reference route** via `requestedReferenceRoutes: FUEL_EFFICIENT`. Needs `TRAFFIC_AWARE_OPTIMAL`, a supported origin region (48 countries), no intermediate waypoints; marked **Preview (pre-GA)**; billed as Compute Routes Pro; Google describes the figures as for comparing routes, not exact usage of your vehicle [retrieved: [eco routes](https://developers.google.com/maps/documentation/routes/eco-routes)]. It takes a fuel type, not a make or model.
- Whether Tunisia is among the 48 supported countries: **[unverified]**.

Price per 1,000 requests, first paid tier (to 100k/month), with monthly free events [retrieved: [pricing](https://developers.google.com/maps/billing-and-pricing/pricing)]: Essentials $5 (10,000 free), Pro $10 (5,000 free), Enterprise $15 (1,000 free). A billing account is required [unverified, not signed up].

Terms [retrieved: [Terms](https://cloud.google.com/maps-platform/terms) §3.2 and [Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms) §20; non-EEA text. A separate EEA version exists and was not reviewed]:

- No caching except as expressly permitted; for Routes only latitude/longitude, at most 30 consecutive days (SST 20.3).
- "Customer must not use Google Maps Content from the Routes API in conjunction with a non-Google map" (SST 20.2). Using it without any map is allowed (20.1). **Our map is MapLibre with OpenFreeMap, so Google routes cannot be added without replacing the map.**
- No using Google Maps Content "to improve machine learning and artificial intelligence models, including to train, test, validate or fine-tune the models" (§3.2.3(c)(vii)). **Google fuel or duration values cannot be used to train or validate our model.**
- Attribution required [retrieved: [policies](https://developers.google.com/maps/documentation/routes/policies)].

**Recommendation:** do not adopt for the preview. Cost, map lock-in and the ML clause are product-owner decisions.

### 2.2 Alternatives

| Provider | Traffic | Free allowance and price | Notes |
|---|---|---|---|
| Valhalla / OSRM public demos (current) | None | Free, fair use, no SLA | Modelled free-flow-style durations; the model's speed input comes from these |
| Self-hosted Valhalla / OSRM / GraphHopper | None built in (OSM) | Server cost | No licence obstacle to evaluating our model with its output (ODbL attribution) |
| TomTom | Traffic APIs | 20,000 free routing requests/month; 20,000 flow segment calls; paid rates not shown [retrieved: [pricing](https://docs.tomtom.com/pricing)] | Storage and map-mixing terms **[unverified]** |
| Mapbox | Traffic profile [unverified] | Directions: 100,000 free/month, then $2.00 per 1,000 [retrieved: [pricing](https://www.mapbox.com/pricing)] | Terms **[unverified]** |
| HERE | [unverified] | Pricing page refused the request (403) | **[unverified]** |

### 2.3 Weather and vehicle data

- **Open-Meteo**: free API is **non-commercial only**, under 10,000 calls/day; commercial use needs a paid plan; data CC BY 4.0 [retrieved: [terms](https://open-meteo.com/en/terms)]. A public product therefore needs a paid plan, self-hosting, or the current approach (optional temperature typed by the user). A lookup would also send trip coordinates and time to a third party.
- **Vehicle ratings**: committed EPA and ADEME snapshots (existing). No open source found that gives mass or drag for all markets.

## 3. Smartphone GPS live tracking (future only, not built)

- A PWA can read position with `navigator.geolocation.watchPosition`: HTTPS only, explicit permission [retrieved: MDN].
- Reliable tracking with the screen off or the app in the background should **not** be assumed for a web app: browsers throttle hidden pages (documented for timers [retrieved: Chrome blog]) and mobile systems suspend them; behaviour of geolocation in the background differs by platform [unverified, needs device tests]. A dependable recorder likely needs a native app [inference].
- GPS gives speed and position, **not fuel**. It could replace the router's modelled speed with realised speed and, after a trip, show what the curve would estimate from it. It cannot validate fuel use without a fuel label.
- Cost: battery drain, and precise trip histories are sensitive personal data. VED's authors had to suppress trip ends to de-identify them. Needs consent, on-device processing by default and a retention policy before any work (CLAUDE.md §15).

## 4. OBD-II (future only, not built)

- All US passenger cars since 1996 have the port [retrieved: VED paper]; which signals a car answers varies. In VED, logged fuel rate is populated for only 0.3 % in the combined ICE and hybrid group (50 % for plug-in hybrids), MAF is common, load and trims partial [retrieved: paper Table II]. So "plug in and get exact consumption" is false.
- Fuel derived from MAF assumes an air-fuel ratio and fuel density; diesel needs a different method.
- Web access to adapters is limited: Web Bluetooth is experimental, not Baseline [retrieved: MDN]. Classic-Bluetooth adapters would need a native app [unverified].
- Consent, data minimisation and a hardware purchase by the user are prerequisites. It must remain optional (CLAUDE.md §23).

## 5. Next steps worth taking (need approval where they imply cost or new data)

1. Verify the EEA OBFCM licence and use it to study the rating-to-real-world level gap for WLTP vehicles.
2. Collect a small, consented set of long-distance and non-US fill-to-fill records: the only way to check the model outside Ann Arbor.
3. Compare Valhalla modelled durations with realised ones to correct the speed input (VED's GPS could be map-matched on a self-hosted router; ends are truncated).
