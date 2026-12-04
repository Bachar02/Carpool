# Routing and geocoding licence options (risk R-02, decision 7, before M2)

**Author:** Agent 4. **Retrieved:** 2026-12-04. **Status:** options for the product owner; nothing is integrated. This is not legal advice; licence interpretations marked [inference] should be confirmed by counsel before a commercial launch.

This extends §1 of [../provider-research.md](../provider-research.md). Labels: **[retrieved]**, **[snippet]**, **[not retrieved]**, **[inference]**.

## 1. Self-hostable open-source routing engines

All four use OpenStreetMap data, so the ODbL obligations in §2 apply to the data whichever engine is chosen.

| Engine | Software licence | Notes |
|---|---|---|
| OSRM (`osrm-backend`) | BSD-style permissive ("Redistribution and use in source and binary forms, with or without modification…") [retrieved, LICENSE.TXT header] | Car-profile distance and duration. No obligation on our own code. |
| GraphHopper (open-source core) | Apache License 2.0 [retrieved, LICENSE.txt] | The hosted GraphHopper Directions API is a separate product with its own terms (§3). |
| Valhalla | MIT [retrieved, COPYING] | Permissive. |
| openrouteservice (backend) | GNU GPL v3 [retrieved, LICENSE] | [inference] GPL copyleft applies on *distribution* of the software. Running it unmodified as a separate network service does not distribute it (GPL, not AGPL), so our code is not affected. Modifying and shipping it would be. |

Not assessed: hardware sizing, ops cost and maintenance activity of each project (the GitHub API calls for repository activity returned nothing). Sizing is needed before choosing self-hosting.

## 2. OpenStreetMap ODbL obligations

**Attribution [retrieved, osm.org/copyright]:**
- "Provide credit to OpenStreetMap by displaying our attribution notice."
- Make clear the data is under the Open Database License; "you may link to this copyright page".
- The page does not mandate an exact string. Placement depends on the medium.
- [inference] For us: a visible credit near any route-derived distance, plus a link to <https://www.openstreetmap.org/copyright>.

**Share-alike [retrieved]:** "If you alter or build upon our data, you may distribute the result only under the same license."

**Produced Work vs Derivative Database [retrieved, OSMF Produced Work guideline]:**
- A project is a database, not a Produced Work, when it "is intended for the extraction of the original data".
- The guideline's examples section is empty. **It does not address routing results or route lengths** [retrieved].

**Geocoding [retrieved, OSMF Geocoding guideline]:**
- No share-alike when "no modifications (or only trivial transformations) have been made to the OSM database used by a Geocoder" and results are "not used to create a new database that contains the whole or a substantial part of the original OSM database".
- Geocoding results "can be stored together with the non-OSM-based Geocoding Results with no impact".
- "Geocoders that use OpenStreetMap data must credit OpenStreetMap."
- Systematic aggregation over a city-sized or larger area, or use as a general-purpose geodatabase, risks being treated as a Derivative Database.

**[inference] Implications for this product:**
- Showing a per-trip distance from an unmodified OSM extract, with attribution, is low-risk.
- Caching individual origin/destination distances for performance is unlikely to form a "substantial" extract. A large, systematic store of place-pair distances or coordinates, especially one reused as general geodata or published, could trigger share-alike on that database (not on our code).
- Storing precise trip pairs also conflicts with CLAUDE.md §15 ("avoid unnecessary storage of precise trip histories"). A short-lived cache keyed by rounded or hashed inputs addresses both concerns. To be designed with Agent 5 (privacy).

## 3. Hosted APIs: terms relevant to caching and storing distances

| Provider | Free tier / commercial use | Caching / storage of results | Other constraints | Status |
|---|---|---|---|---|
| Public OSRM demo (FOSSGIS) and public Nominatim | Free; OSRM policy forbids selling access or putting it "behind a paywall"; Nominatim may withdraw access | Nominatim: "Results must be cached" | 1 request/s; no autocomplete (Nominatim); logs kept | [retrieved, see provider-research.md] |
| GraphHopper Directions API | **Free plan "for non-commercial use only"**, 500 credits/day; Basic 69 €/month | [not retrieved] | Paid plans need no attribution | [retrieved, provider-research.md] |
| openrouteservice (HeiGIT) | Account and key needed; "commercial use not allowed" on at least one plan [snippet] | [not retrieved] | — | Plans and ToS pages (`account.heigit.org/info/plans`, `/info/tos`) render only via JavaScript; **still not retrieved** |
| **Google Maps Platform** (Service Specific Terms, non-EEA version, "Last modified November 24, 2026") | Paid, pay-as-you-go (pricing not retrieved) | Routes API §20.3 and Directions API §4.3: may "temporarily cache latitude and longitude values … for up to 30 consecutive calendar days". Geocoding API §6.3: lat/lng up to 30 days; indefinite caching only "solely to support the direct, End User facing functionality", "logically isolated to the specific End User" and "not used as a replacement for making an additional call". General §3: `place_id` may be cached [retrieved]. **Route distances are not among the cacheable fields** [retrieved: not listed]. The general ToS caching prohibition was [not retrieved]. | Routes, Directions, Distance Matrix and Geocoding content may be used without a Google map, but "must not [be used] in conjunction with a non-Google map" [retrieved] | **Customers with an EEA billing address have separate EEA terms** (<https://cloud.google.com/terms/maps-platform/eea/maps-service-terms>) [retrieved pointer; content not retrieved] |
| Mapbox | [not retrieved] | Product Terms PDF ("October 20, 2026") downloaded but could not be parsed locally (no PDF tool); **not retrieved** | — | Retry with a PDF reader |
| HERE, TomTom | [not retrieved] | [not retrieved] | — | Not researched |

**[inference] Distance caching under Google's terms:**
- Under the non-EEA terms, persisting a route distance beyond the immediate response does not appear to be permitted: only lat/lng (30 days) and IDs are listed as cacheable.
- Re-using a cached distance for other users would also need a fresh call, which raises cost.
- Showing a Google-derived distance next to an OSM map is prohibited (non-EEA terms).

## 4. Options for the product owner (decision 7)

Manual distance entry is mandatory in every option (CLAUDE.md §3, §8).

| Option | Cost | Licence posture | Caching | Fit if non-commercial | Fit if commercial (now or later, including ads) |
|---|---|---|---|---|---|
| **A. Manual distance only** (no routing in M2) | None | None | — | Good | Good |
| **B. Public OSRM demo + Nominatim, development and testing only** | None | ODbL attribution; usage policies | Nominatim requires caching | Development only (1 req/s, withdrawable) | **Not for production**: the OSRM policy forbids paywalled or sold access; Nominatim warns commercial users |
| **C. Self-hosted OSRM / Valhalla / GraphHopper core on an OSM extract** | Server and ops (not sized) | Permissive engine licence; ODbL attribution; share-alike only if we publish an altered or derivative database | Ours, subject to §2 and privacy rules | Good | **Best licence fit**: no per-request fees, no third-party caching limits, no commercial restriction |
| **D. Hosted free tiers (GraphHopper, openrouteservice)** | None until limits | Provider terms | [not retrieved] | Acceptable for low volume | **Excluded**: GraphHopper free is non-commercial [retrieved]; openrouteservice likely similar [snippet] |
| **E. Commercial API (Google, Mapbox, HERE, TomTom)** | Per request (not priced) | Contract; vendor display and caching rules | Google: distances not cacheable; lat/lng ≤ 30 days (non-EEA terms) | Possible but costly | Allowed under contract; caching limits raise per-evaluation cost; map-pairing rules constrain the UI |

**Recommendation framing [inference]:**
- Use **A** as the M2 baseline, with **B** for development.
- Then choose **C** or **E** once the product owner states commercial intent:
  - If the product is or may become commercial (including ads later), the free hosted tiers (D) and public demo servers (B) are ruled out for production, and C is the lower-lock-in path.
  - If cost or ops capacity rules out self-hosting, E remains, but its caching limits should be designed in from the start.
- Geocoding (place name to coordinates) is a separate choice with the same structure. Public Nominatim cannot serve autocomplete.

## Sources (all accessed 2026-12-04)

- OSRM licence: <https://raw.githubusercontent.com/Project-OSRM/osrm-backend/master/LICENSE.TXT>
- GraphHopper licence: <https://raw.githubusercontent.com/graphhopper/graphhopper/master/LICENSE.txt>
- Valhalla licence: <https://raw.githubusercontent.com/valhalla/valhalla/master/COPYING>
- openrouteservice licence: <https://raw.githubusercontent.com/GIScience/openrouteservice/main/LICENSE>
- OSM copyright and licence: <https://www.openstreetmap.org/copyright>
- OSMF Produced Work guideline: <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline>
- OSMF Geocoding guideline: <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Geocoding_-_Guideline>
- Google Maps Platform Service Specific Terms (non-EEA), last modified 2026-11-24: <https://cloud.google.com/maps-platform/terms/maps-service-terms>
- Mapbox Product Terms page (PDF not parsed): <https://www.mapbox.com/legal/product-terms>
- openrouteservice plans (JavaScript-only, not retrieved): <https://openrouteservice.org/plans/> (redirects to `account.heigit.org/info/plans`)
- Public OSRM, Nominatim and GraphHopper terms: see the sources in [../provider-research.md](../provider-research.md) §1.
