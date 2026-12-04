# Currency table source: `backend/data/iso4217.csv`

**Owner:** Agent 4 (Data / External Integrations). **Consumer:** the composition root loads it at startup and injects it into the domain (calculation spec §5.5).

## Source

| Item | Value |
|---|---|
| Standard | ISO 4217, List One: "Current currency & funds" |
| Publisher | SIX Financial Information AG, the ISO 4217 maintenance agency, acting for ISO and its Swiss member SNV |
| URL | <https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml> (the official path really spells "currrency") |
| Landing page | <https://www.six-group.com/en/products-services/financial-information/data-standards.html> |
| Publication date (`Pblshd` attribute) | **2026-09-17** |
| Retrieval date | **2026-12-04** (HTTP 200, `application/xml`, 47 491 bytes) |
| SHA-256 of the retrieved XML | `33139b438657d1cee116ba737807ea71d19d6de4b90f799a09c56f0cc6a1b0ff` |
| SHA-256 of the generated CSV | `a92210c6d24f5329a220b18598a526bb1bdb2361f96dfdb5dd1b95bb11342ff9` |

## Licence and terms of use (needs a product-owner decision before public release)

- The SIX landing page says SIX, as maintenance agency, will "maintain the code lists, update them and make them available online and free of charge". It gives no licence for reuse of the lists.
- The general SIX website terms of use (<https://www.six-group.com/en/services/legal/terms-of-use.html>, retrieved 2026-12-04) say: "The entire content of the SIX website is protected by copyright law". They also say the information is "provided by SIX exclusively for personal use as well as information purposes", and that SIX gives no guarantee of "accuracy, completeness and up-to-dateness".
- **Inference, not legal advice:** our file holds only factual identifiers from an international standard (codes, numeric codes, minor units and the official currency names). Such identifiers are widely embedded in software. Even so, the website terms literally limit use to personal and information purposes. **Agent 1 and the product owner should confirm that this use is acceptable before any public deployment.** Fallback: the same facts are also in the ISO standard itself, which is a paid publication, and in openly licensed derivatives. None of those derivatives was evaluated here.
- No attribution is required by any text retrieved. We record the source here anyway.

## File format

```
code,minor_units,numeric_code,name
```

- UTF-8 without BOM, LF line endings, one header row, sorted by `code`, one row per distinct alphabetic code.
- `minor_units` is copied exactly from `CcyMnrUnts`: an integer, or `N.A.`.
- `numeric_code` is copied from `CcyNbr` as 3 digits, keeping leading zeros.
- `name` is the `CcyNm` text with internal whitespace collapsed. Non-ASCII characters are kept, e.g. `Bolívar Soberano`. No name contains a comma in this edition, so no quoting occurs. The generator quotes per RFC 4180 if one ever does.
- List One entries without a currency code are skipped: ANTARCTICA, PALESTINE, STATE OF, and SOUTH GEORGIA AND THE SOUTH SANDWICH ISLANDS, all "No universal currency".
- The `IsFund` attribute is not carried into the CSV.

## Contents

- XML entries: 280. Entries without a code: 3. **Distinct codes (CSV data rows): 178.**
- Codes whose entries repeat across countries were checked for consistency. There are **no conflicts** in minor units, numeric code or name.
- Codes marked `IsFund="true"` in the source: `BOV, CHE, CHW, CLF, COU, MXV, USN, UYI, UYW, XAD`.
- Codes with `minor_units = N.A.`: `XAG, XAU, XBA, XBB, XBC, XBD, XDR, XPD, XPT, XSU, XTS, XUA, XXX`.
- The file is the raw source of truth. It **includes** funds, metals, bond-market units and testing codes. The domain applies the exclusion list of calculation spec §5.5. After those 22 exclusions, 156 codes remain: 16 with 0 minor units, 133 with 2 and 7 with 3.

### Finding for Agent 1: `XAD` is not in the §5.5 exclusion list

List One 2026-09-17 contains `XAD,2,396,Arab Accounting Dinar`. Its source entry is `ARAB MONETARY FUND` and it is marked `IsFund="true"`. Spec §5.5 excludes nine fund codes by name, but not `XAD`. As the spec stands, `XAD` would be an accepted currency. Its minor units (2) are inside the contract's 0–3 range, so nothing breaks technically. Whether to add it to the exclusion list is a spec decision for Agent 1. Agent 4 has not changed anything.

## Self-checks performed (2026-12-04)

The scripts were kept outside the repository, in the session scratch area: a generator `gen_iso4217.py` and a checker `check_iso4217.py`. They ran with `uv run python -I` (Python 3.13).

| Check | Result |
|---|---|
| Generator: same code with conflicting minor units, numeric code or name | none (a conflict would stop the run) |
| File decodes as UTF-8; no `\r` bytes (LF only) | pass |
| Header is exactly `code,minor_units,numeric_code,name` | pass |
| Codes are 3 uppercase letters, unique and sorted | pass |
| `numeric_code` is 3 digits; `minor_units` is an integer or `N.A.`; `name` is non-empty | pass (no duplicate numeric codes) |
| Fixture R01: EUR=2, USD=2, GBP=2, JPY=0, KWD=3, XAF=0, XOF=0 | all pass |
| All 22 §5.5 exclusion codes present in the file | pass (none missing) |
| Every code **not** in the §5.5 exclusion list has an integer `minor_units` of 0–3 | pass, **no exceptions** |
| Names containing a comma | none |
| Data rows | 178 |

Note: `CLF` and `UYW` have 4 minor units. Both are on the §5.5 exclusion list, so the contract maximum of 3 is not affected.

## Update procedure

1. Download List One XML from the URL above into an empty scratch directory and record the retrieval date and SHA-256.
2. Run the generator on it. The generator stops if any code has conflicting minor units or numeric codes, and prints the `Pblshd` date, the codes without a currency, the `IsFund` codes and the `N.A.` codes.
3. Run the checker on the new CSV. Every check above must pass.
4. Review with `git diff backend/data/iso4217.csv`. Each changed line is a currency change. Check each one against SIX's published amendment notices. Pay special attention to:
   - changed `minor_units`, which change `too_many_decimal_places` behaviour (L14) and presentation rounding;
   - removed codes, which turn into `unknown_currency`;
   - new codes, especially new `IsFund` or `X..` codes, which may need adding to the §5.5 exclusion list.
5. Update this document: publication date, retrieval date, hashes, row count and findings.
6. Agent 1 decides whether the change needs a `methodology_version` bump (spec §14). Agent 5 re-runs the currency fixtures.

The amendment cadence of List One was not researched. Check the SIX page at least before each release.
