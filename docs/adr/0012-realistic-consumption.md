# ADR-0012: Realistic consumption, methodology 1.1.0

**Status:** Accepted (2026-12-27). Decided by the technical lead on the product owner's request for "more solid, realistic and reliable" results. Supersedes the "French ratings use the upper bound" row of ADR-0011 amendment 2, and decision D1 for official ratings whose test cycle is known.

## Context

The arithmetic of methodology 1.0.0 is exact, but its main input was often wrong in a known direction:

- A WLTP rating and an EPA label were treated alike. WLTP figures are well below real use. EPA adjusts its label for real use before publishing it.
- A combined rating was used for every route. A motorway trip and a city trip in the same car got the same consumption.
- A route on toll roads with no toll entered gave a low total with only a general note.
- There was no price suggestion for electricity.

## Evidence

| Fact | Source |
|---|---|
| Average gap between real and WLTP consumption: petrol **20.4 %**, diesel **16.7 %**, weighted by distance (23.7 % and 18.1 % unweighted). Cars first registered in 2021, read from on-board meters. Petrol includes hybrids that cannot be plugged in. Manufacturer averages run from about 10 to 32 % (petrol) and 15 to 27 % (diesel). | [European Commission, COM(2024) 122 final, table 3](https://climate.ec.europa.eu/document/download/b644dafe-1385-4b56-98d9-21e7e9f3601b_en) |
| Electric cars used **22 %** more than their WLTP figure in 2024 (45 000 cars, Netherlands). The page does not say whether charging losses are counted in the real figure. | [TNO, 18 December 2025](https://www.tno.nl/en/newsroom/insights/2025/12/how-far-battery-electric-car/) |
| EPA label values are adjusted for real driving and nearly unbiased on average. For one car they can be well off. | Greene et al. 2006, Lin and Greene 2011, as read in [phev-and-consumption-evidence.md](../data/research/phev-and-consumption-evidence.md) (S9) |
| ADEME publishes consumption for the four WLTP speed phases of combustion cars. | ADEME, Car Labelling |

No published figure was found for LPG.

## Decision

1. **Say which test the rating comes from.** `vehicle.official_rating.cycle` is `wltp` or `epa_label`. Vehicle lookups return it, and the client passes it on.
2. **Add the average gap to WLTP ratings**: gasoline +20.4 %, diesel +16.7 %, electricity +22 %. The distance-weighted average is used because shared trips are long. EPA labels are not changed. LPG keeps the 1.0.0 treatment.
3. **Match the rating to the route** when both the four WLTP phases and the route's distance per speed band are known. Each band takes the phase whose speeds it resembles: under 30 km/h low, 30 to 60 medium, 60 to 90 high, over 90 extra high.
4. **Use a symmetric band of ±15 %** once the gap is known, instead of −10/+20 %. The old band leaned upward because the understatement was not corrected. ±15 % covers every manufacturer average above. It does not cover every single car.
5. **French ratings use the middle of the published range**, not its upper end. The upper end stood in for a gap that is now applied openly. Keeping both would count it twice.
6. **Warn when a toll road is not priced.** If the route has tolls and none is entered, the result says the total is incomplete and confidence is `low`.
7. **Electricity prices** come from Eurostat (`nrg_pc_204`), household tariff, as an editable suggestion.
8. **Drawing positions** for the price comparison (`comparison.scale`) come from the backend, so the client still does no arithmetic.
9. **The experimental prediction panel leaves the web app.** The main result now does the same job with published averages, and two estimates side by side were confusing. `POST /v1/predictions` stays available and unused by the app.

A request without the new fields is calculated exactly as before.

## Consequences

- Results for French vehicles change: the rating used is lower and the correction is higher, visible as separate steps.
- The averages describe many cars, not one. A driver's own measured consumption stays the best input and has the narrowest band.
- [rating-gap-study.md](../ml/rating-gap-study.md) set its own conditions, before looking at data, for changing how ratings are used. Those concern a gap fitted on our data, and that study has not met them. This decision rests on a published official measurement instead. It replaces that criterion and does not claim that the study passed.
- The gap is assumed to be the same in all four phases. The Commission publishes no split by speed.
- The phase match uses modelled free-flow speeds, not traffic.

## Not included

- **Passenger and luggage weight.** Sources differ (about 1 % per 45 kg for EPA). For a few passengers the effect is smaller than the band. The assumption `consumption_constant_conditions` covers it.
- **Weather and traffic**, for the same reason and because no provider supplies them.
- **City and highway EPA ratings.** The EPA file could not be downloaded again when this was made, so US ratings are combined values. US electric cars still have no consumption figure.

## Alternatives considered

- *Unweighted averages (23.7 % and 18.1 %).* Rejected: every car counts the same, however little it drives.
- *Keeping the upward-leaning band and only saying that ratings understate.* Rejected: the middle of the range, which people read first, stays too low.
- *A fitted model as the main figure.* Rejected: no suitable real-world data (CLAUDE.md §23, ADR-0011).
