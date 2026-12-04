# Route-first milestone: provider recommendation

**Author:** Agent 4. **Retrieved and probed:** 2026-12-04. **Status:** decision-ready research. Nothing is integrated. No sign-up, key or cost. Not legal advice.

It builds on [../provider-research.md](../provider-research.md), [routing-licensing.md](routing-licensing.md) and [fuel-price-open-data.md](fuel-price-open-data.md). Where they differ, this file is newer.

Labels: **[probed]** live request made today; **[retrieved]** read on the source's page or file; **[snippet]** search summary only; **[inference]** Agent 4's reasoning; **[unverified]** not checked.

Probes used public places only (Tunis, Sousse, Paris, Lyon), a generic User-Agent, and a few requests per service. JSON examples are real responses, trimmed (`…`).

## 1. Recommended stack

| Need | Primary | Fallback | Called from | Production-ready? |
|---|---|---|---|---|
| Autocomplete | Photon, `photon.komoot.io` | Typed distance (manual) | Backend | **No** (fair use, no guarantee) |
| Route, alternatives, road characteristics, elevation | Valhalla, `valhalla1.openstreetmap.de` | OSRM, `routing.openstreetmap.de` (distance, duration, geometry only), then manual distance | Backend | **No** (1 req/s, commercial limits) |
| Map | MapLibre GL JS + OpenFreeMap | Route list without a map | Browser | Usable, but no SLA |
| Vehicle consumption | Committed snapshot: US EPA + ADEME (France) | Manual consumption | Backend, offline | Yes (licences permit; coverage is partial) |
| Energy price | Committed snapshot: EU Oil Bulletin, US EIA, Tunisian ministry | Manual price, always overridable | Backend, offline | Yes, with a refresh process |

**This is a development-scale stack.** A public launch needs a hosting decision for geocoding and routing (§8).

## 2. Place autocomplete: Photon

### Terms

- Demo server page [retrieved]: "You can use the API for your project, but please be fair - extensive usage will be throttled. We do not guarantee for the availability and usage might be subject of change in the future."
- README [retrieved]: "as long as the number of requests stay in a reasonable limit"; "Extensive usage will be throttled or completely banned."
- The service describes itself as "search-as-you-type with OpenStreetMap" [retrieved]. **Autocomplete is therefore the advertised use**, but there is no separate formal autocomplete clause and **no numeric limit**.
- Software: Apache 2.0, self-hostable [retrieved]. Data: OpenStreetMap, ODbL attribution.
- Privacy or logging statement for the public API: **not found**. Assume queries and our server IP are logged.
- Public Nominatim remains excluded: it forbids autocomplete [retrieved earlier].
- No other keyless service that permits autocomplete was found (one search; not exhaustive).

### Endpoint

`GET https://photon.komoot.io/api/`

| Param | Use | Note |
|---|---|---|
| `q` | text | required |
| `limit` | 5 | server caps it |
| `lang` | `en`, `fr`, `de`, `default` | **Public server rejects others** [probed]. `default` = local names. |
| `countrycode` | `TN` | repeatable, 2-letter [probed with `FR`] |
| `lat`, `lon` | bias near a point | optional; use the chosen origin or map view, never device location without consent |
| `layer` | `city`, `street`, `house`, … | repeatable [probed `city`] |
| `bbox`, `zoom`, `location_bias_scale`, `dedupe` | optional | [retrieved] |

Unsupported language [probed], HTTP 400:

```json
{"lang":[{"message":"Language is not supported. Supported are: default, de, en, fr","args":{},"value":"ar"}]}
```

Request and response [probed]: `?q=Sousse&limit=3&lang=fr` returned HTTP 200, `Cache-Control: max-age=3600`.

```json
{"type":"FeatureCollection","features":[
 {"type":"Feature",
  "properties":{"osm_type":"R","osm_id":8896987,"osm_key":"place","osm_value":"city","type":"city",
   "name":"Sousse","county":"Délégation Sousse Medina","state":"Gouvernorat Sousse",
   "country":"Tunisie","countrycode":"TN","extent":[10.5752808,35.8725575,10.6513313,35.7930981]},
  "geometry":{"type":"Point","coordinates":[10.6405254,35.8288284]}}, …]}
```

Observations [probed]:

- Coordinates are `[lon, lat]`.
- Arabic input works with `lang=default`: `q=سوسة` returned "سوسة", "تونس", `TN` first.
- Mixed scripts occur (a French result with `"city":"سوسة"`).
- Several features can share a name (city, municipality, post office). The UI must show `state`, `country` and type.
- `q=Sous` with a Tunis bias and `layer=city` ranked a Brazilian "Sousa" above Sousse. Use `countrycode` when the user has chosen a country.
- `street`, `housenumber`, `postcode`, `city` are optional. Treat every property except geometry as possibly absent.

**Our usage rules** [inference]: minimum 3 characters, debounce at least 300 ms, cancel stale requests, one request in flight per user, a global cap of about 1 request/s, short in-memory cache only, 3 s timeout, no automatic retry on 429.

## 3. Routing

### Terms (FOSSGIS, covers both Valhalla and OSRM)

Source: <https://www.fossgis.de/arbeitsgruppen/osm-server/nutzungsbedingungen/> [retrieved, quoted from the English version]:

- "Maximum one request per second."
- "Commercial use is only permitted if the use of the services does not constitute a substantial part of an online offering."
- "Websites with high traffic volumes are generally not permitted"; "Mass downloading of data is prohibited."
- "Valid HTTP User-Agent identifying the application", valid Referrer "where technically possible", scripts limited to one connection.
- Attribution plus a link to <https://www.openstreetmap.org/fixthemap>.
- "For websites, an email address of the operator must be easily identifiable and directly reachable".
- "the URLs of our services should not be hardcoded into the app."
- Permission can be revoked at any time; one server per service; no availability guarantee.

A Valhalla maintainer states "1 call/user/sec and 100 calls/sec total" and that it is not for third-party production services [retrieved from <https://github.com/valhalla/valhalla/discussions/3373>, via summary].

**[inference]** Development and a small demo are acceptable. **Production is not**: routing is a substantial part of this product if it is ever commercial. Because our backend makes the calls, **all users share one IP and one request per second**.

### Valhalla `/route` [probed]

`POST https://valhalla1.openstreetmap.de/route`

```json
{"locations":[{"lat":36.8065,"lon":10.1815},{"lat":35.8288,"lon":10.6405}],
 "costing":"auto","alternates":2,"units":"kilometers",
 "directions_options":{"units":"kilometers"},"elevation_interval":300}
```

```json
{"trip":{
  "summary":{"has_time_restrictions":false,"has_toll":true,"has_highway":true,"has_ferry":false,
             "min_lat":35.774329,…,"time":7137.587,"length":154.675,"cost":7457.496},
  "legs":[{"shape":"svneeA_~llRvO_D}AoZ…",
           "elevation_interval":300.0,"elevation":[7.2,2.4,2.4,2.7,2.0,…],
           "maneuvers":[{"type":16,"street_names":["A1","TAH 1",…],"time":4612.46,"length":112.129,
                         "begin_shape_index":35,"end_shape_index":1484,"toll":true,"highway":true},…]}],
  "units":"kilometers","status":0,…}}
```

- `time` is seconds, `length` is in the requested unit, elevation is metres [inference from values]. 517 samples, maximum 196.5.
- `shape` is an encoded polyline; Valhalla uses 6 decimal places, not 5 [inference from documented convention; not decoded here].
- With alternates, extra routes are in `alternates[].trip` (same structure).

**Alternatives are not reliable** [probed]:

| Pair | Valhalla extra routes | OSRM routes |
|---|---|---|
| Tunis to Sousse | 0 | 1 |
| Paris to Lyon | 0 | 1 |
| Paris, Eiffel Tower to Gare du Nord | 2 (7.58 km, 12.30 km; main 6.88 km) | 1 |

A second request with `"costing_options":{"auto":{"use_tolls":0.0,"use_highways":0.0}}` gave a real different Tunis to Sousse route [probed]: 147.649 km, 14,612 s, no toll, no highway (main: 154.675 km, 7,138 s). **[inference]** Offer "fastest" and "avoid motorways/tolls" as two requests, and de-duplicate identical results. These are preferences, not guarantees.

### Valhalla `/trace_attributes` (road characteristics) [probed]

`POST https://valhalla1.openstreetmap.de/trace_attributes`

```json
{"encoded_polyline":"<legs[0].shape>","costing":"auto","shape_match":"edge_walk","units":"kilometers",
 "filters":{"action":"include","attributes":["edge.length","edge.speed","edge.road_class","edge.toll",
   "edge.use","edge.surface","edge.density","edge.speed_limit","edge.weighted_grade","edge.tunnel",
   "edge.country_crossing","edge.begin_shape_index","edge.end_shape_index"]}}
```

```json
{"units":"kilometers","edges":[
  {"road_class":"motorway","use":"road","surface":"paved_smooth","speed":111,"speed_limit":110,
   "density":2,"weighted_grade":0.0,"toll":false,"tunnel":false,"length":9.161,
   "begin_shape_index":1402,"end_shape_index":1484}, …]}
```

Tunis to Sousse: 355 edges summing to 154.672 km.

| Attribute | Result |
|---|---|
| `road_class` (km) | motorway 142.3, trunk 7.2, primary 2.7, secondary 2.1, residential 0.5 |
| `surface` | paved_smooth 154.7 |
| `speed` | modelled km/h per edge. **Not live traffic.** |
| `speed_limit` | present on only 160 of 355 edges |
| `toll` | true on only 0.5 km, although `has_toll` is true. **Do not derive toll distance or toll cost from it** (probably toll plazas only) [inference] |
| `density` | an urbanness proxy; its scale was not checked. **Road class is not the same as urban share.** |
| `weighted_grade` | quantised; fine for a coarse hilliness indicator only |

### Valhalla `/height` [probed]

`POST /height` with `{"range":true,"shape":[…two points…]}` returned `{"range_height":[[0,7],[116364,7]]}` (`[metres along the line, metres elevation]`; straight line between the points, so send the route shape). Not needed when `/route` uses `elevation_interval`. The elevation dataset and its attribution are **[unverified]**.

No toll prices and no traffic are available from either engine.

### OSRM (fallback) [probed]

`GET https://routing.openstreetmap.de/routed-car/route/v1/driving/10.1815,36.8065;10.6405,35.8288?alternatives=3&overview=full&geometries=geojson&steps=true&annotations=true`

```json
{"code":"Ok",
 "routes":[{"distance":147592.1,"duration":6638.2,"weight_name":"routability","weight":6638.2,
   "geometry":{"type":"LineString","coordinates":[[10.181616,36.806522],[10.181696,36.806254],…]},
   "legs":[{"summary":"RL460, الطريق السريعة تونس - سوسة - صفاقس",
     "annotation":{"distance":[30.6,39.3,…],"duration":[2.1,2.6,…],"speed":[14.6,15.1,…],…},
     "steps":[{"ref":"A1","distance":92147.3,"duration":3798.6,"mode":"driving",…},…]}]}],
 "waypoints":[{"location":[10.181616,36.806522],"name":"شارع جان جوريس","distance":10.63},…]}
```

- Metres, seconds, `speed` in m/s. Response 230 KB with annotations; use `overview=simplified`, no annotations.
- **No `classes` (motorway, toll, ferry) appeared** on Tunis to Sousse or Paris to Lyon. Treat road characteristics as unavailable.
- GET only, so coordinates are in the URL and in the provider's log.
- Same operator as Valhalla: it covers an engine outage, not a FOSSGIS outage or block.
- Difference between engines on the same pair: 147.6 vs 154.7 km (about 5 %). Always record which engine produced a distance.

### Other options

openrouteservice, GraphHopper, Google, Mapbox and others need a key, so they were not probed (see routing-licensing.md). Self-hosting Valhalla is the natural production path [inference]; server sizing is not done.

### Call budget [inference]

Per evaluation: 1 `/route`, optionally 1 for the avoid-motorways variant, then 1 `/trace_attributes` **only for the selected route**. Queue to 1 request/s, 10 s timeout, one connection, no retry on 429. `trace_attributes` has server-side distance and shape-size limits whose public values are **[unverified]**; on failure keep the route and mark characteristics unavailable.

## 4. Map display

| Option | Key | Terms | Verdict |
|---|---|---|---|
| **OpenFreeMap** | none | "no registration, no user database, no API keys, and no cookies"; commercial use "Yes."; no SLA; may be discontinued "at any time without notice" [retrieved] | **Recommended** |
| OSM `tile.openstreetmap.org` | none | Best effort; valid Referer required, no restrictive Referrer-Policy, no prefetch or offline; commercial access "may be withdrawn at any point" [retrieved, <https://operations.osmfoundation.org/policies/tiles/>] | Not recommended: conflicts with ADR-0007 `no-referrer` |
| `tile.openstreetmap.de` (FOSSGIS) | none | Same FOSSGIS terms as §3; CC BY-SA 2.0 tiles [retrieved] | Not recommended |

- Style URL [probed, 200]: `https://tiles.openfreemap.org/styles/liberty`. It references `tiles.openfreemap.org` for TileJSON (`/planet`), vector tiles, sprites, glyphs and a raster layer. CORS `*`.
- Attribution [retrieved]: `OpenFreeMap © OpenMapTiles Data from OpenStreetMap`, with links. MapLibre adds it automatically; showing the "OpenFreeMap" part is optional.
- Next to route data also show: `© OpenStreetMap contributors` (link to `/copyright`), `Routing: FOSSGIS` and the `fixthemap` link.
- Privacy [retrieved, policy dated 2026-10-08]: no IP addresses in access logs by default; error logs may contain IP and URL for 7 days; temporary IP logging up to 30 days after abuse. Requests go through Cloudflare.

| Library | Version | Licence | Measured gzip size | Note |
|---|---|---|---|---|
| **MapLibre GL JS** | 6.21.0 | BSD-3-Clause | main 302 KB + worker 150 KB + CSS 10 KB | Needed for OpenFreeMap vector tiles; needs WebGL |
| Leaflet | 1.9.4 | BSD-2-Clause | JS 42 KB + CSS 3.5 KB | Raster tiles only without a plugin |

**Recommendation:** MapLibre, **lazy-loaded** after a route exists so the landing page stays light on mobile. Bundle it from npm; no CDN.

Integration items for Agents 2, 5 and 1:

- ADR-0007's `connect-src 'self'` must allow `https://tiles.openfreemap.org`; `img-src` and `worker-src` need checking against the built bundle. This is an ADR amendment.
- Arabic label shaping in MapLibre 6 (whether an RTL plugin is still needed) is **[unverified]**. Test before claiming RTL support.
- Provide a non-WebGL and tile-failure state.

## 5. Vehicle data

### Sources

| Source | Market | Licence | Download | Size | SHA-256 |
|---|---|---|---|---|---|
| **EPA fueleconomy.gov** | US, MY1984–2027, 50,744 rows | EPA Data License: public domain unless otherwise specified, no warranty [retrieved: <https://edg.epa.gov/EPA_Data_License.htm>, linked from the data.gov record <https://catalog.data.gov/dataset/www-fueleconomy-gov>]. The download itself states no licence. | <https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip> (Last-Modified 2026-11-20) | zip 2,233,015 B; CSV 21,950,673 B, 84 columns | `5aedc6ba26b38ffbfa7c5995a3c686b51af7151b7becc63e350a4d94ca4e25b4` |
| **ADEME Car Labelling** | France, current new cars, 3,604 rows | Licence Ouverte [probed metadata] | <https://data.ademe.fr/data-fair/api/v1/datasets/ademe-car-labelling/raw> (data 2026-11-15) | 1,133,403 B | `3e1c25363bebcd910327f617a392fb1bceb9f7a027317a03114d93de70136a0b` |
| NRCan Fuel consumption ratings (optional) | Canada, 1995–2026, L/100 km | Open Government Licence – Canada [probed metadata] | <https://open.canada.ca/data/en/dataset/98f1a129-f628-4ce4-b24d-6f16bf24dd64> (several CSVs; MY2025 file: 60,700 B) | per file | MY2025: `46088cd4853987ef7a684f0b0af86e93e83dfaa378607a4750958c996248639c` |
| UK VCA | UK | Crown copyright terms; current download status unclear [snippet] | not retrieved | — | — |
| **Tunisia** | — | **No official per-model consumption dataset found.** A 2014 CEDARE/GFEI study has averages only [snippet]. | — | — | — |
| Japan, China, India, Australia and others | — | not researched or not found | — | — | — |

The checksums are of today's files; the sources are updated in place.

**Coverage warning, important for Tunisia** [probed]: since model year 2000 the EPA file has **no Peugeot, Renault, Citroën or Dacia** rows. ADEME has Renault 330, Peugeot 100, Citroën 61, Dacia 43, Kia 202, Hyundai 68, Isuzu 0, but **only current French models**, so older used cars are missing. Manual consumption will be common. A US or French variant with the same name may have a different engine from the Tunisian car.

### Fields

- EPA: `id, year, make, model, atvType, fuelType1, fuelType2, displ, cylinders, trany, drive, VClass, city08, highway08, comb08` (US mpg; MPGe for EVs), `cityE, highwayE, combE` (kWh/100 **miles**), `combA08, phevComb, phevBlended, range`.
- EPA PHEV example (2025 Alfa Romeo Tonale eAWD): `comb08` 29 (gasoline), `combA08` 77, `combE` 44.0, `phevComb` 47, `phevBlended` true. **Never feed `phevComb` into a fuel calculation.** Keep the existing PHEV safeguards.
- EPA EV example (2025 Audi Q4 45 e-tron): `combE` 29.4031, `comb08` 115 (MPGe, not mpg).
- ADEME (`;` separator, decimal comma, UTF-8 BOM): `Marque, Libellé modèle, Description Commerciale, Energie, Cylindrée, Type de boite, Conso basse/moyenne/haute/T-haute vitesse Min/Max, Conso vitesse mixte Min/Max, Conso elec Min/Max`. WLTP ranges, not single values. No model year.
- ADEME energy codes: `ESSENCE`, `GAZOLE`, `ESS+ELEC HNR` and `GAZ+ELEC HNR` (non-plug-in hybrid), `ELEC+ESSENC HR` and `ELEC+GAZOLE HR` (plug-in), `ELECTRIC`, `ESS+G.P.L.`, `SUPERETHANOL`.
- ADEME units are not stated in the lexicon. Fuel reads as L/100 km and electricity as Wh/km (e.g. Mazda MX-30 `Conso elec Max` 179) [inference; confirm]. A single value may appear only in `Max`.
- EPA and WLTP are different test cycles. Label the cycle; never merge or average them.

### Normalized schema (proposal)

```json
{"schema_version":1,
 "sources":[{"id":"epa","name":"US EPA / DOE fueleconomy.gov","url":"https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip",
   "licence":"EPA Data License","source_updated_on":"2026-11-20","retrieved_on":"2026-12-04",
   "sha256":"5aedc6…e25b4","test_cycle":"epa_label","market":"US"}],
 "vehicles":[{
   "id":"epa:41213","source":"epa","market":"US","make":"Toyota","model":"Corolla","model_year":2020,
   "variant":{"engine_l":"2.0","cylinders":4,"transmission":"Automatic (AV-S10)","drive":"Front-Wheel Drive","label":null},
   "powertrain":"combustion",
   "energy_type":"gasoline",
   "consumption":[
     {"context":"city","value":"31","unit":"mpg_us"},
     {"context":"highway","value":"40","unit":"mpg_us"},
     {"context":"combined","value":"34","unit":"mpg_us"}]}]}
```

- `powertrain`: `combustion | hybrid | plug_in_hybrid | battery_electric`. `energy_type` matches the domain enum.
- Values are decimal **strings in the source unit**. Convert only with the shared utilities.
- ADEME rows use `"value_min"`/`"value_max"`, `model_year: null`, and an `id` from a hash of the identifying columns.
- PHEV entries carry separate `charge_sustaining` and `electric` lists.
- Consumption `basis` = `official_rating`.
- **Domain gap:** `ConsumptionUnit` has no kWh/100 mi. Either Agent 3 adds `kwh_per_100mi` (preferred), or the build step converts with a documented factor and records it.
- Exclude CNG, hydrogen and bi-fuel (no domain energy type). Treat flex-fuel as gasoline ratings only.

### Shipping without a database

1. A build script (Agent 4) downloads to a scratch folder, verifies the checksum, filters and writes `vehicles-<source>-<date>.json.gz` plus a manifest (URL, SHA-256, dates, row count).
2. Commit only the compact files, not the raw downloads. Load once into memory in the backend; serve make, year, model and variant lookups.
3. Measured sizes [probed, array form, MY2000+]: EPA about 32,600 rows, 4.7 MB JSON, **449 KB gzip**; MY2010+ about 22,000 rows, **324 KB gzip**. ADEME subset: 429 KB, **51 KB gzip**.
4. Recommendation: EPA MY2000+ and ADEME. Add Canada later if wanted.
5. The client never downloads the whole snapshot.

## 6. Energy-price references

| Source | Key needed? | Licence | File | Latest observed |
|---|---|---|---|---|
| **EU Weekly Oil Bulletin**, with taxes | No [probed] | CC BY 4.0 (Commission notice) | <https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en> (XLSX, 16,909 B, SHA-256 `aed1356b38b336c26e79ec09233363adb503c040031b2dd47c195b63cc5d472d`) | 2026-11-30 |
| **US EIA** weekly update | **No** for the HTML page and XLS files [probed 200: `/petroleum/gasdiesel/xls/pswrgvwall.xls`, 7.5 MB]. **Yes** for `api.eia.gov` (403 `API_KEY_MISSING`) | US public domain; cite with date | <https://www.eia.gov/petroleum/gasdiesel/> | 2026-11-30, released 2026-12-01 |
| **Tunisia**, Ministry of Industry, Mines and Energy | No | No licence statement found. These are government-set prices; cite the source. | <https://www.energiemines.gov.tn/fr/themes/energie/hydrocarbures/prix-et-marges-des-produits-petroliers/> | effective **2022-11-24** |

Notes:

- EU: the file name offered on the web page still says `2026-09-21`, but the date cell is 46356 = 2026-11-30. **Read the date from the cell, never from the file name.** Unit "1000 l", header "in EUR", also for non-euro members (conversion basis not verified).
- Tunisia [retrieved from the ministry page]: the last row of its table is 24 November 2022: essence sans plomb **2525**, gasoil sans soufre **2205**, gasoil ordinaire **1985** millimes per litre. Press reports agree on the 2022 values [<https://www.webmanagercenter.com/2022/11/23/496759/tunisie-hausse-des-prix-des-carburants-a-partir-du-24-novembre-2022/>], and a June 2026 article still quotes about 2.53 and 2.21 TND [<https://www.tunisienumerique.com/prix-des-carburants-en-tunisie-ou-en-est-on-aujourdhui/>]. **No official statement that they are current on 2026-12-04 was found.** Premium grades (2855, 2550) come from press only; leave them out.
- Electricity tariffs (including Tunisia's STEG): **not researched**. Manual entry.

### Snapshot format and first values

```json
{"schema_version":1,"retrieved_on":"2026-12-04",
 "prices":[
  {"country":"TN","region":null,"energy_type":"gasoline","grade":"essence sans plomb",
   "amount":"2.525","currency":"TND","per_unit":"l","taxes_included":true,
   "kind":"regulated","effective_from":"2022-11-24","observed_on":"2026-12-04",
   "source_id":"tn_ministry_energy"},
  {"country":"TN","energy_type":"diesel","grade":"gasoil sans soufre","amount":"2.205","currency":"TND","per_unit":"l","kind":"regulated","effective_from":"2022-11-24",…},
  {"country":"TN","energy_type":"diesel","grade":"gasoil ordinaire","amount":"1.985","currency":"TND","per_unit":"l","kind":"regulated","effective_from":"2022-11-24",…},
  {"country":"FR","energy_type":"gasoline","grade":"Euro-super 95","amount":"1.95935","currency":"EUR","per_unit":"l","taxes_included":true,
   "kind":"national_average","effective_from":null,"observed_on":"2026-11-30","source_id":"eu_wob"},
  {"country":"US","energy_type":"gasoline","grade":"regular","amount":"3.505","currency":"USD","per_unit":"gal_us","kind":"national_average","observed_on":"2026-11-30","source_id":"eia"},
  {"country":"US","energy_type":"diesel","grade":"on-highway diesel","amount":"5.474","currency":"USD","per_unit":"gal_us","kind":"national_average","observed_on":"2026-11-30","source_id":"eia"}
 ]}
```

- `taxes_included` for TN is [inference] (public pump price).
- For regulated prices `observed_on` is the date we checked the source; `effective_from` is the government date. The UI shows both.
- For averages, mark stale after about 14 days. A committed snapshot goes stale unless someone refreshes it. **Always show the date and let the user override.**
- The current `EnergyPrice` port has no `grade`, `kind` or `effective_from`; extend it in the contract revision.
- Never convert currencies. Offer a price only in its own currency.

## 7. Privacy: what leaves the machine

| Flow | Recipient | Data sent | Note |
|---|---|---|---|
| Autocomplete (backend) | komoot (Photon) | partial typed text, language, country filter, optional bias point, **our server IP** | GET, so text is in their URL log. Policy not found. |
| Routing (backend) | FOSSGIS | coordinates, route shape, our server IP | Logged by FOSSGIS [retrieved earlier]. Use POST for Valhalla. |
| Map tiles (**browser**) | OpenFreeMap, Cloudflare | **user IP**, browser headers, tile coordinates (reveals the area viewed, roughly the trip) | The only direct third-party contact from the user. |
| Vehicle and price lookups | none | nothing | local snapshots |

Required:

- Our endpoints carry places by **POST** (ADR-0005).
- Disable outbound URL logging in the HTTP client (client libraries can log full URLs, including `q=`).
- Send no user identifiers, cookies or client IP upstream.
- Cache in memory only; never persist places.
- Privacy notice naming komoot, FOSSGIS, OpenFreeMap and Cloudflare, before real users.
- Provider base URLs in server configuration, with an off switch per provider.

## 8. What blocks production

1. FOSSGIS: 1 req/s shared by all users; commercial use not allowed as a substantial part; operator email required; revocable.
2. Photon: fair use with no stated limit or guarantee; no privacy statement.
3. OpenFreeMap: no SLA; may stop without notice (self-hosting is possible).
4. Vehicle coverage outside the US and France is thin or absent.
5. Price snapshots need an owner and a refresh routine.
6. No rate limiting yet means the public APIs must not be exposed through us (ADR-0007 item 5).

## 9. Decisions for the product owner

1. **Accept this stack for development and demos only?** (Recommended: yes.)
2. **Publish a contact email?** FOSSGIS requires a reachable operator address on websites. Needed before any shared URL. Which address, if any, is your choice.
3. **Accept direct browser requests to OpenFreeMap** (user IP and viewed area)? Alternatives: proxy or self-host tiles, or no map. Requires an ADR-0005/0007 amendment.
4. **Commercial intent** (including future ads)? It rules out the FOSSGIS servers for launch; plan self-hosted Valhalla and Photon, or a paid provider (cost approval needed).
5. **Tunisian price:** show the 2022 regulated price as a dated suggestion? (Recommended: yes, with date, source and override.)
6. **Alternatives:** accept that long trips often return one route, plus an "avoid motorways/tolls" variant?
7. **Methodology:** road characteristics are available, but **no validated adjustment factors were researched**. Recommended for this milestone: display them, use the combined rating, change nothing in the calculation. Picking city, highway or mixed ratings from road shares would be a methodology proposal first.

## 10. Not verified

Photon and FOSSGIS actual throttling behaviour; Valhalla server limits and elevation data licence; MapLibre RTL; ADEME units; tile coverage quality in Tunisia (not viewed); route accuracy against ground truth (one pair only); timeouts and 429 formats (not provoked); Tunisian price currency after 2022 from an official dated statement.
