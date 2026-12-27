# Official rating to real-world consumption: gap study

**Owner:** Agent 4 (analysis), Agent 5 (verification). **Status:** criterion fixed; study attempted 2026-12-09 and **stopped at the licence step**
(see Results). No data was downloaded and no ratio was computed.

**Superseded 2026-12-27 by [ADR-0012](../adr/0012-realistic-consumption.md):** methodology 1.1.0 applies the average gap the European Commission published itself. The criterion below was not met by this study, which never ran.

## Question

The headline estimate (methodology v1) uses a car's official rating with a -10/+20 % band
(calculation spec §5.3). Official WLTP ratings are known to understate real-world consumption.
Does EU real-world data (EEA CO2 monitoring, on-board fuel consumption meter, "OBFCM") show a gap
large and consistent enough to change the headline for WLTP-rated cars?

## Decision criterion (fixed on 2026-12-09, before any OBFCM data was downloaded or read)

The ratio studied is real-world consumption ÷ WLTP consumption, per vehicle (or per group weighted
by vehicle count if only aggregates are published). A methodology change to the headline (v2) is
made **for a fuel type** only if all of the following hold:

1. **Licence.** The primary source states a licence that permits reuse in a product with
   attribution (for example CC BY 4.0). Read on the source itself, not a search snippet.
2. **Coverage.** At least 10,000 vehicles and 20 distinct make-model groups of that fuel type
   remain after cleaning. Cleaning rules are written down before any ratio is computed.
3. **Size.** The median ratio is at least 1.10, and its 95 % confidence interval (bootstrap over
   make-model groups, 2,000 resamples) lies entirely above 1.10.
4. **Relevance to the figure the product uses.** The French snapshot stores the **upper bound** of
   the published WLTP range (ADR-0011 amendment 2). Condition 3 must still hold after dividing the
   ratio by the median upper-bound ÷ individual-value ratio the study can establish or, if it
   cannot, by the median upper ÷ lower ratio of the ADEME range for that fuel type (the case most
   favourable to v1).
5. **Consistency.** In every engine or mass class holding at least 5 % of that fuel type's
   vehicles, the class median ratio is above 1.05.
6. **Scope.** US EPA label values are already adjusted for real-world use; this study changes
   nothing for them.

If any condition fails for a fuel type, v1 stays for that fuel type and the report says which
condition failed and by how much. If all hold, the change (a real-world factor applied to WLTP
ratings, with factor and band taken from the measured distribution) goes through a new ADR and a
methodology v2 that keeps v1 reproducible, with worked-example fixtures before and after.
Plug-in hybrids have no consumption figure in the snapshots, so they are reported, not changed.

## Results

**Not computed.** The study stopped at condition 1, as the brief requires when the licence cannot
be confirmed on the primary source. No OBFCM file was downloaded, no cleaning rule was applied and
no ratio exists. Conditions 2 to 5 were not evaluated for any fuel type. This is not a failed
criterion: it is an unrun study. v1 stays for every fuel type by default.

### Licence (attempt of 2026-12-09, about 20:00-20:21 UTC)

| Source | What was read | Result |
|---|---|---|
| EEA legal notice, <https://www.eea.europa.eu/en/legal-notice> (primary, loaded) | General site policy | Quoted below. CC BY in general, **but** "The re-use of certain data may be subject to different conditions, and if so the item concerned is accompanied by a copyright mark or other mention of the specific conditions relating to it." The dataset's own conditions could not be read |
| EEA Datahub item pages (`fa8b1229-3db6-495d-b18e-9c9b3267c02b`, `5d252092-d328-40d8-bca2-c0734bd6143b`), EEA catalogue `sdi.eea.europa.eu` (incl. the real-world CO2 record `ad652e2b-c4a1-4344-a536-dee5a9fae52d`), `discodata.eea.europa.eu` | Dataset page, metadata, SQL API | HTTP 503 ("Temporary disruption to European Environment Agency online services") or 504 on every attempt. **Not read** |
| JRC Data Catalogue, "OBFCM real-world data from M1 vehicles", <https://data.jrc.ec.europa.eu/dataset/9528c82b-37fa-4da3-9b6b-b54eaf0ba4ac> (primary) | Landing page | "Request Rejected" from this network. **Not read** |
| `code.europa.eu/jrc-legent/legent-data` (host of the JRC files) | Repository, LICENSE, data | HTTP 403. **Not read** |
| data.europa.eu record of the JRC dataset, <https://data.europa.eu/api/hub/search/datasets/9528c82b-37fa-4da3-9b6b-b54eaf0ba4ac> (EU portal, harvested from the JRC catalogue; publisher "Joint Research Centre"; issued 2025-09-15) | Distribution metadata | Both distributions (the per-vehicle CSV `obfcm_M1_2021_2023_concatenated_unique_vehicles.csv` and the field description XLSX) carry `license`: "Creative Commons Attribution 4.0 International" (`http://spdx.org/licenses/CC-BY-4.0`). **Secondary** (a harvest, not the source) |
| DataCite record of DOI 10.2905/JRC.HYDCCWG, <https://api.datacite.org/dois/10.2905/JRC.HYDCCWG> | Registered DOI metadata | `rightsList` is **empty**; publisher "European Commission, Joint Research Centre" |

EEA legal notice, verbatim (the part on reuse):

> The European Environment Agency (EEA) is the owner of copyrights and database rights in this
> website and its contents, and EEA materials are published under the CC-BY license. The sources
> and owner(s) of the content are clearly indicated for each content.
> Information, documents and material available on this website and for which the EEA holds the
> rights of use are public and may be re-used without prior permission, free of charge, for
> commercial or non-commercial purposes, provided that the EEA is always acknowledged as the
> original source of the material and that the original meaning or message of the content is not
> distorted.
> Such acknowledgment must be included in each copy of the material. The re-use of the content on
> the EEA website covers the reproduction, adaptation and/or distribution, irrespective of the
> means and/or the format used. The re-use of certain data may be subject to different conditions,
> and if so the item concerned is accompanied by a copyright mark or other mention of the specific
> conditions relating to it.

**Verdict on condition 1: not established.** The EEA general policy is favourable, but its own
text defers to item-level conditions that could not be read, and the OBFCM fields may sit in the
JRC file rather than the EEA one. The JRC per-vehicle file is very probably CC BY 4.0, but that
was read only on a harvested portal record, never on the JRC page or the file's repository, and
the DOI record states no rights. Condition 1 requires the source itself. Separately, neither
data host could be reached, so the study could not have run in any case.

### To resume

1. When the hosts answer, read the licence on the JRC dataset page (and the repository LICENSE)
   or on the EEA Datahub item that carries OBFCM fields, and quote it here.
2. Only then download (prefer the discodata SQL API for a server-side filtered extract, or the
   JRC CSV), record SHA-256 and row counts, write the cleaning rules here, and run the analysis.
   The decision criterion above stays as fixed; no code was written for it yet.
