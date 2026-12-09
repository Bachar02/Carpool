# Official rating to real-world consumption: gap study

**Owner:** Agent 4 (analysis), Agent 5 (verification). **Status:** criterion fixed; study not yet run.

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

Not yet computed.
