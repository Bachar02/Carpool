# Lookup snapshots: `backend/data/lookups/`

**Owner:** Agent 4. **Consumer:** the lookup endpoints (`contracts/lookups.openapi.yaml`). **Built by:** `backend/scripts/build_lookups.py` (standard library only, no network). Research and terms background: [research/route-first-providers.md](research/route-first-providers.md).

## Sources (retrieved 2026-12-04, `retrieved_at` 2026-12-04T15:32:09Z)

| Local name | URL | Bytes | SHA-256 |
|---|---|---|---|
| `epa.zip` | <https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip> | 2 233 015 | `5aedc6ba26b38ffbfa7c5995a3c686b51af7151b7becc63e350a4d94ca4e25b4` |
| `ademe.csv` | <https://data.ademe.fr/data-fair/api/v1/datasets/ademe-car-labelling/raw> | 1 133 403 | `3e1c25363bebcd910327f617a392fb1bceb9f7a027317a03114d93de70136a0b` |
| `wob.xlsx` | <https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en> | 16 909 | `aed1356b38b336c26e79ec09233363adb503c040031b2dd47c195b63cc5d472d` |
| `eia.html` | <https://www.eia.gov/petroleum/gasdiesel/> | 114 896 | `45c5c3919a95140f6f927219e91092f5b072439ab189c9c57560498c4f0bed97` |
| `tn.html` | <https://www.energiemines.gov.tn/fr/themes/energie/hydrocarbures/prix-et-marges-des-produits-petroliers/> | 63 802 | `6b0b24ab4b490eb5625bf9649a2267960ec8dd86901dfa7a8423e841dcae9007` |

The sources are updated in place, so these URLs will not return the same bytes later. Raw downloads are not committed.

## Licences and attribution

| Source | Licence or terms | Attribution to show |
|---|---|---|
| EPA / DOE fueleconomy.gov | [EPA Data License](https://edg.epa.gov/EPA_Data_License.htm): public domain unless otherwise specified, no warranty (linked from the data.gov record; the download states none) | "Vehicle data: US EPA / DOE, fueleconomy.gov" (courtesy) |
| ADEME Car Labelling | [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence) (dataset metadata) | **Required:** "ADEME, Car Labelling", with the data update date 2026-11-15 |
| EU Weekly Oil Bulletin | CC BY 4.0 (Commission reuse notice) | **Required:** "European Commission, Weekly Oil Bulletin"; say that values were converted to per-litre (and rounded where listed below) |
| US EIA | US public domain; cite with date | "U.S. Energy Information Administration" |
| Tunisian ministry | **No licence statement found.** Government-set prices, source cited. Confirm before public deployment. | "Ministry of Industry, Mines and Energy of Tunisia" |

Not legal advice.

## Outputs

| File | Records | Bytes | SHA-256 |
|---|---|---|---|
| `markets.json` | 2 | 329 | `770aa856345d9805c719958303ddd4cef8fb85435b2302bbedfcdcf18e269e5a` |
| `vehicles-us.json.gz` | 19 862 | 223 980 (5 349 594 unpacked) | `23af424342e5947e1e149a7b0c5283fb8e333ce6bc28fdece23ff1156f7b0b7c` |
| `vehicles-fr.json.gz` | 723 | 23 973 (230 891 unpacked) | `f6bb4320e6579f1ab74109d4c1c4cbe5fce1002c617eff144d8acc5d153fa8c2` |
| `energy-prices.json` | 78 | 30 823 | `cc0b8fed64939eab8c209e0983be641b0638506506c0e122fd14ed064e8ccf5a` |

JSON files are UTF-8, LF, one record per line. The gzip header has no timestamp or file name. Two runs on the same machine gave identical bytes; gzip bytes may differ with another zlib version, so compare the unpacked content then.

Vehicle records carry no `provenance`. The backend adds it: `provider_id` suggested `us_epa` or `fr_ademe`, `retrieved_at` from the table above. `energy-prices.json` records carry `country` and `energy_type` for filtering; both must be removed before returning a `PriceReference`.

## Rebuild

Download the five files into a new empty directory under the local names above, then from the repository root:

```
python -I backend/scripts/build_lookups.py \
  --epa-zip <dir>/epa.zip --ademe-csv <dir>/ademe.csv --wob-xlsx <dir>/wob.xlsx \
  --eia-html <dir>/eia.html --tn-html <dir>/tn.html \
  --retrieved-at <download time, e.g. 2026-12-04T15:32:09Z> --out-dir backend/data/lookups
```

Then update the checksums and counts here and review the changes. The script stops on unknown fuel codes, changed bulletin headers, a missing EU member, or a changed Tunisian effective date.

## Vehicle mapping rules

Values are the source digits. The only text change is the French decimal comma to a point. Nothing is converted or averaged.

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
- 3 604 rows become 723 records: rows identical in every field shown were collapsed.
- Units are **inferred**; the ADEME lexicon states none. Fuel is L/100 km (CO2 divided by consumption matches petrol and diesel), electricity Wh/km (values 130 to 295).
- **Ranges (needs a product-owner decision):** ADEME publishes a WLTP minimum and maximum. `value` is the **maximum** (or the only figure published), and the label shows the whole range with "upper value". 3 259 source rows had differing bounds. Using the upper bound raises the estimated cost.
- **PHEV** (50 records): no consumption. The published figures are weighted (roughly 0.9 to 3.1 L/100 km), not charge-sustaining.
- **Flex-fuel `SUPERETHANOL`** (1 record): no consumption. The figures are on E85 (CO2 per litre matches ethanol), and ADEME gives no gasoline rating.
- **`ESS+G.P.L.`** (5 records): `powertrain` `lpg`, no energy type or consumption. The source has two kinds of rows under one code, apparently petrol mode and LPG mode, with no field saying which. Telling them apart by the CO2 ratio would be a guess.
- Hybrid flag: from `Energie` (`... HNR` not plug-in, `... HR` plug-in). `GAZ` means diesel here.

## Energy prices

- **EU, 27 members:** with taxes, bulletin date 2026-11-30 read from the date cell. Grades: Euro-super 95, Automotive gas oil, LPG motor fuel. LPG is absent where the cell is empty (19 of 27 present).
  - EUR per 1 000 L becomes EUR per L by moving the decimal point. Cells are read at 15 significant digits to drop binary artefacts.
  - **Rounding:** 21 values for CZ, DK, ES, FI, HU, PL, RO and SE had more than 6 decimals and were rounded half-even to 6.
  - The bulletin states **EUR for every country**, including non-euro ones. The exchange basis was not verified. These prices are not in the local currency and must not be relabelled.
- **US:** national averages for 2026-11-30, USD per US gallon: regular gasoline and on-highway diesel. No LPG.
- **Tunisia:** regulated, TND per litre, effective **2022-11-24**, stored as `observed_on`. Millimes become dinars by moving the decimal point. Recommended diesel grade first: gasoil sans soufre, then gasoil ordinaire. No official dated statement that these prices still apply on 2026-12-04 was found.
- No electricity prices anywhere. Manual entry.
- Averages go stale within weeks. Nothing refreshes them automatically. The UI should show `observed_on` and keep the price editable.

## Limitations

- Coverage is the US and French markets only. The US data has no Peugeot, Renault or Dacia for these model years. French data has no older used cars. A car with the same name elsewhere may have another engine.
- EPA and WLTP are different test cycles. Official ratings are not real consumption.
