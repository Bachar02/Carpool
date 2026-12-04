# External data provider research (M2 preparation)

**Author:** Agent 4. **Retrieved:** 2026-12-04. **Status:** research only.

**Nothing is integrated.** No account was created and no API key was obtained. Using any paid tier, or any provider that needs registration, requires product-owner approval (CLAUDE.md §10, §21; risk R-04).

Labels used below:

- **[retrieved]**: read from the provider's own page.
- **[snippet]**: from a search-result summary only, unverified.
- **[not retrieved]**: not checked yet.

Privacy applies to every provider here. A server-side lookup sends the user's origin and destination text, or coordinates, to a third party. Per ADR-0005 and CLAUDE.md §15, calls must go through our backend: no client-side keys, no user identifiers, minimal logging. The provider's own logging must be disclosed in the privacy notice.

## 1. Routing, distance and geocoding

| Provider | Coverage | Licence / attribution | Commercial use | Rate limits / policy | Cost | Privacy | Failure behaviour |
|---|---|---|---|---|---|---|---|
| **Nominatim, public instance** (OSMF), geocoding | Global, built from OpenStreetMap; quality varies by country | OSM data under ODbL; "Clearly display attribution" [retrieved] | Not forbidden, but "Commercial applications should keep that in mind when relying on this API for serving paying customers"; access "might" be withdrawn [retrieved] | "absolute maximum of 1 request per second"; valid User-Agent required; "Results must be cached"; **client-side autocomplete forbidden**; no bulk or grid queries [retrieved] | Free | Queries go to OSMF servers | Best effort, no SLA. Access can be withdrawn. |
| **Nominatim, self-hosted** | Same data | ODbL attribution | Allowed (own instance) | Own limits | Server and ops cost; a planet import is resource-heavy (sizing not researched) | Data stays on our servers | Ours to operate |
| **OSRM demo server (FOSSGIS, routing.openstreetmap.de)**, routing and distance | Global, OSM-based | ODbL attribution plus "fix the map" link [retrieved] | Not addressed on the FOSSGIS page. The older OSRM policy says "Selling access to our demo server is strictly forbidden" and access "shall not be behind a paywall" [retrieved] | "One request per second max", "No scraping, no heavy usage", valid User-Agent [retrieved] | Free | "is saved in the server log file" [retrieved] | Best effort. Blocking on overuse. |
| **OSRM / GraphHopper / Valhalla, self-hosted** | OSM-based, global or per region | ODbL attribution; engine licences [not retrieved] | Allowed | Own | Server cost (not sized) | Stays on our servers | Ours to operate |
| **openrouteservice (HeiGIT)** | Global, OSM-based | [not retrieved]: the plans page redirects to `account.heigit.org`, which returned no content | Standard plan: unclear. The plans page seems to mark "Commercial use not allowed" for at least one plan [snippet] | Standard plan Directions "2.000 / 40" per day / per minute [snippet] | Free tier requires an account and key (not created) | Third-party processing | [not retrieved] |
| **GraphHopper Directions API (hosted)** | Global | Paid plans do not require attribution [retrieved] | **Free plan "for non-commercial use only"** [retrieved] | Free: 500 credits/day [retrieved] | Cheapest paid: Basic, 69 € / month, 5,000 credits/day [retrieved] | Third-party processing | [not retrieved] |
| **Google Maps Platform, Mapbox, HERE, TomTom** | Broad commercial coverage | Proprietary; display terms often restrict storage and caching | Allowed under contract | Per contract | Paid, pay-as-you-go. **Not evaluated in this pass** [not retrieved] | Third-party processing | SLA per contract |

Notes:

- [inference] The public Nominatim and OSRM instances suit development and very low traffic only. Their policies allow withdrawal of access, forbid autocomplete, and cap requests at 1 per second. A production path needs one of three things: self-hosting, a hosted commercial plan (needs product-owner approval), or manual distance entry only, which is already required as the fallback.
- An autocomplete UX cannot use public Nominatim at all (policy).
- Coverage and accuracy per country are not yet documented. They are required by CLAUDE.md §8 and planned for M2.

## 2. Vehicle consumption data

| Source | Coverage | Content | Licence | Access / limits | Update frequency | Notes |
|---|---|---|---|---|---|---|
| **US EPA / DOE fueleconomy.gov** (`vehicles.csv.zip`, web services) | US-market light-duty vehicles, MY1984–2027 (50,744 rows in the 2026-12-04 download) | `comb08` combined MPG, `combE` kWh/100 mi, `phevComb` composite MPGe, `atvType`, make, model and others [retrieved] | No licence statement on the field-definition page. [inference] US federal government work, likely public domain. To be confirmed. | Bulk CSV download, no key; also JSON/XML web services. Downloaded 2.2 MB zip once without issue. | Vehicle data "Updated: Friday November 20 2026" [retrieved] | Values are EPA label (5-cycle adjusted) ratings. PHEV gasoline and electric figures are separate. US model names differ from other markets. |
| **EEA CO2 emissions from new passenger cars** (monitoring under Reg. (EU) 2019/631, Art. 7) | All new EU registrations (plus EEA countries per year), per type/variant/version | WLTP CO2, masses, make, commercial name [snippet]; fuel consumption, fuel mode and electric range fields expected but **not verified** | **[not retrieved]**: catalogue returned HTTP 503 | Discodata SQL REST endpoint; latest table reported as `[CO2Emission].[latest].[co2cars_2025Pv31]` (provisional 2025, published 25 Jun 2026) [snippet] | Annual; provisional then final [snippet] | **Unreachable on 2026-12-04** ("Temporary disruption to European Environment Agency online services"). Very large (millions of rows); would need aggregation. Holds the official WLTP weighted values relevant to Q-44. |
| **EEA / Commission OBFCM real-world data** | EU, registrations from 2021 | Real-world fuel/energy per vehicle (lifetime) | [not retrieved] | [not retrieved] | Annual | A possible evidence source for R-03 bands; not for per-trip lookups. |
| **Manufacturer and ADAC catalogue pages** | Per model | Official WLTP figures including "battery empty" values for PHEVs | Website terms. ADAC terms not checked; scraping is likely not permitted. | Manual only | — | Suitable as cited evidence only, not as a data feed. |
| Other markets (China MIIT, Japan MLIT, India, Australia Green Vehicle Guide) | — | — | [not retrieved] | — | — | Not researched. Gap (risk R-02). |

## 3. Fuel and energy prices

| Source | Coverage | Granularity | Licence / attribution | Access | Update frequency | Notes |
|---|---|---|---|---|---|---|
| **EU Weekly Oil Bulletin** (European Commission, DG ENER) | EU-27 | National average consumer prices with and without taxes (Euro-super 95, diesel and others); tax tables; history since 2005 [retrieved] | Commission legal notice: EU-owned content under **CC BY 4.0** unless stated otherwise; "appropriate credit is given and changes are indicated" [retrieved] | XLSX downloads, no key [retrieved] | Weekly: data due Wednesdays, bulletin Thursdays [retrieved] | National averages only, not regional. The currency of non-euro countries was not stated on the page; verify in the files. |
| **US EIA Gasoline and Diesel Fuel Update** | US | National, 9 PADD regions and sub-regions, 9 states, 10 cities; regular gasoline and on-highway diesel; $/gallon [retrieved] | "U.S. government publications are in the public domain"; reuse allowed; acknowledgement should include the publication date, e.g. "Source: U.S. Energy Information Administration (Oct 2008)" [retrieved] | Web tables. The EIA API (needs a free key) was not used. | Weekly (release 2026-12-01, next 2026-12-08) [retrieved] | Units are US gallons, so convert with the shared utilities, never silently. |
| **Germany: Tankerkönig** (data from Bundeskartellamt MTS-K) | Germany, "14,000+" stations | Station level; Super E5, E10, Diesel [retrieved] | **CC BY 4.0**, attribution required (e.g. link to tankerkoenig.de); historical CSV is **BY-NC-SA 4.0** [retrieved] | Personal API key required (registrations "temporarily paused"); about 1 request/minute guidance; on user action only; no bulk; best effort, no uptime guarantee; oil and station companies excluded [retrieved] | Real time | Station-level lookups need the user's location, which is a privacy consideration. |
| **France: prix-carburants.gouv.fr open data** | France | Station level: prices, location, opening hours, shortages; no brand names [retrieved] | **Licence Ouverte / Etalab 2.0**, "libre et gratuite" [retrieved] | ZIP/XML downloads, no registration mentioned [retrieved] | Instant feed about every 10 min; daily (30 days); annual archives 2007–2025 [retrieved] | Coordinates need dividing by 100,000 for WGS84 [retrieved]. |
| Other national feeds (UK fuel-finder scheme, Spain, Italy, Austria E-Control, Australia NSW FuelCheck and others) | — | — | [not retrieved] | — | — | Not researched in this pass. |
| **Electricity tariffs** (home or public charging) | — | — | — | — | — | No candidate found or researched. [inference] Manual entry is likely to remain the primary path (risk R-01). |

## Cross-cutting observations

1. **No free global source** exists for fuel prices or vehicle data. EU (EEA, Weekly Oil Bulletin), US (EPA, EIA), Germany and France have open sources. Most other countries were not researched. This confirms risks R-01 and R-02. Manual entry stays the primary path.
2. **Units and currencies:** EIA uses $/US gal; EPA uses MPG and kWh/100 mi. The Weekly Oil Bulletin's price unit and currency were not verified in its XLSX files. Each adapter must emit explicit units and currencies and use the shared conversion utilities.
3. **Freshness:** sources range from about 10 minutes (France) to annual (EEA). `observed_on` / `retrieved_at` must come from the source's own date, not the fetch time.
4. **Failure behaviour:** every free public service above is best effort with no SLA. Adapters need timeouts, bounded retries, caching where the licence permits, and the manual fallback.
5. **Licensing actions before M2 integration:**
   - confirm the EEA dataset licence once the site is back;
   - confirm fueleconomy.gov terms;
   - decide on ODbL attribution placement in the UI;
   - no use of Tankerkönig historical data (NC licence) in a commercial product.

## Decisions needed (product owner, before M2 integration)

- Routing and geocoding approach: public OSM services for development only; then self-hosting (ops cost) or a paid hosted provider (cost, contract) for production. Manual distance stays mandatory either way.
- Whether the product is or may become commercial. This affects GraphHopper's free tier, openrouteservice, the OSRM demo server and the Tankerkönig terms.
- Privacy notice wording for place names sent to third parties.
