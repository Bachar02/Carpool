# Lookup snapshots: `backend/data/lookups/`

**Owner:** Agent 4. **Consumer:** the lookup endpoints (`contracts/lookups.openapi.yaml`). **Built by:** `backend/scripts/build_lookups.py` (standard library only, no network). Energy prices are refreshed on their own by `backend/scripts/refresh_energy_prices.py` (offline maintenance, see [Rebuild](#rebuild)). Research and terms background: [research/route-first-providers.md](research/route-first-providers.md).

## Sources

Vehicles: retrieved 2026-12-04, `retrieved_at` 2026-12-04T15:32:09Z. Energy prices: refreshed 2026-12-09, `retrieved_at` **2026-12-09T20:21:07Z** (`refresh_energy_prices.py --download-dir`).

| Local name | URL | Retrieved | Bytes | SHA-256 |
|---|---|---|---|---|
| `epa.zip` | <https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip> | 2026-12-04 | 2 233 015 | `5aedc6ba26b38ffbfa7c5995a3c686b51af7151b7becc63e350a4d94ca4e25b4` |
| `ademe.csv` | <https://data.ademe.fr/data-fair/api/v1/datasets/ademe-car-labelling/raw> | 2026-12-04 | 1 133 403 | `3e1c25363bebcd910327f617a392fb1bceb9f7a027317a03114d93de70136a0b` |
| `elec.json` | <https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_pc_204?format=JSON&lang=EN&nrg_cons=KWH2500-4999&tax=I_TAX&unit=KWH&sinceTimePeriod=2025-S2> | 2026-12-27 | 8 329 | `bb291e93fd387527398f282650d33c0a5e4a87f70ce670f51158efe6bdf0b1ec` |
| `wob.xlsx` | <https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en> | 2026-12-09 | 16 926 | `12bcc9ffb3012ca64f3fd7f6b949fd5a578f22df4604de62e1c6474682ebf367` |
| `eia.html` | <https://www.eia.gov/petroleum/gasdiesel/> | 2026-12-09 | 114 880 | `fe931e0529b5a89091aed5149a08253fb14ad9b63f88c0030e6114ad94bcf131` |
| `tn.html` | <https://www.energiemines.gov.tn/fr/themes/energie/hydrocarbures/prix-et-marges-des-produits-petroliers/> | 2026-12-09 | 63 802 | `643d96e1a0bfa85fa776bfd26cde47a747c5cd9ae08a4e8e05e52441e44cb9ff` |

The sources are updated in place, so these URLs will not return the same bytes later; even the EIA and ministry pages change bytes between two downloads minutes apart while their tables stay the same. Raw downloads are not committed.

## Licences and attribution

| Source | Licence or terms | Attribution to show |
|---|---|---|
| EPA / DOE fueleconomy.gov | [EPA Data License](https://edg.epa.gov/EPA_Data_License.htm): public domain unless otherwise specified, no warranty (linked from the data.gov record; the download states none) | "Vehicle data: US EPA / DOE, fueleconomy.gov" (courtesy) |
| ADEME Car Labelling | [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence) (dataset metadata) | **Required:** "ADEME, Car Labelling", with the data update date 2026-11-15 |
| EU Weekly Oil Bulletin | CC BY 4.0 (Commission reuse notice) | **Required:** "European Commission, Weekly Oil Bulletin"; say that values were converted to per-litre (and rounded where listed below) |
| Eurostat, `nrg_pc_204` | CC BY 4.0 (Commission reuse notice) | **Required:** "Eurostat, electricity prices for household consumers" |
| US EIA | US public domain; cite with date | "U.S. Energy Information Administration" |
| Tunisian ministry | **No licence statement found.** Government-set prices, source cited. Confirm before public deployment. | "Ministry of Industry, Mines and Energy of Tunisia" |

Not legal advice.

## Outputs

| File | Records | Bytes | SHA-256 |
|---|---|---|---|
| `markets.json` | 2 | 329 | `770aa856345d9805c719958303ddd4cef8fb85435b2302bbedfcdcf18e269e5a` |
| `vehicles-us.json.gz` | 19 862 | 223 980 (5 349 594 unpacked) | `23af424342e5947e1e149a7b0c5283fb8e333ce6bc28fdece23ff1156f7b0b7c` |
| `vehicles-fr.json.gz` | 715 | 27 658 (243 067 unpacked) | `a2f6108c8fb0bb0a3a53077ae6549e21b66e23c69be4b3e71b558399f40d7f02` |
| `energy-prices.json` | 78 | 30 824 | `ff1c13ff1fda65ce51b6aaed60fc2db9802223f5f9299a7d523a77e075b2e957` |
| `electricity-prices.json` | 39 | 16 465 | `31cfdfa4301f9d39aa32c779ef9ff156a17188aaebc98d1a941ab906872ff284` |

JSON files are UTF-8, LF, one record per line. The gzip header has no timestamp or file name. Two runs on the same machine gave identical bytes; gzip bytes may differ with another zlib version, so compare the unpacked content then.

Vehicle records carry no `provenance`. The backend adds it: `provider_id` suggested `us_epa` or `fr_ademe`, `retrieved_at` from the table above. `energy-prices.json` records carry `country` and `energy_type` for filtering; both must be removed before returning a `PriceReference`.

## Rebuild

### Everything (vehicles and prices)

Download the five files into a new empty directory under the local names above, then from the repository root:

```
python -I backend/scripts/build_lookups.py \
  --epa-zip <dir>/epa.zip --ademe-csv <dir>/ademe.csv --wob-xlsx <dir>/wob.xlsx \
  --eia-html <dir>/eia.html --tn-html <dir>/tn.html \
  --retrieved-at <download time, e.g. 2026-12-04T15:32:09Z> --out-dir backend/data/lookups
```

Then update the checksums and counts here and review the changes. The script stops on unknown fuel codes, changed bulletin headers, a missing EU member, or a changed Tunisian effective date (see `--tn-effective-date` below). A full rebuild also rewrites `markets.json` with the new download date.

### Energy prices only (weekly maintenance)

`backend/scripts/refresh_energy_prices.py` rewrites **only** `backend/data/lookups/energy-prices.json`, with the parsing rules of `build_lookups.py`. It is a maintenance tool: the application never runs it and never downloads prices. From the repository root:

```
python -I backend/scripts/refresh_energy_prices.py --download-dir <new empty directory outside the repository>
```

It downloads `wob.xlsx`, `eia.html` and `tn.html` (HTTPS only, 60 s timeout, 20 MiB cap, generic User-Agent) into a directory that must not exist yet or be empty, prints each file's SHA-256 and size, takes `retrieved_at` as the time the last download finished, parses all three, and only then replaces the output file. To rebuild from files already downloaded: `--from-dir <dir> --retrieved-at <RFC 3339 time with zone>`.

It exits with status 1, prints `error: ...` and leaves the file unchanged when:

- a file is missing, is not the expected format, or changed layout (bulletin headers or units, a missing EU member, EIA table captions or dates, a Tunisian product missing or the table out of date order);
- the Tunisian table's newest effective date is not the reviewed one (`TN_EFFECTIVE` in `build_lookups.py`, now 2022-11-24). Read the ministry page by hand first, then rerun with `--tn-effective-date YYYY-MM-DD`, and change `TN_EFFECTIVE` in the same change so later refreshes expect the new date;
- a source's newest date is older than in the committed file (a stale or moved download link). `--allow-older-dates` overrides this after review.

Then review `git diff`: the script lists every changed amount and date. Update the source table, the output checksum and the dates in [Energy prices](#energy-prices). Tests: `backend/tests/scripts/test_refresh_energy_prices.py` (synthetic files, no network).

### Electricity prices (twice a year)

Eurostat publishes a new half-year around April and October. Download the URL in `backend/scripts/refresh_electricity_prices.py`, then run it as its header says. It rewrites only `electricity-prices.json` and stops if a country's currency, the consumption band or the coverage changed.

## Vehicle mapping rules

Values are the source digits, except the middle of a French range (below). The French decimal comma becomes a point. Units are never converted. The loader adds the test cycle: `epa_label` for the US, `wltp` for France.

### US (model year 2012 onward)

- `id` = `us-<EPA id>`. `make`, `model` as in the source with whitespace collapsed.
- `consumption` = `comb08`, unit `mpg_us`.
- `powertrain` from `atvType` and `fuelType1`: `Hybrid` gives `hybrid`; `Plug-in Hybrid` gives `plug_in_hybrid`; `EV` gives `electric`; otherwise `diesel` or `petrol` by fuel. Mild hybrids are `hybrid` only if EPA says so.
- **Flex-fuel:** `comb08` is the gasoline rating; `combA08` (E85) is not used.
- **PHEV:** `comb08` only, the rating for `fuelType1` (gasoline). **Inference** from the field definitions at <https://www.fueleconomy.gov/feg/ws/index.shtml>: charge-depleting and combined figures are in separate fields (`combA08`, `combE`, `combinedCD`, `phevComb`), so `comb08` is the charge-sustaining, fuel-only rating. Those other fields are never used. A trip that starts charged uses less fuel than this.
- **Electric:** no consumption. EPA gives `combE` (kWh/100 **miles**) and `comb08` in MPGe. Neither is a `ConsumptionUnit`, and no EPA field is natively expressible. **All 1 666 EV records are affected.** Adding `kwh_per_100mi` to `openapi.yaml` would recover them without conversion.
- Hydrogen (45 records): `powertrain` `electric`, no energy type or consumption.
- Gasoline/CNG bi-fuel (2): `petrol`, no energy type or consumption.
- CNG only (6): **left out**, because no contract `powertrain` describes them.
- 11 rows identical in everything shown were collapsed to the lowest EPA id. Ambiguous labels get EPA's engine and transmission description, then the record number (60 labels).

### France

- ADEME lists current new cars only, with no model year. `model` is `Libellé modèle`.
- `id` = `fr-` plus a hash of the record content. It stays the same while the content does; a changed rating gives a new id.
- 3 604 rows become 715 records: rows identical in every field shown were collapsed. Where the same description has several ratings, the rating is added to the label.
- **Speed phases:** every combustion car has the four WLTP phases (low, medium, high, extra high), each as a range. The middle of each is stored in `consumption.phases`.
- Units are **inferred**; the ADEME lexicon states none. Fuel is L/100 km (CO2 divided by consumption matches petrol and diesel), electricity Wh/km (values 130 to 295).
- **Ranges:** ADEME publishes a WLTP minimum and maximum. `value` is the **middle** of the two, or the only figure published, rounded to two decimals (ADR-0012; it was the maximum before). The gap to real use is added by the evaluation, not here.
- **PHEV** (50 records): no consumption. The published figures are weighted (roughly 0.9 to 3.1 L/100 km), not charge-sustaining.
- **Flex-fuel `SUPERETHANOL`** (1 record): no consumption. The figures are on E85 (CO2 per litre matches ethanol), and ADEME gives no gasoline rating.
- **`ESS+G.P.L.`** (5 records): `powertrain` `lpg`, no energy type or consumption. The source has two kinds of rows under one code, apparently petrol mode and LPG mode, with no field saying which. Telling them apart by the CO2 ratio would be a guess.
- Hybrid flag: from `Energie` (`... HNR` not plug-in, `... HR` plug-in). `GAZ` means diesel here.

## Energy prices

- **EU, 27 members:** with taxes, bulletin date **2026-12-07** read from the date cell (previous snapshot: 2026-11-30). The download link has not changed; the file name the web page offers (`... - 2026-09-21.xlsx`) is out of date, so the date always comes from the cell. Grades: Euro-super 95, Automotive gas oil, LPG motor fuel. LPG is absent where the cell is empty (19 of 27 present).
  - EUR per 1 000 L becomes EUR per L by moving the decimal point. Cells are read at 15 significant digits to drop binary artefacts.
  - **Rounding:** 21 values for CZ, DK, ES, FI, HU, PL, RO and SE had more than 6 decimals and were rounded half-even to 6.
  - Week-on-week changes on 2026-12-07 include SE Euro-super 95 1.324341 to 1.62422 EUR/L, DK automotive gas oil 2.301434 to 1.966976 and BG Euro-super 95 1.5895 to 1.4273. They are the bulletin's figures, unchanged; for non-euro members they include the exchange-rate conversion.
  - The bulletin states **EUR for every country**, including non-euro ones. The exchange basis was not verified. These prices are not in the local currency and must not be relabelled.
- **US:** national averages for **2026-12-07** (previous snapshot: 2026-11-30), USD per US gallon: regular gasoline 3.464, on-highway diesel 5.286. No LPG.
- **Tunisia:** regulated, TND per litre, effective **2022-11-24**, stored as `observed_on`: essence sans plomb 2.525, gasoil sans soufre 2.205, gasoil ordinaire 1.985. Millimes become dinars by moving the decimal point. Recommended diesel grade first: gasoil sans soufre, then gasoil ordinaire.
  - Checked again on 2026-12-09: the ministry's table, downloaded that day, still ends with the 24 November 2022 adjustment. No later official text (ministry communiqué, JORT, SNDP/Agil) was found; agil.com.tn did not answer (connection timeout). Press reports from 2026 (for example La Presse via allAfrica, 18 November 2026, quoting the SNDP/Agil chief executive that no increase is planned for 2027) suggest the prices have not changed, but a press article is not an official source, so nothing was taken from them. There is still **no official dated statement that these prices apply today**.
  - **LPG (GPL):** the ministry table gives no GPL car-fuel price, and no official figure was retrieved. None is stored.
- **Electricity, 39 countries:** Eurostat `nrg_pc_204`, households using 2 500 to 4 999 kWh a year, all taxes, national currency, first half of 2026 (`observed_on` 2026-06-30, so the evaluation marks it as old). Charging at a public fast charger usually costs more. Other countries: manual entry.
- Averages go stale within weeks. Nothing refreshes them automatically: run the price refresh (see [Rebuild](#rebuild)) by hand. The UI shows `observed_on` and keeps the price editable. The evaluation marks a price as stale when it is more than 31 days older than the evaluation date (`STALE_PRICE_THRESHOLD_DAYS`, decision D2). The Tunisian `observed_on` is an effective date, so a still-valid regulated price always counts as stale under this rule.

## Limitations

- Coverage is the US and French markets only. The US data has no Peugeot, Renault or Dacia for these model years. French data has no older used cars. A car with the same name elsewhere may have another engine.
- EPA and WLTP are different test cycles. Official ratings are not real consumption.
