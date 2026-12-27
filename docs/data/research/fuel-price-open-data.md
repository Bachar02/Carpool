# Fuel-price open data by country (risk R-01, M2 planning)

**Author:** Agent 4. **Retrieved:** 2026-12-04. **Status:** research only. Nothing is integrated, no account was created, no key was requested.

This extends §3 of [../provider-research.md](../provider-research.md); it does not replace it. Labels:

- **[retrieved]**: read from the source's own page or file.
- **[snippet]**: from a search summary or a secondary site only; unverified.
- **[not retrieved]**: the attempt failed or was not made.
- **[inference]**: Agent 4's reasoning.

## Summary table

"Reg." = registration or key needed. "Commercial" = whether the terms allow use in a commercial product.

| Country / region | Source | Granularity | Licence and attribution | Commercial | Reg. | Access | Update frequency | Rate limits / usage rules |
|---|---|---|---|---|---|---|---|---|
| **EU-27** | EU Weekly Oil Bulletin (DG ENER) | National average per fuel (Euro-super 95, automotive gas oil, LPG and others), with and without taxes | CC BY 4.0 via the Commission legal notice; credit and indicate changes [retrieved, see provider-research.md] | Yes | No | XLSX download | Weekly (data Wednesdays, bulletin Thursdays) [retrieved] | None stated |
| **France** | prix-carburants.gouv.fr open data | Station | Licence Ouverte / Etalab 2.0 [retrieved, provider-research.md] | Yes | No | ZIP/XML | About every 10 min; daily; annual archives [retrieved] | None stated |
| **Italy** | MIMIT "Carburanti – prezzi praticati e anagrafica degli impianti" | Station ("informazioni relative agli impianti e ai prezzi praticati") [retrieved] | **IODL 2.0** [retrieved]. Attribution: indicate "la fonte delle informazioni e il nome del soggetto che fornisce il dato"; no share-alike [retrieved, dati.gov.it] | Yes, "anche per finalità commerciali" [retrieved] | None mentioned [retrieved] | CSV: `/images/exportCSV/prezzo_alle_8.csv`, `/images/exportCSV/anagrafica_impianti_attivi.csv` on mimit.gov.it. Separator changed to `|` from 10 Feb 2026 [retrieved] | "quotidiana"; reflects prices in force at 08:00 the previous day [retrieved] | None stated |
| **Spain** | Ministry REST service `sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/` | Station [snippet] | **[not retrieved]**: the datos.gob.es catalogue page returned 404 to the fetch tool; snippets showed the "Condiciones de uso" field blank | A secondary survey says commercial redistribution is allowed [snippet, S7] | No key seen [snippet] | JSON/XML REST | Stations must report prices every Monday and on each change [retrieved, MITECO FAQ] | **Anonymous request returned HTTP 503 on 2026-12-04** [retrieved] |
| **Germany** | MTS-K (Bundeskartellamt) via **Tankerkönig** | Station; E5, E10, diesel | Tankerkönig API: **CC BY 4.0**, attribution required (link to tankerkoenig.de; also in app-store info text). Historical CSV: **BY-NC-SA 4.0** [retrieved] | API: CC BY permits it, but the service is best effort. Historical data: paid contract for commercial use [retrieved] | **Yes; registration "momentan" closed** ("Wegen Wartungsarbeiten sind momentan keine Registrierungen möglich") [retrieved] | REST | Real time | 1 request/min guidance; radius ≤ 25 km; requests only on user action; no bulk; no filtering the user did not ask for; oil and station companies excluded [retrieved] |
| Germany (direct) | MTS-K raw feed | Station | Access only for licensed consumer information services: "ausschliesslich lizenzierten Spritpreis-Informationsdiensten" [retrieved, quoted on Tankerkönig] | Requires authorisation [retrieved] | Application to the Bundeskartellamt | — | Real time | Bundeskartellamt page not retrieved (404 at the URL tried) |
| **Austria** | E-Control Spritpreisrechner | Station | No published licence [snippet, S7/S8] | [not retrieved] | [not retrieved] | API `api.e-control.at/sprit/1.0` [snippet] | [not retrieved] | Regulation limits results to "the five cheapest stations per query"; no bulk endpoint [snippet, S7] |
| Portugal, Lithuania, Croatia, Cyprus, Slovenia, Denmark | Various | Station | Portugal: priced portal "terms prohibit commercial use"; Lithuania "all rights reserved"; Croatia open-data request refused [snippet, S7] | Mostly no or unclear | — | — | — | Not verified. Treat as unavailable. |
| **UK** | **Fuel Finder** (statutory scheme; replaces the interim CMA retailer feeds, which closed 1 May 2026 [snippet]) | Station (forecourt details, prices by fuel type, amenities) [snippet / retrieved] | gov.uk footer: "Open Government Licence v3.0, except where otherwise stated" [retrieved]. A data-specific licence and "Fair Use policy" for information recipients are reported but **not retrieved** [snippet] | Comparison sites and app developers are listed as users; no restriction stated [retrieved] | **Yes**: GOV.UK One Login; API uses OAuth 2.0 client credentials [retrieved] | REST API or CSV (direct download or email link) [retrieved] | Prices "published within 30 minutes of any change"; CSV "updated twice a day" [retrieved] | "Not stated" on the guidance page [retrieved] |
| **US** | EIA Gasoline and Diesel Fuel Update | National, PADD regions, 9 states, 10 cities; $/US gal | Public domain; cite with publication date [retrieved, provider-research.md] | Yes | No for web tables; the EIA API needs a free key | Web tables / API | Weekly | — |
| **Australia, NSW (+Tasmania in V2)** | FuelCheck API (API.NSW) | Station (> 2,500 stations in NSW) [retrieved] | **Not stated** on the product page or in the API.NSW general terms; those say use "may be governed by terms and conditions" of the authority [retrieved] | [not retrieved] | **Yes**: "register and subscribe"; OAuth token about 12 h [retrieved] | REST | Same-day; "Get All New Prices" returns changes since the last call [retrieved] | Trial "5 calls every minute"; free tier "2500 calls / month" [retrieved] |
| Australia, Queensland | Fuel price reporting (data.qld.gov.au) | Station, monthly files | **Conflicting**: CC BY 4.0 per researchdata.edu.au and an ODI certificate; "Not Specified" on data.gov.au [snippet] | If CC BY, yes | CSV no; real-time API via fuelpricesqld.com.au needs tokens and ToS acceptance [snippet] | CSV / API | Monthly (CSV) | [not retrieved] |
| Australia, Victoria | Servo Saver public API | — | [not retrieved]: HTTP 403 | — | — | — | — | — |
| Australia, WA | FuelWatch | — | [not retrieved]: page requires JavaScript | — | — | — | — | — |
| **Electricity tariffs** | — | — | No source researched | — | — | — | — | Manual entry |

Not researched: Americas outside the US, Asia, Africa and the Middle East. **Treat them as manual-entry-only.**

## Findings [inference]

1. **Commercially reusable, key-free, station-level open data was confirmed only for France and Italy.** Spain is probably similar, but its licence was not retrieved and the endpoint was down.
2. **National averages are the only uniform multi-country option: the EU Weekly Oil Bulletin.**
   - Verified in the "with taxes" file (date cell 2026-11-30): header "in EUR", unit "1000 l" [retrieved].
   - Prices for non-euro countries are already converted to EUR. The bulletin's exchange-rate basis was **not verified**, so the adapter must disclose this conversion. It must never present the figure as the local-currency pump price.
   - Values must be divided by 1,000 to get EUR/L, through the shared conversion utilities.
3. **Germany, UK and NSW need registration.** Tankerkönig registration is currently closed. Signing up anywhere needs product-owner approval (risk R-04).
4. **Station-level lookups require a location.** That brings in the privacy questions already noted in provider-research.md. A national or regional average needs only the country, which fits the "collect only what is necessary" rule (CLAUDE.md §15).
5. **Suggested M2 scope (for Agent 1 / the product owner):** an optional "suggested price" from the Weekly Oil Bulletin (EU-27) and EIA (US), shown with `observed_on` and source. Manual entry remains the primary path everywhere. Station-level feeds (France, Italy) would be a later enhancement.

## Update 2026-12-09 (Agent 4): Tunisia and refresh

- **Tunisia, official:** the Ministry of Industry, Mines and Energy page "Prix et marges des produits pétroliers" (<https://www.energiemines.gov.tn/fr/themes/energie/hydrocarbures/prix-et-marges-des-produits-petroliers/>) was downloaded on 2026-12-09 at 20:21:07Z. Its table still ends with the adjustment effective **24 November 2022** (essence sans plomb 2 525, gasoil sans soufre 2 205, gasoil ordinaire 1 985 millimes per litre) [retrieved]. It lists no GPL car-fuel price [retrieved].
- No later official text was found: web searches for ministry communiqués, JORT decrees or arrêtés, and SNDP/Agil price lists returned only press articles. `www.agil.com.tn` timed out [not retrieved].
- Press leads (not official, not used as data): La Presse via allAfrica, 18 Nov 2026, <https://fr.allafrica.com/stories/202611180620.html>: the SNDP/Agil chief executive says the draft 2027 finance bill contains no fuel price increase; it gives no prices or dates [retrieved, secondary]. Other 2026 articles disagree on the date of the last change (2021, October 2022, November 2022) [snippet]. **[inference]** The 2022 prices probably still apply, but this is not confirmed by an official dated statement.
- **Refresh:** EU and US prices are refreshed by hand with `backend/scripts/refresh_energy_prices.py`; see [../lookup-snapshots.md](../lookup-snapshots.md#rebuild). The 2026-12-09 run took the bulletin and EIA week of 2026-12-07.

## Sources (all accessed 2026-12-04)

- S1. MIMIT, dataset page: <https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-prezzi-praticati-e-anagrafica-degli-impianti>
- S2. IODL 2.0 summary: <https://www.dati.gov.it/iodl/2.0/>
- S3. UK guidance, "Access the latest fuel prices and forecourt data via API or email" (published 2 February 2026): <https://www.gov.uk/guidance/access-the-latest-fuel-prices-and-forecourt-data-via-api-or-email>. Search summaries (unverified): <https://www.gov.uk/government/collections/fuel-finder>, <https://community.openstreetmap.org/t/uk-gov-fuel-finder-open-data/141220>
- S4. NSW FuelCheck product page: <https://api.nsw.gov.au/Product/Index/22>; API.NSW terms: <https://api.nsw.gov.au/Home/Terms>
- S5. Tankerkönig: <https://creativecommons.tankerkoenig.de/>
- S6. EU Weekly Oil Bulletin page: <https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en>. "Prices with taxes" XLSX downloaded from `/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en`.
- S7. R. Kotenko, "Per-station fuel prices in Europe: which countries actually allow commercial reuse?", data.europa.eu, 5 Oct 2026: <https://data.europa.eu/dashboard/de/community/data-reusers/data-reuse/station-fuel-prices-europe-which-countries-actually-allow>. **Secondary source**: the author discloses a commercial interest (NAPSPAN) and cites few primary sources.
- S8. fuel-prices.eu sources list (secondary, snippet only): <https://www.fuel-prices.eu/sources/>
- S9. Spain: REST endpoint above (HTTP 503); MITECO FAQ: <https://www.miteco.gob.es/eu/energia/hidrocarburos-nuevos-combustibles/risp/faq.html>; catalogue (404 to fetch tool): <https://datos.gob.es/en/catalogo/e05068001-precio-de-carburantes-en-las-gasolineras-espanolas>
- S10. Queensland (snippets): <https://www.treasury.qld.gov.au/research-and-publications/fuel-price-data/>, <https://data.gov.au/data/dataset/fuel-price-reporting-2026>, <https://researchdata.edu.au/fuel-price-reporting-2025/3473619>
- S11. Victoria (HTTP 403): <https://service.vic.gov.au/find-services/transport-and-driving/servo-saver/help-centre/servo-saver-public-api>; WA (JavaScript only): <https://www.fuelwatch.wa.gov.au/tools/rss>
